"""Milestone 2: short-term mean reversion on liquid NSE stocks, walk-forward backtest.

Usage:
    python scripts/run_baseline.py sync --start 2012-01-01 --end 2024-12-31   # data first
    python scripts/run_mean_reversion.py run                                  # report into reports/
    python scripts/run_mean_reversion.py run --fill open --tag mr_open_fills  # raw next-day opens

The 2025-26 holdout is never loaded here: prices are read only up to 2024-12-31.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pickle
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from funfin.backtest import run_backtest, wide  # noqa: E402
from funfin.costs import EQUITY_DELIVERY, EQUITY_ETF_DELIVERY  # noqa: E402
from funfin.data.adjust import adjust_symbol  # noqa: E402
from funfin.data.bhavcopy import BhavcopyStore  # noqa: E402
from funfin.data.indices import IndexStore  # noqa: E402
from funfin.metrics import check, monthly_returns, summarize  # noqa: E402
from funfin.strategies import mean_reversion as mr  # noqa: E402
from funfin.walkforward import walk_forward  # noqa: E402

DATA = ROOT / "data"
REPORTS = ROOT / "reports"
HOLDOUT_START = pd.Timestamp("2025-01-01")
LAST_IN_SAMPLE = dt.date(2024, 12, 31)
CAPITAL = 50_000.0
SLIPPAGE = 0.001  # 0.1% per side: top-100 stocks, ₹10-20k orders, limit orders near VWAP
UNIVERSE = dict(top_n=100, liq_days=126, min_history=252, min_price=50.0, max_price=5_000.0)
GRID = {
    "rsi_entry": [5.0, 10.0, 20.0],
    "min_drop": [0.0, 0.10],
    "exit_ma": [5, 10],
    "slots": [3, 5],
    "use_regime": [False, True],
}
# index ETFs: same rules on NIFTYBEES / BANKBEES / JUNIORBEES, ETF delivery costs (no STT)
ETFS = ["NIFTYBEES", "BANKBEES", "JUNIORBEES"]
ETF_SLIPPAGE = 0.0005
ETF_GRID = {
    "rsi_entry": [5.0, 10.0, 20.0],
    "exit_ma": [3, 5],
    "slots": [1, 2],
    "use_regime": [False, True],
    "cooldown": [0],
}
BASELINE = {"name": "NIFTYBEES trend filter (milestone 1)", "cagr": 0.084, "sharpe": 0.88,
            "max_drawdown": -0.19, "pct_positive_months": 0.48}


# --------------------------------------------------------------------------- data
def load(start: str, shares_only: bool = True) -> tuple[pd.DataFrame, dict]:
    """Bhavcopy prices up to end-2024, split-adjusted.

    ``shares_only``: company shares only (ISIN INE...; ETFs and other funds, INF..., dropped),
    with EQ and BE (trade-for-trade) series merged. NSE moves stocks under surveillance into
    BE for weeks (SUZLON Oct 2023 - Jan 2024) and they stay tradable for delivery, so an
    EQ-only history shows a fake gap that the stale-exit rule would write off at -25%.
    ``shares_only=False`` keeps the old EQ-only load with funds, for the ETF run.
    """
    kind = "eqbe_shares" if shares_only else "eq_adjusted"
    cache = DATA / f"{kind}_{start}_{LAST_IN_SAMPLE}.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    t0 = time.time()
    series = ("EQ", "BE") if shares_only else ("EQ",)
    raw = BhavcopyStore(DATA / "bhavcopy").load(dt.date.fromisoformat(start), LAST_IN_SAMPLE, series=series)
    if raw.empty:
        sys.exit("no bhavcopy cached: run `python scripts/run_baseline.py sync` first")
    if shares_only:
        raw = raw[~raw["isin"].astype(str).str.startswith("INF")]
    raw = raw.dropna(subset=["close"])
    raw["_eq"] = raw["series"] == "EQ"  # if a symbol prints in both on one day, keep EQ
    raw = (raw.sort_values(["symbol", "date", "_eq"])
           .drop_duplicates(["symbol", "date"], keep="last").drop(columns="_eq"))
    print(f"loaded {len(raw):,} rows ({'+'.join(series)}), {raw['symbol'].nunique()} symbols in {time.time() - t0:.0f}s")
    parts, actions = [], {}
    for sym, g in raw.groupby("symbol", sort=False):
        adj = adjust_symbol(g)
        acts = adj.attrs.pop("actions")
        parts.append(adj)
        if len(acts):
            actions[sym] = acts
    px = pd.concat(parts, ignore_index=True)
    out = (px, actions)
    cache.write_bytes(pickle.dumps(out))
    return out


def frames(px: pd.DataFrame, fill: str):
    close = wide(px, "close")
    turnover = wide(px, "turnover")
    if fill == "open":
        exec_px = wide(px, "open")
    else:
        # adjust_symbol scales prices by f and volume by 1/f, so turnover / adjusted volume
        # is already the split-adjusted VWAP
        p = px.assign(vwap=px["turnover"] / px["volume"])
        ok = p["vwap"].between(p["low"] * 0.999, p["high"] * 1.001)
        p["vwap"] = p["vwap"].where(ok, (p["high"] + p["low"] + p["close"]) / 3)
        exec_px = wide(p, "vwap")
    return exec_px.reindex_like(close), close, turnover.reindex_like(close)


def nifty50(close_index: pd.DatetimeIndex) -> pd.Series | None:
    df = IndexStore(DATA / "indices").load(["Nifty 50"])
    if df.empty:
        return None
    s = df.drop_duplicates("date").set_index("date")["close"].sort_index()
    return s.reindex(close_index).ffill()


# --------------------------------------------------------------------------- run
def cmd_run(a):
    px, actions = load(a.start, shares_only=a.universe != "etf")
    px = px[px["date"] < HOLDOUT_START]
    etf = a.universe == "etf"
    if etf:
        px = px[px["symbol"].isin(ETFS)]
    exec_px, close, turnover = frames(px, a.fill)
    print(f"wide frames: {close.shape[0]} days x {close.shape[1]} symbols")

    if etf:
        uni = pd.DataFrame(True, index=close.index, columns=close.columns)
    else:
        uni = mr.liquid_universe(close, turnover, **UNIVERSE)
    ever = uni.any()
    cols = ever[ever].index
    close, exec_px, uni = close[cols], exec_px[cols], uni[cols]
    print(f"universe: {len(cols)} symbols ever in the top {UNIVERSE['top_n']}")
    alive_end = close.iloc[-5:].notna().any()
    dead = sorted(alive_end[~alive_end].index)
    regime = nifty50(close.index)
    if regime is None or regime.isna().all():
        print("no Nifty 50 index closes cached; regime filter disabled")
        regime = None

    costs = EQUITY_ETF_DELIVERY if etf else EQUITY_DELIVERY
    slippage = ETF_SLIPPAGE if etf else SLIPPAGE
    grid = ETF_GRID if etf else GRID
    bt = dict(capital=CAPITAL, costs=costs, slippage=slippage, stale_exit_days=5)

    def target_fn(c, **p):
        return mr.targets(c, uni.loc[c.index], regime, **p)

    t0 = time.time()
    res, folds = walk_forward(exec_px, close, target_fn, grid, HOLDOUT_START,
                              data_start=close.index[0], **bt)
    print(f"walk-forward done in {time.time() - t0:.0f}s")
    oos_start = res.equity.index[0]
    trades = res.trades_frame()
    oos = summarize(res.equity, trades, rf=a.rf)

    spliced = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    for f in folds:
        m = (spliced.index >= f.test_start) & (spliced.index <= f.test_end)
        spliced.loc[m] = target_fn(close, **f.params).loc[m]
    stress = {}
    bt2 = {**bt, "costs": costs.scaled(2), "slippage": slippage * 2}
    r = run_backtest(exec_px, close, spliced, start=oos_start, **bt2)
    stress["2x costs and slippage"] = summarize(r.equity, r.trades_frame(), rf=a.rf)
    r = run_backtest(exec_px, close, spliced.shift(1).fillna(0.0), start=oos_start, **bt)
    stress["entries and exits 1 day late"] = summarize(r.equity, r.trades_frame(), rf=a.rf)
    r = run_backtest(exec_px, close, spliced, start=oos_start, **{**bt, "costs": EQUITY_DELIVERY.scaled(0), "slippage": 0.0})
    stress["no costs, no slippage (edge before costs)"] = summarize(r.equity, r.trades_frame(), rf=a.rf)

    # one fixed, untuned parameter set (classic RSI(2) settings) as a check on tuning luck
    fixed = dict(rsi_entry=10.0, exit_ma=5, max_hold=10, slots=1 if etf else 5, use_regime=False)
    r = run_backtest(exec_px, close, target_fn(close, **fixed), start=oos_start, **bt)
    stress[f"fixed params {fixed}"] = summarize(r.equity, r.trades_frame(), rf=a.rf)

    if not etf:
        # survivorship illustration: same rules, universe limited to stocks still trading at end-2024
        surv_cols = alive_end[alive_end].index
        uni_s = uni.copy()
        uni_s.loc[:, ~uni_s.columns.isin(surv_cols)] = False
        r = run_backtest(exec_px, close, mr.targets(close, uni_s, regime, **fixed), start=oos_start, **bt)
        stress["fixed params, survivors-only universe (biased, for comparison)"] = summarize(
            r.equity, r.trades_frame(), rf=a.rf)

    yearly = res.equity.resample("YE").last().pct_change()
    yearly.iloc[0] = res.equity.resample("YE").last().iloc[0] / res.equity.iloc[0] - 1
    stale = res.fills[res.fills["side"] == "stale_exit"]

    report = {
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "data": {"first": str(close.index[0].date()), "last": str(close.index[-1].date()),
                 "days": int(len(close)), "universe_symbols": int(len(cols)),
                 "universe_symbols_gone_by_end_2024": dead,
                 "regime_series": "Nifty 50" if regime is not None else None},
        "assumptions": {"capital": CAPITAL, "slippage_per_side": slippage, "fill": a.fill,
                        "costs": ("Zerodha equity-ETF delivery (Dec 2026): STT 0.001% sell only, stamp 0.015% buy, "
                                  "DP ₹15.34 per scrip per sell day, txn+SEBI+GST") if etf else
                                 ("Zerodha equity delivery (Dec 2026): STT 0.1% both sides, stamp 0.015% buy, "
                                  "DP ₹15.34 per scrip per sell day, txn+SEBI+GST"),
                        "universe": ETFS if etf else UNIVERSE, "grid": grid, "rf_for_sharpe": a.rf,
                        "stale_exit": "held stock with no close for 5 sessions is sold at last close -25%"},
        "folds": [{"train": f"{f.train_start.date()}..{f.train_end.date()}",
                   "test": f"{f.test_start.date()}..{f.test_end.date()}",
                   "params": f.params, "train_sharpe": round(f.train_score, 3)} for f in folds],
        "oos": oos,
        "baseline": BASELINE,
        "stress": stress,
        "yearly_returns": {str(k.year): float(v) for k, v in yearly.items()},
        "stale_exits": stale[["date", "symbol"]].astype(str).to_dict("records"),
        "trade_stats": _trade_stats(trades),
        "criteria": check(oos, benchmark_cagr=BASELINE["cagr"]),
    }
    REPORTS.mkdir(exist_ok=True)
    tag = a.tag or ("mean_reversion_etf" if etf else "mean_reversion")
    (REPORTS / f"{tag}.json").write_text(json.dumps(report, indent=2, default=_jsonable))
    pd.DataFrame({"mean_reversion": res.equity}).to_csv(REPORTS / f"{tag}_equity.csv")
    monthly_returns(res.equity).to_csv(REPORTS / f"{tag}_monthly.csv", header=["ret"])
    trades.to_csv(REPORTS / f"{tag}_trades.csv", index=False)
    (REPORTS / f"{tag}.md").write_text(render_md(report, a.fill, etf))
    print((REPORTS / f"{tag}.md").read_text())


def _trade_stats(tr: pd.DataFrame) -> dict:
    c = tr.dropna(subset=["exit_date"])
    if c.empty:
        return {}
    return {"closed_trades": int(len(c)), "avg_hold_bars": float(c["bars_held"].mean()),
            "avg_win": float(c.loc[c["ret"] > 0, "ret"].mean()),
            "avg_loss": float(c.loc[c["ret"] <= 0, "ret"].mean()),
            "worst_trade": float(c["ret"].min()), "best_trade": float(c["ret"].max()),
            "costs_share_of_gross": float(c["costs"].sum() / (c["pnl"] + c["costs"]).clip(lower=0).sum())
            if (c["pnl"] + c["costs"]).clip(lower=0).sum() > 0 else float("nan"),
            "trades_per_year": float(len(c) / max(1e-9, (c["exit_date"].max() - c["entry_date"].min()).days / 365.25))}


def _jsonable(o):
    if hasattr(o, "item"):
        return o.item()
    return str(o)


def render_md(r, fill, etf=False) -> str:
    def row(name, s):
        return (f"| {name} | {s['cagr']:.1%} | {s['sharpe']:.2f} | {s['max_drawdown']:.1%} | "
                f"{s['pct_positive_months']:.0%} | {s['longest_losing_streak_m']} | {s['trades']} | "
                f"₹{s['final_equity']:,.0f} |")

    o, b = r["oos"], r["baseline"]
    if etf:
        title = "# Milestone 2b: short-term mean reversion on index ETFs"
        uni_txt = f"Universe: {', '.join(r['assumptions']['universe'])}. Costs: Zerodha ETF delivery."
    else:
        title = "# Milestone 2: short-term mean reversion on liquid NSE stocks"
        uni_txt = (f"Universe: top {r['assumptions']['universe']['top_n']} EQ stocks by 6-month median "
                   "turnover, rebuilt monthly from the full bhavcopy (includes stocks later delisted: "
                   f"{len(r['data']['universe_symbols_gone_by_end_2024'])} of {r['data']['universe_symbols']} "
                   "were gone by end-2024). Costs: Zerodha equity delivery.")
    lines = [
        title,
        "",
        f"Out-of-sample {o['start']} to {o['end']}, walk-forward (3-year train, 1-year test, best train "
        f"Sharpe picks next year's params), ₹{r['assumptions']['capital']:,.0f} start, "
        f"{r['assumptions']['slippage_per_side']:.2%} slippage per side, fills at next "
        f"day's {'VWAP' if fill == 'vwap' else 'open'}. {uni_txt} 2025 onward is locked as holdout and "
        "not loaded.",
        "",
        "| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |",
        "|---|---|---|---|---|---|---|---|",
        row("Mean reversion (walk-forward OOS)", o),
        f"| {b['name']} | {b['cagr']:.1%} | {b['sharpe']:.2f} | {b['max_drawdown']:.1%} | "
        f"{b['pct_positive_months']:.0%} | 5 | 37 | ₹111,572 |",
    ]
    lines += [row(k, v) for k, v in r["stress"].items()]
    lines += ["", "## Pass criteria (walk-forward OOS)", ""]
    lines += [f"- {k}: {'pass' if v else 'FAIL'}" for k, v in r["criteria"].items()]
    lines += ["", "## Calendar-year returns (OOS)", "", "| Year | Return |", "|---|---|"]
    lines += [f"| {y} | {v:.1%} |" for y, v in r["yearly_returns"].items()]
    ts = r["trade_stats"]
    if ts:
        lines += ["", "## Trades", "",
                  f"{ts['closed_trades']} closed trades ({ts['trades_per_year']:.0f}/yr), average hold "
                  f"{ts['avg_hold_bars']:.1f} sessions, win rate {o['win_rate']:.0%}, average trade "
                  f"{o['avg_trade_ret']:.2%} after costs (avg win {ts['avg_win']:.2%}, avg loss "
                  f"{ts['avg_loss']:.2%}, worst {ts['worst_trade']:.1%}). Charges were "
                  f"₹{o['total_trade_costs']:,.0f} in total. Stale write-offs: {len(r['stale_exits'])}."]
    lines += ["", "## Chosen parameters per test year", "", "| Train | Test | Params | Train Sharpe |",
              "|---|---|---|---|"]
    lines += [f"| {f['train']} | {f['test']} | {f['params']} | {f['train_sharpe']} |" for f in r["folds"]]
    lines.append("")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--start", default="2012-01-01")
    r.add_argument("--rf", type=float, default=0.0)
    r.add_argument("--tag")
    r.add_argument("--fill", choices=["vwap", "open"], default="vwap")
    r.add_argument("--universe", choices=["stocks", "etf"], default="stocks")
    a = p.parse_args()
    {"run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
