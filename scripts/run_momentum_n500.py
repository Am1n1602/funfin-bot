"""Milestone 3: momentum, breakout and event strategies on a Nifty 500 universe, 80/20 split.

Usage:
    python scripts/run_baseline.py sync --start 2012-01-01 --end 2026-12-14   # data first
    python scripts/run_momentum_n500.py run                       # every strategy
    python scripts/run_momentum_n500.py run --only breakout,momentum

Protocol (aman's standing rule, 16 Dec 2026): every strategy is tested on the Nifty 500
universe with an 80/20 train/test split of the evaluation period 2013-01-01 to 2024-12-31
(2012 is indicator warm-up only). 2025-26 stays an untouched holdout, matching the
mean-reversion re-run, so results line up across strategies.

* Each strategy has a small parameter grid. Every combination is backtested on the train
  80% only, and the one with the best train Sharpe is the strategy's pick.
* The pick is then run once on the test 20%, starting from fresh ₹50,000 cash. The pass
  bar is judged on that test run alone.
* For transparency the other grid points are also run on the test window and reported as
  a distribution (median test Sharpe, how many would pass). They are never used to choose.
* Trials are counted in the report so the luck of picking the best of N can be judged.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from funfin.backtest import run_backtest, wide  # noqa: E402
from funfin.costs import EQUITY_DELIVERY  # noqa: E402
from funfin.data.adjust import adjust_symbol  # noqa: E402
from funfin.data.bhavcopy import BhavcopyStore  # noqa: E402
from funfin.data.indices import IndexStore  # noqa: E402
from funfin.metrics import check, monthly_returns, summarize  # noqa: E402
from funfin.strategies import momentum as mo  # noqa: E402
from funfin.walkforward import param_grid  # noqa: E402

DATA = ROOT / "data"
REPORTS = ROOT / "reports" / "nifty500"
CAPITAL = 50_000.0
SLIPPAGE = 0.001  # 0.1% per side: limit orders near VWAP on Nifty 500 names, ₹10k tickets
EVAL_START = pd.Timestamp("2013-01-01")
TRAIN_FRAC = 0.8
DATA_END = "2026-12-14"  # last cached day; the pickle covers it, runs slice to --end
MAX_ENTRY_PRICE = 8_000.0
ENGINE = dict(slots=5, max_hold=20, cooldown=20)
BASELINE = {"name": "NIFTYBEES trend filter (M1, walk-forward 2015-24)", "cagr": 0.084, "sharpe": 0.88,
            "max_drawdown": -0.19, "pct_positive_months": 0.48}

# name -> (description, score-parameter grid, engine-parameter grid)
STRATEGIES = {
    "breakout": (
        "New N-day closing high on heavy volume, above the 200-day average",
        {"lookback": [55, 252], "vol_mult": [1.5, 2.5]},
        {"trail": [0.0, 0.10], "regime": [False, True]},
    ),
    "momentum": (
        "Cross-sectional momentum: strongest N-day return (or return/volatility) in the universe",
        {"lookback": [63, 126, 252], "risk_adj": [False, True]},
        {"regime": [False, True]},
    ),
    "lowvol_momentum": (
        "Momentum among the calmest 30-50% of the universe",
        {"lookback": [126, 252], "vol_pct": [0.3, 0.5]},
        {"regime": [False, True]},
    ),
    "high52": (
        "Near the 52-week high (George-Hwang anchor effect)",
        {"near": [0.90, 0.97]},
        {"trail": [0.0, 0.10], "regime": [False, True]},
    ),
    "squeeze_breakout": (
        "Volatility-contraction (squeeze) breakout",
        {"pct": [0.10, 0.25], "lookback": [20, 55]},
        {"regime": [False, True]},
    ),
    "gap_drift": (
        "Post-announcement drift proxy: big gap up on 2-4x volume that holds into the close",
        {"min_gap": [0.03, 0.05], "vol_mult": [2.0, 4.0]},
        {"trail": [0.0, 0.10], "regime": [False, True]},
    ),
    # round 2 (added after seeing round-1 results; counted as new trials)
    "residual_momentum": (
        "Residual momentum: beta-stripped 12-1 month return over its own volatility",
        {"lookback": [126, 252]},
        {"regime": [False, True]},
    ),
    "momentum_pullback": (
        "Buy a 5-day dip of 5-8% in a top-20% momentum stock",
        {"dip": [0.05, 0.08]},
        {"trail": [0.0, 0.10], "regime": [False, True]},
    ),
    "lowvol_high52": (
        "Calm stock (bottom 30-50% volatility) within 10% of its 52-week high, by 12-month return",
        {"vol_pct": [0.3, 0.5]},
        {"regime": [True], "regime_exit": [False, True]},
    ),
}


# --------------------------------------------------------------------------- data
def load(end: str) -> pd.DataFrame:
    """Company shares only (ISIN INE...; ETFs and other funds, ISIN INF..., are dropped), with EQ
    and BE (trade-for-trade) series merged: NSE moves stocks under surveillance into BE for weeks
    (SUZLON Oct 2023 - Jan 2024) and they stay tradable for delivery, so an EQ-only history
    shows a fake gap that the stale-exit rule would write off at -25%."""
    cache = DATA / f"eqbe_shares_2012-01-01_{end}.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    t0 = time.time()
    raw = BhavcopyStore(DATA / "bhavcopy").load(dt.date(2012, 1, 1), dt.date.fromisoformat(end),
                                                series=("EQ", "BE"))
    if raw.empty:
        sys.exit("no bhavcopy cached: run `python scripts/run_baseline.py sync` first")
    raw = raw[~raw["isin"].astype(str).str.startswith("INF")]
    raw["_eq"] = raw["series"] == "EQ"
    raw = (raw.dropna(subset=["close"]).sort_values(["symbol", "date", "_eq"])
           .drop_duplicates(["symbol", "date"], keep="last").drop(columns="_eq"))
    print(f"loaded {len(raw):,} EQ rows, {raw['symbol'].nunique()} symbols in {time.time() - t0:.0f}s")
    parts = []
    for _, g in raw.groupby("symbol", sort=False):
        adj = adjust_symbol(g)
        adj.attrs.pop("actions", None)
        parts.append(adj)
    px = pd.concat(parts, ignore_index=True)
    cache.write_bytes(pickle.dumps(px))
    return px


def build_frames(px: pd.DataFrame) -> dict[str, pd.DataFrame]:
    p = px.assign(vwap=px["turnover"] / px["volume"])
    ok = p["vwap"].between(p["low"] * 0.999, p["high"] * 1.001)
    p["vwap"] = p["vwap"].where(ok, (p["high"] + p["low"] + p["close"]) / 3)
    close = wide(p, "close")
    f = {"close": close}
    for k in ("open", "high", "low", "volume", "turnover", "vwap"):
        f[k] = wide(p, k).reindex_like(close)
    return f


NIFTY500_NAMES = ["Nifty 500", "CNX 500", "S&P CNX 500", "CNX500"]  # renamed over the years


def index_series(names: list[str], dates: pd.DatetimeIndex) -> pd.Series | None:
    df = IndexStore(DATA / "indices").load(names)
    if df.empty:
        return None
    s = df.drop_duplicates("date").set_index("date")["close"].sort_index()
    return s.reindex(dates).ffill()


def split_date(dates: pd.DatetimeIndex) -> pd.Timestamp:
    ev = dates[dates >= EVAL_START]
    return ev[int(len(ev) * TRAIN_FRAC)]


# --------------------------------------------------------------------------- strategies
def make_score(name: str, f: dict, uni: pd.DataFrame, **p) -> pd.DataFrame:
    c = f["close"]
    uni = uni & (c <= MAX_ENTRY_PRICE)  # a 5-slot ₹50k book can't buy a share above ~₹10k
    if name == "breakout":
        return mo.breakout_score(c, f["volume"], uni, **p)
    if name == "momentum":
        return mo.momentum_score(c, uni, **p)
    if name == "lowvol_momentum":
        return mo.lowvol_momentum_score(c, uni, **p)
    if name == "high52":
        return mo.high52_score(c, uni, **p)
    if name == "squeeze_breakout":
        return mo.squeeze_breakout_score(c, f["high"], f["low"], uni, **p)
    if name == "gap_drift":
        return mo.gap_drift_score(c, f["open"], f["volume"], uni, **p)
    if name == "residual_momentum":
        return mo.residual_momentum_score(c, uni, f["index"], **p)
    if name == "momentum_pullback":
        return mo.momentum_pullback_score(c, uni, **p)
    if name == "lowvol_high52":
        return mo.lowvol_high52_score(c, uni, **p)
    raise KeyError(name)


def make_targets(score, close, regime_arr, regime=False, regime_exit=False, **eng):
    use = regime or regime_exit
    return mo.slot_targets(close, score, regime=regime_arr if use else None,
                           regime_exit=regime_exit, **{**ENGINE, **eng})


# --------------------------------------------------------------------------- run
def cmd_run(a):
    px = load(DATA_END)
    px = px[px["date"] <= pd.Timestamp(a.end)]  # 2025-26 holdout is never evaluated here
    t0 = time.time()
    f = build_frames(px)
    close = f["close"]
    uni = mo.nifty500_universe(close, f["turnover"])
    ever = uni.any()
    cols = ever[ever].index
    f = {k: v[cols] for k, v in f.items()}
    uni = uni[cols]
    close = f["close"]
    print(f"frames {close.shape} ({len(cols)} symbols ever in the Nifty 500 proxy) in {time.time() - t0:.0f}s")

    n500 = index_series(NIFTY500_NAMES, close.index)
    regime_arr = mo.market_ok(n500, close.index)
    f["index"] = n500
    split = split_date(close.index)
    last = close.index[-1]
    train = (EVAL_START, split - pd.Timedelta(days=1))
    test = (split, last)
    print(f"train {train[0].date()}..{train[1].date()}  test {test[0].date()}..{test[1].date()}")
    bt = dict(capital=CAPITAL, costs=EQUITY_DELIVERY, slippage=SLIPPAGE, stale_exit_days=5)

    bench = {}
    if n500 is not None:
        for k, (s, e) in {"train": train, "test": test}.items():
            ser = n500[(n500.index >= s) & (n500.index <= e)].dropna()
            bench[k] = summarize(ser / ser.iloc[0] * CAPITAL)

    names = a.only.split(",") if a.only else list(STRATEGIES)
    REPORTS.mkdir(parents=True, exist_ok=True)
    summary_rows = {}
    for name in names:
        desc, sgrid, egrid = STRATEGIES[name]
        t1 = time.time()
        runs = []
        for sp in param_grid(sgrid):
            score = make_score(name, f, uni, **sp)
            for ep in param_grid(egrid):
                tg = make_targets(score, close, regime_arr, **ep)
                r_tr = run_backtest(f["vwap"], close, tg, start=train[0], end=train[1], **bt)
                r_te = run_backtest(f["vwap"], close, tg, start=test[0], end=test[1], **bt)
                s_tr = summarize(r_tr.equity, r_tr.trades_frame())
                s_te = summarize(r_te.equity, r_te.trades_frame())
                runs.append({"params": {**sp, **ep}, "train": s_tr, "test": s_te,
                             "tg": tg, "r_te": r_te, "r_tr": r_tr})
                print(f"  {name} {sp} {ep}: train Sharpe {s_tr['sharpe']:.2f} CAGR {s_tr['cagr']:.1%} | "
                      f"test Sharpe {s_te['sharpe']:.2f} CAGR {s_te['cagr']:.1%} DD {s_te['max_drawdown']:.1%}",
                      flush=True)
        best = max(runs, key=lambda r: r["train"]["sharpe"] if pd.notna(r["train"]["sharpe"]) else -9)
        stress = {}
        r = run_backtest(f["vwap"], close, best["tg"], start=test[0], end=test[1],
                         **{**bt, "costs": EQUITY_DELIVERY.scaled(2), "slippage": SLIPPAGE * 2})
        stress["test, 2x costs and slippage"] = summarize(r.equity, r.trades_frame())
        r = run_backtest(f["vwap"], close, best["tg"].shift(1).fillna(0.0), start=test[0], end=test[1], **bt)
        stress["test, orders 1 day late"] = summarize(r.equity, r.trades_frame())
        r = run_backtest(f["open"], close, best["tg"], start=test[0], end=test[1], **bt)
        stress["test, fills at raw open"] = summarize(r.equity, r.trades_frame())
        te_sharpes = np.array([x["test"]["sharpe"] for x in runs], dtype=float)
        test_crit = check(best["test"], benchmark_cagr=bench.get("test", {}).get("cagr"))
        rep = {
            "strategy": name, "description": desc,
            "generated": dt.datetime.now().isoformat(timespec="seconds"),
            "train_window": [str(train[0].date()), str(train[1].date())],
            "test_window": [str(test[0].date()), str(test[1].date())],
            "universe": f"{len(cols)} symbols ever in the point-in-time Nifty 500 proxy",
            "engine": ENGINE, "slippage_per_side": SLIPPAGE, "trials": len(runs),
            "chosen_params": best["params"], "train": best["train"], "test": best["test"],
            "test_criteria": test_crit, "stress": stress, "benchmark_nifty500_index": bench,
            "grid_on_test": {"median_sharpe": float(np.nanmedian(te_sharpes)),
                             "min_sharpe": float(np.nanmin(te_sharpes)),
                             "max_sharpe": float(np.nanmax(te_sharpes)),
                             "n_passing_all": int(sum(all(check(x["test"]).values()) for x in runs))},
            "all_runs": [{"params": x["params"], "train": _short(x["train"]), "test": _short(x["test"])}
                         for x in runs],
        }
        (REPORTS / f"{name}.json").write_text(json.dumps(rep, indent=2, default=_jsonable))
        best["r_te"].trades_frame().to_csv(REPORTS / f"{name}_test_trades.csv", index=False)
        pd.DataFrame({"train": best["r_tr"].equity}).to_csv(REPORTS / f"{name}_train_equity.csv")
        pd.DataFrame({"test": best["r_te"].equity}).to_csv(REPORTS / f"{name}_test_equity.csv")
        monthly_returns(best["r_te"].equity).to_csv(REPORTS / f"{name}_test_monthly.csv", header=["ret"])
        summary_rows[name] = rep
        print(f"{name}: {len(runs)} trials in {time.time() - t1:.0f}s; pick {best['params']} -> "
              f"test {_line(best['test'])}", flush=True)

    # merge with earlier results so `--only` reruns keep the full table
    allp = REPORTS / "summary.json"
    prev = json.loads(allp.read_text()) if allp.exists() else {}
    prev.update({k: {kk: v[kk] for kk in ("description", "train_window", "test_window", "trials",
                                           "chosen_params", "train", "test", "test_criteria", "stress",
                                           "grid_on_test", "benchmark_nifty500_index")}
                 for k, v in summary_rows.items()})
    allp.write_text(json.dumps(prev, indent=2, default=_jsonable))
    (REPORTS / "summary.md").write_text(render_md(prev))
    print((REPORTS / "summary.md").read_text())


def _short(s: dict) -> dict:
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()
            if k in ("cagr", "sharpe", "max_drawdown", "pct_positive_months", "trades", "win_rate")}


def _line(s: dict) -> str:
    return (f"CAGR {s['cagr']:.1%}, Sharpe {s['sharpe']:.2f}, DD {s['max_drawdown']:.1%}, "
            f"+months {s['pct_positive_months']:.0%}, trades {s['trades']}")


def _jsonable(o):
    if hasattr(o, "item"):
        return o.item()
    return str(o)


def render_md(rs: dict) -> str:
    any_r = next(iter(rs.values()))
    tr, te = any_r["train_window"], any_r["test_window"]
    lines = [
        "# Milestone 3: momentum and newer strategies on Nifty 500 (80/20 split)",
        "",
        f"Train (80%): {tr[0]} to {tr[1]}. Test (20%): {te[0]} to {te[1]}. Universe: point-in-time "
        "Nifty 500 proxy (top 500 EQ stocks by 6-month median traded value, rebuilt monthly, delisted "
        "stocks included). ₹50,000 start in each window, 5 equal slots, max 20 sessions per holding, "
        "fills at next day's VWAP with 0.1% slippage per side plus Zerodha delivery charges. Each "
        "strategy's parameters were picked on train Sharpe only; the test column is one run of that pick.",
        "",
        "Bar on the test window: >=60% positive months, max drawdown under 15%, Sharpe above 1.",
        "",
        "| Strategy | Trials | Train CAGR | Train Sharpe | Train max DD | Train +months | Test CAGR | Test Sharpe | Test max DD | Test +months "
        "| Test trades | Median test Sharpe (all trials) | Passes bar |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for k, r in rs.items():
        t, s = r["train"], r["test"]
        c = r["test_criteria"]
        core = c["positive_months>=60%"] and c["max_dd<15%"] and c["sharpe>1"]
        lines.append(f"| {k} | {r['trials']} | {t['cagr']:.1%} | {t['sharpe']:.2f} | "
                     f"{t['max_drawdown']:.1%} | {t['pct_positive_months']:.0%} | {s['cagr']:.1%} | "
                     f"{s['sharpe']:.2f} | {s['max_drawdown']:.1%} | {s['pct_positive_months']:.0%} | "
                     f"{s['trades']} | {r['grid_on_test']['median_sharpe']:.2f} | {'yes' if core else 'no'} |")
    b = any_r.get("benchmark_nifty500_index", {})
    if b:
        lines.append(f"| Nifty 500 index buy-and-hold (no costs) | - | {b['train']['cagr']:.1%} | "
                     f"{b['train']['sharpe']:.2f} | {b['train']['max_drawdown']:.1%} | "
                     f"{b['train']['pct_positive_months']:.0%} | {b['test']['cagr']:.1%} | {b['test']['sharpe']:.2f} | "
                     f"{b['test']['max_drawdown']:.1%} | {b['test']['pct_positive_months']:.0%} | - | - | - |")
    lines += ["", f"Total trials across strategies: {sum(r['trials'] for r in rs.values())}.", "",
              "## Picks and stress tests (test window)", ""]
    for k, r in rs.items():
        lines.append(f"**{k}**: {r['description']}. Pick: `{r['chosen_params']}`.")
        for sk, sv in r["stress"].items():
            lines.append(f"- {sk}: CAGR {sv['cagr']:.1%}, Sharpe {sv['sharpe']:.2f}, DD {sv['max_drawdown']:.1%}")
        lines.append("")
    return "\n".join(lines)


def cmd_report(a):
    rs = json.loads((REPORTS / "summary.json").read_text())
    (REPORTS / "summary.md").write_text(render_md(rs))
    print((REPORTS / "summary.md").read_text())


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--end", default="2024-12-31", help="last day of the train+test period")
    r.add_argument("--only")
    sub.add_parser("report", help="re-render summary.md from summary.json")
    a = p.parse_args()
    {"run": cmd_run, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
