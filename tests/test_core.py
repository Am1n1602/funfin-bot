import datetime as dt
import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from funfin.backtest import run_backtest
from funfin.costs import EQUITY_DELIVERY, EQUITY_ETF_DELIVERY
from funfin.data import bhavcopy
from funfin.data.adjust import adjust_symbol
from funfin.metrics import max_drawdown, summarize
from funfin.strategies import trend_filter
from funfin.walkforward import make_folds, walk_forward


def test_delivery_cost_matches_plan_table():
    # Plan: ₹10k delivery round trip ≈ ₹38 incl. DP charge
    rt = EQUITY_DELIVERY.charges("buy", 10_000) + EQUITY_DELIVERY.charges("sell", 10_000)
    assert 37 < rt < 39
    rt25 = EQUITY_DELIVERY.charges("buy", 25_000) + EQUITY_DELIVERY.charges("sell", 25_000)
    assert 70 < rt25 < 72


def test_etf_costs_are_much_lower():
    rt = EQUITY_ETF_DELIVERY.charges("buy", 50_000) + EQUITY_ETF_DELIVERY.charges("sell", 50_000)
    # stamp 7.5 + STT 0.5 + txn ~3.07 + GST + DP 15.34
    assert 26 < rt < 28


def test_scaled_costs_double():
    a = EQUITY_DELIVERY.charges("sell", 20_000)
    b = EQUITY_DELIVERY.scaled(2).charges("sell", 20_000)
    assert b == pytest.approx(2 * a)


def _frames(close_vals, open_vals=None, sym="X"):
    idx = pd.bdate_range("2020-01-01", periods=len(close_vals))
    close = pd.DataFrame({sym: close_vals}, index=idx, dtype=float)
    open_ = pd.DataFrame({sym: open_vals if open_vals is not None else close_vals}, index=idx, dtype=float)
    return open_, close


def test_fill_next_open_whole_shares_and_costs():
    open_, close = _frames([100, 100, 110, 120], open_vals=[100, 105, 110, 120])
    tgt = pd.DataFrame({"X": [1.0, 1.0, 1.0, 1.0]}, index=close.index)
    res = run_backtest(open_, close, tgt, capital=1_000, costs=EQUITY_DELIVERY, slippage=0.0)
    f = res.fills.iloc[0]
    assert f["date"] == close.index[1] and f["price"] == 105  # executed at t+1 open
    assert f["qty"] == 9  # floor(1000/105)=9, fits with costs
    assert res.equity.iloc[0] == 1_000
    assert res.positions["X"].iloc[-1] == 9


def test_no_lookahead_signal_on_last_day_not_executed():
    open_, close = _frames([100, 100, 100])
    tgt = pd.DataFrame({"X": [0.0, 0.0, 1.0]}, index=close.index)
    res = run_backtest(open_, close, tgt, capital=1_000)
    assert res.fills.empty


def test_rejects_leverage():
    open_, close = _frames([100, 100])
    with pytest.raises(ValueError):
        run_backtest(open_, close, pd.DataFrame({"X": [1.5, 1.5]}, index=close.index))


def test_round_trip_trade_pnl():
    open_, close = _frames([100, 100, 100, 110, 110], open_vals=[100, 100, 100, 110, 110])
    tgt = pd.DataFrame({"X": [1, 1, 0, 0, 0]}, index=close.index, dtype=float)
    res = run_backtest(open_, close, tgt, capital=10_000, costs=EQUITY_DELIVERY, slippage=0.0)
    t = res.trades_frame().iloc[0]
    # signal flips to 0 at day 2's close, so the exit fills at day 3's open (110)
    assert t["qty"] == 99 and t["exit_price"] == 110 and t["bars_held"] == 2
    assert t["pnl"] == pytest.approx(99 * 10 - t["costs"])
    assert res.equity.iloc[-1] == pytest.approx(10_000 + 990 - res.total_costs)


def test_adjust_split_from_prev_close():
    df = pd.DataFrame({
        "date": pd.bdate_range("2020-01-01", periods=4),
        "open": [200, 202, 21, 22], "high": [200, 202, 21, 22], "low": [200, 202, 21, 22],
        "close": [200, 204, 20.6, 21], "prev_close": [198, 200, 20.4, 20.6], "volume": [10, 10, 100, 100],
    })
    adj = adjust_symbol(df)
    assert adj["close"].tolist() == pytest.approx([20, 20.4, 20.6, 21])
    assert adj["volume"].iloc[0] == pytest.approx(100)
    assert len(adj.attrs["actions"]) == 1


def test_trend_filter_band_hysteresis():
    close = pd.DataFrame({"X": [10, 10, 10, 10.05, 10.5, 9.95, 9.5]}, index=pd.bdate_range("2020-01-01", periods=7))
    t = trend_filter.targets(close, "X", sma=3, band=0.02)["X"].tolist()
    assert t[3] == 0.0  # 10.05 is not above SMA*1.02
    assert t[4] == 1.0
    assert t[6] == 0.0


def test_metrics_drawdown_and_months():
    eq = pd.Series([100, 120, 90, 130], index=pd.to_datetime(["2020-01-31", "2020-02-28", "2020-03-31", "2020-04-30"]))
    assert max_drawdown(eq) == pytest.approx(-0.25)
    s = summarize(eq)
    assert s["pct_positive_months"] == pytest.approx(0.5)


def test_bhavcopy_parsers_roundtrip():
    legacy = ("SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN,\n"
              "NIFTYBEES,EQ,100,101,99,100.5,100.4,99.8,1000,100500,02-JAN-2020,50,INF204KB14I2,\n")
    udiff = ("TradDt,BizDt,Sgmt,Src,FinInstrmTp,FinInstrmId,ISIN,TckrSymb,SctySrs,XpryDt,FininstrmActlXpryDt,"
             "StrkPric,OptnTp,FinInstrmNm,OpnPric,HghPric,LwPric,ClsPric,LastPric,PrvsClsgPric,UndrlygPric,"
             "SttlmPric,OpnIntrst,ChngInOpnIntrst,TtlTradgVol,TtlTrfVal,TtlNbOfTxsExctd,SsnId,NewBrdLotQty,"
             "Rmks,Rsvd1,Rsvd2,Rsvd3,Rsvd4\n"
             "2024-07-08,2024-07-08,CM,NSE,STK,1,INF204KB14I2,NIFTYBEES,EQ,,,,,NIP NIFTYBEES,270,272,269,271,271,"
             "270,,271,,,5000,1355000,300,F1,1,,,,,\n")

    def z(text, name):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(name, text)
        return buf.getvalue()

    a = bhavcopy.parse(bhavcopy._read_zip_csv(z(legacy, "cm.csv")))
    b = bhavcopy.parse(bhavcopy._read_zip_csv(z(udiff, "u.csv")))
    for f in (a, b):
        assert list(f.columns) == bhavcopy.COLUMNS
        assert f["symbol"].iloc[0] == "NIFTYBEES"
    assert a["date"].iloc[0] == pd.Timestamp("2020-01-02")
    assert b["close"].iloc[0] == 271


def test_store_uses_fallback_url_and_caches(tmp_path):
    udiff = ("TradDt,TckrSymb,SctySrs,OpnPric,HghPric,LwPric,ClsPric,PrvsClsgPric,TtlTradgVol,TtlTrfVal,"
             "TtlNbOfTxsExctd,ISIN\n2024-07-05,ABC,EQ,1,1,1,1,1,1,1,1,X\n")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("x.csv", udiff)
    calls = []

    def fetch(url):
        calls.append(url)
        return buf.getvalue() if "BhavCopy_NSE_CM" in url else None

    store = bhavcopy.BhavcopyStore(tmp_path, fetch=fetch, pause=0)
    day = dt.date(2024, 7, 5)
    assert store.get_day(day) is not None
    assert len(calls) == 2  # legacy tried first, then UDiFF
    store.get_day(day)
    assert len(calls) == 2  # served from cache
    assert store.get_day(dt.date(2024, 7, 6)) is None  # Saturday, no request
    assert len(calls) == 2


def test_make_folds_calendar_years():
    folds = list(make_folds(pd.Timestamp("2012-01-02"), pd.Timestamp("2024-12-31")))
    assert folds[0][2] == pd.Timestamp("2015-01-01")
    assert folds[-1][2] == pd.Timestamp("2024-01-01")


def test_walk_forward_runs_and_respects_holdout():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2014-01-01", "2026-06-30")
    px = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, len(idx))))
    close = pd.DataFrame({"E": px}, index=idx)
    open_ = close.shift(1).fillna(100.0)
    res, folds = walk_forward(open_, close, lambda c, **p: trend_filter.targets(c, "E", **p),
                              {"sma": [50, 200]}, pd.Timestamp("2025-01-01"), capital=50_000)
    assert res.equity.index[-1] < pd.Timestamp("2025-01-01")
    assert res.equity.index[0] >= pd.Timestamp("2017-01-01")
    assert len(folds) == 8


def test_legacy_two_digit_year_dates():
    raw = pd.DataFrame({"SYMBOL": ["A", "B"], "SERIES": ["EQ", "EQ"], "CLOSE": ["1", "2"],
                        "TIMESTAMP": ["13-Jul-20", "13-JUL-2020"]})
    assert (bhavcopy.parse(raw)["date"] == pd.Timestamp("2020-07-13")).all()


def test_adjust_split_when_prev_close_not_adjusted():
    df = pd.DataFrame({"date": pd.to_datetime(["2019-12-18", "2019-12-19", "2019-12-20"]),
                       "open": [1290.0, 129.2, 131.0], "high": [1295.0, 131.0, 132.0],
                       "low": [1285.0, 128.0, 129.0], "close": [1292.5, 130.2, 130.3],
                       "prev_close": [1286.2, 1292.5, 130.2]})
    out = adjust_symbol(df)
    assert out["close"].iloc[0] == pytest.approx(129.25)
    assert len(out.attrs["actions"]) == 1


# --- milestone 2: mean reversion ----------------------------------------------------
from funfin.strategies import mean_reversion as mr  # noqa: E402


def test_rsi2_extremes():
    idx = pd.bdate_range("2020-01-01", periods=6)
    c = pd.DataFrame({"UP": [1, 2, 3, 4, 5, 6], "DN": [6, 5, 4, 3, 2, 1]}, index=idx, dtype=float)
    r = mr.rsi(c, 2)
    assert r["UP"].iloc[-1] == 100 and r["DN"].iloc[-1] == pytest.approx(0)


def _mr_frame(n=260):
    idx = pd.bdate_range("2020-01-01", periods=n)
    up = np.linspace(100, 200, n)
    a = up.copy()
    a[230:233] = a[229] * np.array([0.97, 0.94, 0.92])  # sharp dip in an uptrend
    return pd.DataFrame({"A": a, "B": up}, index=idx)


def test_mr_enters_on_dip_and_exits_on_bounce():
    c = _mr_frame()
    uni = pd.DataFrame(True, index=c.index, columns=c.columns)
    w = mr.targets(c, uni, rsi_entry=10, exit_ma=5, max_hold=10, slots=2, trend=200)
    assert w["B"].sum() == 0                    # steady uptrend never oversold
    assert w["A"].iloc[229] == 0 and w["A"].iloc[230] == 0.5
    on = w["A"][w["A"] > 0]
    assert on.index[-1] < c.index[-1]           # bounce back above SMA5 closes it
    assert len(on) <= 10


def test_mr_time_stop_and_slots_cap():
    idx = pd.bdate_range("2020-01-01", periods=240)
    base = np.linspace(100, 300, 240)
    c = pd.DataFrame({s: base.copy() for s in "ABC"}, index=idx)
    for s in "ABC":  # all dip then keep sliding slowly: no bounce above SMA5
        c.loc[c.index[215:], s] = base[214] * (0.99 ** np.arange(1, 26))
    uni = pd.DataFrame(True, index=idx, columns=c.columns)
    w = mr.targets(c, uni, rsi_entry=30, exit_ma=5, max_hold=4, slots=2, trend=100)
    assert (w.sum(axis=1) <= 1 + 1e-9).all() and ((w > 0).sum(axis=1) <= 2).all()
    run = (w["A"] > 0).astype(int)
    longest = (run.groupby((run == 0).cumsum()).cumsum()).max()
    assert longest <= 4


def test_universe_is_point_in_time_and_monthly():
    idx = pd.bdate_range("2020-01-01", periods=80)
    c = pd.DataFrame(100.0, index=idx, columns=["A", "B"])
    t = pd.DataFrame({"A": 1e9, "B": 1e6}, index=idx)
    t.loc[idx[30]:, "B"] = 1e12  # B becomes the most liquid mid-February
    u = mr.liquid_universe(c, t, top_n=1, liq_days=10, min_history=5)
    feb = idx[(idx.month == 2)]
    assert u.loc[feb[0], "A"] and not u.loc[feb[0], "B"]  # ranked on January data
    mar = idx[(idx.month == 3)]
    assert u.loc[mar[0], "B"]


def test_stale_position_written_off():
    idx = pd.bdate_range("2020-01-01", periods=12)
    close = pd.DataFrame({"X": [100.0] * 4 + [np.nan] * 8}, index=idx)
    tgt = pd.DataFrame({"X": 1.0}, index=idx)
    res = run_backtest(close, close, tgt, capital=10_000, slippage=0.0, stale_exit_days=5)
    se = res.fills[res.fills["side"] == "stale_exit"]
    assert len(se) == 1 and se["price"].iloc[0] == pytest.approx(75.0)
    assert res.positions["X"].iloc[-1] == 0


def test_slot_engine_time_stop_and_cooldown():
    from funfin.strategies.momentum import slot_targets
    idx = pd.bdate_range("2020-01-01", periods=60)
    close = pd.DataFrame({"A": np.linspace(100, 160, 60), "B": np.linspace(100, 130, 60)}, index=idx)
    score = pd.DataFrame({"A": 2.0, "B": 1.0}, index=idx)
    w = slot_targets(close, score, slots=1, max_hold=20, cooldown=20)
    held_a = (w["A"] > 0).astype(int)
    runs = held_a.groupby((held_a != held_a.shift()).cumsum()).sum()
    assert runs.max() <= 20            # never held past the time stop
    assert (w.sum(axis=1) <= 1 + 1e-9).all()
    assert w["B"].iloc[21] == 1.0      # A cooling down, B takes the slot


def test_slot_engine_trailing_stop():
    from funfin.strategies.momentum import slot_targets
    idx = pd.bdate_range("2020-01-01", periods=10)
    close = pd.DataFrame({"A": [100, 110, 120, 105, 104, 103, 102, 101, 100, 99]}, index=idx, dtype=float)
    score = pd.DataFrame({"A": [1.0] + [np.nan] * 9}, index=idx)
    w = slot_targets(close, score, slots=1, trail=0.10)
    assert w["A"].iloc[2] == 1.0 and w["A"].iloc[3] == 0.0   # 105 < 120 * 0.9


def test_mtf_borrows_shortfall_and_charges_calendar_day_interest():
    from funfin.costs import ZERODHA_MTF, ZerodhaCosts
    free = ZerodhaCosts(stt_buy=0, stt_sell=0, exchange_txn=0, sebi_fee=0, stamp_buy=0,
                        dp_charge_per_sell=0)
    days = pd.bdate_range("2024-01-01", periods=12)  # Mon 1 Jan .. Tue 16 Jan
    px = pd.DataFrame({"A": 100.0}, index=days)
    tg = pd.DataFrame({"A": 0.0}, index=days)
    tg.iloc[0:6] = 1.5  # signals Mon 1..Mon 8: buy at Tue 2 open, sell at Wed 10 open (8 days)
    res = run_backtest(px, px, tg, capital=10_000, costs=free, slippage=0.0,
                       mtf=ZERODHA_MTF, leverage=1.5)
    # 150 shares; ₹5,000 + the buy-side MTF fee borrowed for 8 calendar days at 0.04%/day
    assert res.fills.iloc[0]["qty"] == 150
    fees = 2 * (15 + 15) * 1.18  # brokerage 0.3% of the ₹5,000 MTF leg = ₹15 (< ₹20 cap)
    expected = (5_000 + fees / 2) * ((1 + 0.0004) ** 5 * (1 + 0.0012) - 1)
    assert abs(res.total_interest - expected) < 1e-6
    assert abs(res.mtf_fees - fees) < 1e-6
    assert abs(res.equity.iloc[-1] - (10_000 - fees - res.total_interest)) < 1e-6


def test_no_mtf_means_no_leverage():
    days = pd.bdate_range("2024-01-01", periods=3)
    px = pd.DataFrame({"A": 100.0}, index=days)
    tg = pd.DataFrame({"A": 1.5}, index=days)
    import pytest
    with pytest.raises(ValueError):
        run_backtest(px, px, tg)


def test_weekend_sessions_are_fetched(tmp_path):
    import datetime as dt
    from funfin.data.bhavcopy import BhavcopyStore
    asked = []
    store = BhavcopyStore(tmp_path, fetch=lambda u: asked.append(u), pause=0)
    store.sync(dt.date(2020, 1, 31), dt.date(2020, 2, 3))
    assert any("cm01FEB2020" in u for u in asked)      # Saturday budget session
    assert not any("cm02FEB2020" in u for u in asked)  # ordinary Sunday
