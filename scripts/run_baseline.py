"""Milestone 1: sync NSE data and backtest the Nifty-ETF trend-filter baseline.

Usage:
    python scripts/run_baseline.py sync --start 2012-01-01          # download bhavcopy + index closes
    python scripts/run_baseline.py run                              # walk-forward report (holdout locked)
    python scripts/run_baseline.py run --prices my_prices.csv       # use a long CSV instead of the cache
    python scripts/run_baseline.py run --holdout                    # also report 2025-26 (do this once)

``--prices`` CSV columns: date,symbol,open,high,low,close,prev_close[,volume].
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from funfin.backtest import run_backtest, wide  # noqa: E402
from funfin.costs import EQUITY_ETF_DELIVERY  # noqa: E402
from funfin.data.adjust import adjust_symbol  # noqa: E402
from funfin.data.bhavcopy import BhavcopyStore  # noqa: E402
from funfin.data.indices import IndexStore  # noqa: E402
from funfin.metrics import check, summarize  # noqa: E402
from funfin.strategies import trend_filter  # noqa: E402
from funfin.walkforward import walk_forward  # noqa: E402

DATA = ROOT / "data"
REPORTS = ROOT / "reports"
ETF = "NIFTYBEES"
SYMBOLS = ["NIFTYBEES", "JUNIORBEES", "LIQUIDBEES"]
HOLDOUT_START = pd.Timestamp("2025-01-01")
GRID = {"sma": [50, 100, 150, 200, 250], "band": [0.0, 0.01, 0.02]}
CAPITAL = 50_000.0
SLIPPAGE = 0.0005  # 0.05% per side; NIFTYBEES spreads are usually a paisa or two


def cmd_sync(a):
    start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    print(f"bhavcopy {start}..{end}")
    n = BhavcopyStore(DATA / "bhavcopy").sync(start, end)
    print(f"  {n} trading days cached")
    print("index closes")
    m = IndexStore(DATA / "indices").sync(start, end)
    print(f"  {m} days cached")


def load_prices(a) -> pd.DataFrame:
    if a.prices:
        raw = pd.read_csv(a.prices, parse_dates=["date"])
    else:
        raw = BhavcopyStore(DATA / "bhavcopy").load(
            dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end), SYMBOLS)
    if raw.empty:
        sys.exit("no price data: run `sync` first or pass --prices")
    parts, actions = [], {}
    for sym, g in raw.groupby("symbol"):
        adj = adjust_symbol(g)
        acts = adj.attrs.pop("actions")  # drop before concat: pandas compares attrs and chokes on frames
        parts.append(adj)
        if len(acts):
            actions[sym] = acts.assign(date=lambda d: d["date"].dt.date.astype(str)).to_dict("records")
    return pd.concat(parts), actions


def fill_prices(prices: pd.DataFrame, how: str) -> pd.DataFrame:
    """Execution price for next-day fills.

    NSE bhavcopy ``open`` for ETFs is the first print, which for NIFTYBEES in 2020-22
    is often 10-20% away from the rest of the day (thin pre-open auction). A bot can't
    count on those prints either way, so the default fills at the day's VWAP
    (turnover / volume), which a staggered or limit-order execution can realistically
    get. ``open`` keeps the raw first print for comparison.
    """
    if how == "open":
        return wide(prices, "open")
    p = prices.assign(vwap=prices["turnover"] / prices["volume"])
    ok = p["vwap"].between(p["low"], p["high"])
    p["vwap"] = p["vwap"].where(ok, p["close"])
    return wide(p, "vwap")


def cmd_run(a):
    prices, actions = load_prices(a)
    open_, close = fill_prices(prices, a.fill), wide(prices, "close")
    if ETF not in close:
        sys.exit(f"{ETF} missing from data")
    open_, close = open_[[ETF]], close[[ETF]]
    bt = dict(capital=CAPITAL, costs=EQUITY_ETF_DELIVERY, slippage=SLIPPAGE, cash_rate=a.cash_rate)
    first_year = close.index[0]

    res, folds = walk_forward(open_, close, lambda c, **p: trend_filter.targets(c, ETF, **p),
                              GRID, HOLDOUT_START, data_start=first_year, **bt)
    oos_start, oos_end = res.equity.index[0], res.equity.index[-1]
    in_s = close.index < HOLDOUT_START
    bh = run_backtest(open_[in_s], close[in_s], trend_filter.buy_and_hold(close[in_s], ETF),
                      start=oos_start, **bt)
    oos = summarize(res.equity, res.trades_frame(), rf=a.rf)
    bh_s = summarize(bh.equity, bh.trades_frame(), rf=a.rf)

    # stress: doubled costs and one-day-late entries, same fold params
    spliced = _spliced_targets(close[in_s], folds)
    bt2 = {**bt, "costs": EQUITY_ETF_DELIVERY.scaled(2), "slippage": SLIPPAGE * 2}
    dbl = run_backtest(open_[in_s], close[in_s], spliced, start=oos_start, **bt2)
    late = run_backtest(open_[in_s], close[in_s], spliced.shift(1).fillna(0.0), start=oos_start, **bt)

    report = {
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "data": {"first": str(close.index[0].date()), "last": str(close.index[-1].date()),
                 "days": int(len(close)), "corporate_actions": actions},
        "assumptions": {"capital": CAPITAL, "slippage_per_side": SLIPPAGE, "fill": a.fill,
                        "costs": "Zerodha equity-ETF delivery (Dec 2026)",
                        "cash_rate": a.cash_rate, "rf_for_sharpe": a.rf, "grid": GRID},
        "folds": [{"train": f"{f.train_start.date()}..{f.train_end.date()}",
                   "test": f"{f.test_start.date()}..{f.test_end.date()}",
                   "params": f.params, "train_sharpe": round(f.train_score, 3)} for f in folds],
        "oos_trend_filter": oos,
        "oos_buy_and_hold": bh_s,
        "oos_trend_filter_2x_costs": summarize(dbl.equity, dbl.trades_frame(), rf=a.rf),
        "oos_trend_filter_1d_late": summarize(late.equity, late.trades_frame(), rf=a.rf),
        "criteria": check(oos, benchmark_cagr=bh_s["cagr"]),
    }
    if a.holdout:
        report["holdout"] = _holdout(open_, close, folds, bt, a.rf)

    REPORTS.mkdir(exist_ok=True)
    tag = a.tag or "baseline"
    (REPORTS / f"{tag}.json").write_text(json.dumps(report, indent=2, default=_jsonable))
    pd.DataFrame({"trend_filter": res.equity, "buy_and_hold": bh.equity}).to_csv(REPORTS / f"{tag}_equity.csv")
    res.trades_frame().to_csv(REPORTS / f"{tag}_trades.csv", index=False)
    (REPORTS / f"{tag}.md").write_text(render_md(report, oos_start, oos_end))
    print((REPORTS / f"{tag}.md").read_text())


def _spliced_targets(close, folds):
    s = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    for f in folds:
        m = (s.index >= f.test_start) & (s.index <= f.test_end)
        s.loc[m] = trend_filter.targets(close, ETF, **f.params).loc[m]
    return s


def _holdout(open_, close, folds, bt, rf):
    params = folds[-1].params  # last chosen params, frozen
    t = trend_filter.targets(close, ETF, **params)
    tf = run_backtest(open_, close, t, start=HOLDOUT_START, **bt)
    bh = run_backtest(open_, close, trend_filter.buy_and_hold(close, ETF), start=HOLDOUT_START, **bt)
    return {"params": params, "trend_filter": summarize(tf.equity, tf.trades_frame(), rf=rf),
            "buy_and_hold": summarize(bh.equity, bh.trades_frame(), rf=rf)}


def _jsonable(o):
    if hasattr(o, "item"):
        return o.item()
    return str(o)


def render_md(r, oos_start, oos_end) -> str:
    def row(name, s):
        return (f"| {name} | {s['cagr']:.1%} | {s['sharpe']:.2f} | {s['max_drawdown']:.1%} | "
                f"{s['pct_positive_months']:.0%} | {s['longest_losing_streak_m']} | {s['trades']} | "
                f"₹{s['final_equity']:,.0f} |")

    lines = [
        "# Baseline: NIFTYBEES trend filter (milestone 1)",
        "",
        f"Out-of-sample {oos_start.date()} to {oos_end.date()}, walk-forward (3-year train, 1-year test), "
        f"₹{r['assumptions']['capital']:,.0f} start, Zerodha ETF delivery costs, "
        f"{r['assumptions']['slippage_per_side']:.2%} slippage per side, fills at next day's "
        f"{'VWAP' if r['assumptions']['fill'] == 'vwap' else 'open'}. "
        "2025 onward is locked as holdout.",
        "",
        "| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |",
        "|---|---|---|---|---|---|---|---|",
        row("Trend filter (OOS)", r["oos_trend_filter"]),
        row("Buy and hold NIFTYBEES", r["oos_buy_and_hold"]),
        row("Trend filter, 2x costs", r["oos_trend_filter_2x_costs"]),
        row("Trend filter, entries 1 day late", r["oos_trend_filter_1d_late"]),
    ]
    if "holdout" in r:
        h = r["holdout"]
        lines += [row(f"Holdout trend filter {h['params']}", h["trend_filter"]),
                  row("Holdout buy and hold", h["buy_and_hold"])]
    lines += ["", "## Pass criteria (trend filter, out of sample)", ""]
    lines += [f"- {k}: {'pass' if v else 'FAIL'}" for k, v in r["criteria"].items()]
    lines += ["", "## Chosen parameters per test year", "", "| Train | Test | Params | Train Sharpe |",
              "|---|---|---|---|"]
    lines += [f"| {f['train']} | {f['test']} | {f['params']} | {f['train_sharpe']} |" for f in r["folds"]]
    ca = r["data"]["corporate_actions"]
    lines += ["", f"Data: {r['data']['first']} to {r['data']['last']} ({r['data']['days']} days). "
              f"Corporate actions applied: {ca if ca else 'none detected'}.", ""]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync")
    s.add_argument("--start", default="2012-01-01")
    s.add_argument("--end", default=dt.date.today().isoformat())
    r = sub.add_parser("run")
    r.add_argument("--prices")
    r.add_argument("--start", default="2012-01-01")
    r.add_argument("--end", default=dt.date.today().isoformat())
    r.add_argument("--cash-rate", type=float, default=0.0)
    r.add_argument("--rf", type=float, default=0.0)
    r.add_argument("--holdout", action="store_true")
    r.add_argument("--tag")
    r.add_argument("--fill", choices=["vwap", "open"], default="vwap",
                   help="next-day execution price (default vwap; open = raw first print)")
    a = p.parse_args()
    {"sync": cmd_sync, "run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
