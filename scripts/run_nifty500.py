"""Milestone 2 re-run: mean reversion on a Nifty 500 universe with an 80/20 train/test split.

Two universes, because NSE does not publish past Nifty 500 member lists in a form we can
download here:

* ``n500_now``: today's Nifty 500 list (funfin/data/static/ind_nifty500list_*.csv), matched to
  past symbols by ISIN. This has look-ahead/survivorship bias: it only contains companies that
  did well enough to be in the index in Dec 2026.
* ``n500_pit``: point-in-time proxy, the top 500 EQ stocks by 6-month median turnover, rebuilt
  monthly from the full bhavcopy of that time (Nifty 500 is roughly the top 500 by market cap,
  which overlaps heavily with the most traded 500). No look-ahead.

Split: the pre-holdout days 2013-01..2024-12 (2012 is indicator warm-up) are split 80/20 in
time. Parameters are chosen on the first 80% by Sharpe and run once on the last 20%.
The 2025-26 holdout stays locked and is not loaded.

Usage:
    python scripts/run_nifty500.py
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from funfin.backtest import run_backtest  # noqa: E402
from funfin.costs import EQUITY_DELIVERY  # noqa: E402
from funfin.metrics import check, summarize  # noqa: E402
from funfin.strategies import mean_reversion as mr  # noqa: E402
from funfin.walkforward import train_test_split, walk_forward  # noqa: E402
import run_mean_reversion as base  # noqa: E402

LIST = sorted((ROOT / "funfin" / "data" / "static").glob("ind_nifty500list_*.csv"))[-1]
UNI = dict(top_n=500, liq_days=126, min_history=252, min_price=50.0, max_price=5_000.0)
GRID = base.GRID
FIXED = dict(rsi_entry=10.0, exit_ma=5, max_hold=10, slots=5, use_regime=False)


def n500_symbols(px: pd.DataFrame) -> set[str]:
    lst = pd.read_csv(LIST)
    isins, syms = set(lst["ISIN Code"].str.strip()), set(lst["Symbol"].str.strip())
    by_isin = set(px.loc[px["isin"].isin(isins), "symbol"].unique())
    return by_isin | (syms & set(px["symbol"].unique()))


def run_one(name, exec_px, close, uni, regime, bt):
    ever = uni.any()
    cols = ever[ever].index
    c, e, u = close[cols], exec_px[cols], uni[cols]

    def tf(cc, **p):
        return mr.targets(cc, u.loc[cc.index], regime, **p)

    train, test, sp = train_test_split(e, c, tf, GRID, base.HOLDOUT_START, train_frac=0.8, **bt)
    out = {
        "universe_symbols": int(len(cols)),
        "split": {"train": f"{sp.train_start.date()}..{sp.train_end.date()}",
                  "test": f"{sp.test_start.date()}..{sp.test_end.date()}",
                  "chosen_params": sp.params, "train_sharpe": round(float(sp.train_score), 3),
                  "top5_train": [(p, round(float(s), 3)) for p, s in sp.ranking[:5]]},
        "train": summarize(train.equity, train.trades_frame()),
        "test": summarize(test.equity, test.trades_frame()),
    }
    out["test_criteria"] = check(out["test"])
    tgt = tf(c, **sp.params)
    g = run_backtest(e, c, tgt, start=sp.test_start, **{**bt, "costs": EQUITY_DELIVERY.scaled(0), "slippage": 0.0})
    out["test_before_costs"] = summarize(g.equity, g.trades_frame())
    g = run_backtest(e, c, tgt, start=sp.test_start, **{**bt, "costs": EQUITY_DELIVERY.scaled(2),
                                                         "slippage": bt["slippage"] * 2})
    out["test_2x_costs"] = summarize(g.equity, g.trades_frame())
    g = run_backtest(e, c, tf(c, **FIXED), start=sp.test_start, **bt)
    out["test_fixed_classic_rsi2"] = summarize(g.equity, g.trades_frame())
    wf, folds = walk_forward(e, c, tf, GRID, base.HOLDOUT_START, data_start=c.index[0], **bt)
    out["walk_forward_2015_24"] = summarize(wf.equity, wf.trades_frame())
    print(f"[{name}] done: test {out['test']['cagr']:.1%} / Sharpe {out['test']['sharpe']:.2f}", flush=True)
    return out, test


def main():
    px, _ = base.load("2012-01-01")
    px = px[px["date"] < base.HOLDOUT_START]
    exec_px, close, turnover = base.frames(px, "vwap")
    regime = base.nifty50(close.index)
    bt = dict(capital=base.CAPITAL, costs=EQUITY_DELIVERY, slippage=base.SLIPPAGE, stale_exit_days=5)

    now = n500_symbols(px)
    uni_now = mr.liquid_universe(close, turnover[turnover.columns.intersection(sorted(now))]
                                 .reindex(columns=turnover.columns), **UNI)
    uni_pit = mr.liquid_universe(close, turnover, **UNI)

    res, tests = {}, {}
    for name, uni in (("n500_pit", uni_pit), ("n500_now", uni_now)):
        res[name], tests[name] = run_one(name, exec_px, close, uni, regime, bt)
    report = {
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "list_file": LIST.name, "list_symbols_matched": len(now),
        "assumptions": {"capital": base.CAPITAL, "slippage_per_side": base.SLIPPAGE, "fill": "next-day VWAP",
                        "universe_filters": UNI, "grid": GRID, "split": "80/20 chronological on 2013-2024",
                        "holdout": "2025-26 locked, not loaded"},
        "results": res,
    }
    base.REPORTS.mkdir(exist_ok=True)
    (base.REPORTS / "nifty500_split.json").write_text(json.dumps(report, indent=2, default=base._jsonable))
    pd.DataFrame({k: v.equity for k, v in tests.items()}).to_csv(base.REPORTS / "nifty500_split_test_equity.csv")
    for k, v in tests.items():
        v.trades_frame().to_csv(base.REPORTS / f"nifty500_split_{k}_test_trades.csv", index=False)
    (base.REPORTS / "nifty500_split.md").write_text(render(report))
    print((base.REPORTS / "nifty500_split.md").read_text())


def render(r) -> str:
    def row(name, s):
        return (f"| {name} | {s['start']}..{s['end']} | {s['cagr']:.1%} | {s['sharpe']:.2f} | "
                f"{s['max_drawdown']:.1%} | {s['pct_positive_months']:.0%} | {s['trades']} | "
                f"{s.get('avg_trade_ret', float('nan')):.2%} |")

    names = {"n500_pit": "Nifty 500 proxy, point in time (top 500 by turnover)",
             "n500_now": "Today's Nifty 500 list (look-ahead biased)"}
    L = ["# Mean reversion on Nifty 500, 80/20 train/test split", "",
         "Train on the first 80% of 2013-2024 trading days, pick the best-Sharpe parameters, run them once "
         "on the last 20%. ₹50,000, Zerodha delivery costs, 0.10% slippage per side, next-day VWAP fills. "
         "The 2025-26 holdout stays locked.", "",
         "| Run | Period | CAGR | Sharpe | Max DD | Positive months | Trades | Avg trade (net) |",
         "|---|---|---|---|---|---|---|---|"]
    for k, v in r["results"].items():
        n = names[k]
        L += [row(f"{n}: train (in-sample)", v["train"]),
              row(f"**{n}: test (out of sample)**", v["test"]),
              row(f"{n}: test, before costs", v["test_before_costs"]),
              row(f"{n}: test, 2x costs", v["test_2x_costs"]),
              row(f"{n}: test, classic RSI(2)<10 untuned", v["test_fixed_classic_rsi2"]),
              row(f"{n}: yearly walk-forward 2015-24", v["walk_forward_2015_24"])]
    for k, v in r["results"].items():
        s = v["split"]
        L += ["", f"## {names[k]}", "",
              f"{v['universe_symbols']} stocks were ever in the universe. Train {s['train']}, test {s['test']}. "
              f"Chosen params: `{s['chosen_params']}` (train Sharpe {s['train_sharpe']}).", "",
              "Top 5 on train: " + "; ".join(f"`{p}` {sc}" for p, sc in s["top5_train"]), "",
              "Test pass criteria: " + ", ".join(f"{c} {'pass' if ok else 'FAIL'}"
                                                 for c, ok in v["test_criteria"].items())]
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    main()
