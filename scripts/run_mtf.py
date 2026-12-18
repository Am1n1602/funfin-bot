"""Milestone 4: strategies that use Zerodha's Margin Trading Facility (MTF), Nifty 500, 80/20 split.

aman's ask (18 Dec 2026): use MTF, pick the holding period that keeps the interest paid to the
broker low and the ratio of returns to interest high.

Usage:
    python scripts/run_baseline.py sync --start 2012-01-01 --end 2026-12-17   # data first
    python scripts/run_mtf.py holding     # step 1: holding-period study (train window only)
    python scripts/run_mtf.py grid        # step 2: portfolio grid on train, pick, test once
    python scripts/run_mtf.py report      # re-render reports/mtf/summary.md

MTF economics that drive everything (funfin.costs.MTFTerms):
* interest 0.04% per calendar day on the borrowed amount (14.6%/yr), so a borrowed rupee only
  pays if the trade earns more than 0.04% per calendar day after costs;
* fixed fees per borrowed leg: ₹20 brokerage + ₹15 pledge on the buy, ₹20 + ₹15 unpledge on
  the sell, all + GST = ~₹83 a round trip. On a ₹10,000 borrowed leg that is 0.83%, the same as
  21 days of interest. Short holds are therefore fee-bound, long holds interest-bound, and the
  best holding period sits where the strategy's edge per day clears both.

Step 1 (``holding``) measures that directly on the train window: for each signal's daily top
picks it computes the forward return for holds of 1-20 sessions at next-day VWAP fills, net of
delivery costs, and compares it to the MTF cost of borrowing for that hold. Step 2 (``grid``)
backtests whole portfolios (holding period x leverage x slot count) with the real MTF cash
model, picks on train only, then runs the pick once on the 20% test window.

Same protocol as milestone 3: evaluation 2013-01-01 to 2024-12-31, train = first 80% of
sessions, test = last 20%. 2025-26 is reported for reference only: milestone 3's round 4 has
already looked at it, so it is no longer an untouched holdout.
"""

from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import run_momentum_n500 as r  # noqa: E402
from funfin.backtest import run_backtest, wide  # noqa: E402
from funfin.costs import EQUITY_DELIVERY, EQUITY_ETF_DELIVERY, ZERODHA_MTF  # noqa: E402
from funfin.data.adjust import adjust_symbol  # noqa: E402
from funfin.data.bhavcopy import BhavcopyStore  # noqa: E402
from funfin.metrics import check, monthly_returns, summarize  # noqa: E402
from funfin.strategies import momentum as mo  # noqa: E402

OUT = ROOT / "reports" / "mtf"
DATA_END = "2026-12-17"
TEST_END = pd.Timestamp("2024-12-31")
CAPITAL = 50_000.0
SLIPPAGE = r.SLIPPAGE
HOLDS = [1, 2, 3, 4, 5, 7, 10, 15, 20]
BREADTH = 0.6  # milestone-3 round-4 crash guard: >=60% of the universe above its 200-day SMA

# stock signals: milestone-3 train picks, unchanged (no re-tuning of the signal itself)
SIGNALS = {
    "lowvol_momentum": ("lowvol_momentum", {"lookback": 252, "vol_pct": 0.5}),
    "lowvol_high52": ("lowvol_high52", {"vol_pct": 0.5}),
    "residual_momentum": ("residual_momentum", {"lookback": 252}),
    "momentum_riskadj": ("momentum", {"lookback": 252, "risk_adj": True}),
}
STOCK_GRID = {"hold": [5, 10, 15, 20], "leverage": [1.0, 1.5, 2.0], "slots": [3, 5]}
# round 2 (added after seeing round 1; counted as new trials): borrow only in a strong market,
# i.e. breadth >= 70% and the Nifty 500 above its 50-day average on the entry day; otherwise
# the new position is bought with cash only. Holds limited to the two that cleared MTF costs.
COND_GRID = {"hold": [15, 20], "leverage": [1.5, 2.0], "slots": [3, 5]}
STRONG_BREADTH = 0.7
IDLE_CASH_RATE = 0.055  # idle cash parked in a liquid ETF, as in milestone 3 round 4
ETFS = ["NIFTYBEES", "JUNIORBEES"]
TOM_GRID = {"etf": ETFS, "pre": [1, 3, 5], "post": [1, 3, 5], "leverage": [1.0, 1.5, 2.0]}


# --------------------------------------------------------------------------- data
_F: dict = {}


def stock_setup() -> dict:
    if _F:
        return _F
    px = r.load(DATA_END)
    f = r.build_frames(px)
    c = f["close"]
    uni = mo.nifty500_universe(c, f["turnover"])
    cols = uni.any()
    cols = cols[cols].index
    f = {k: v[cols] for k, v in f.items()}
    uni = uni[cols]
    n5 = r.index_series(r.NIFTY500_NAMES, f["close"].index)
    f["index"] = n5
    reg = mo.market_ok(n5, f["close"].index) & mo.breadth_ok(f["close"], uni, BREADTH)
    _F.update(f=f, uni=uni, n5=n5, reg=reg, windows=windows(f["close"].index))
    return _F


def windows(dates: pd.DatetimeIndex) -> dict:
    split = r.split_date(dates[dates <= TEST_END])
    return {"train": (r.EVAL_START, split - pd.Timedelta(days=1)),
            "test": (split, TEST_END),
            "2025_26_reference": (pd.Timestamp("2025-01-01"), dates[-1])}


_E: dict = {}


def etf_frames() -> dict:
    if _E:
        return _E
    raw = BhavcopyStore(r.DATA / "bhavcopy").load(dt.date(2012, 1, 1), dt.date.fromisoformat(DATA_END),
                                                  ETFS)
    parts = []
    for _, g in raw.groupby("symbol"):
        a = adjust_symbol(g)
        a.attrs.pop("actions", None)
        parts.append(a)
    p = pd.concat(parts)
    p = p.assign(vwap=p["turnover"] / p["volume"])
    p["vwap"] = p["vwap"].where(p["vwap"].between(p["low"], p["high"]), p["close"])
    close = wide(p, "close")
    _E.update(close=close, vwap=wide(p, "vwap").reindex_like(close))
    return _E


# --------------------------------------------------------------------------- step 1
def mtf_leg_fee_frac(borrowed: float) -> float:
    """MTF fixed fees for one round trip as a fraction of the borrowed leg."""
    return (ZERODHA_MTF.order_fee(borrowed, "buy") + ZERODHA_MTF.order_fee(borrowed, "sell")) / borrowed


def cnc_round_trip(ticket: float) -> float:
    return (EQUITY_DELIVERY.charges("buy", ticket) + EQUITY_DELIVERY.charges("sell", ticket)) / ticket \
        + 2 * SLIPPAGE


def cmd_holding(a):
    S = stock_setup()
    f, uni, reg = S["f"], S["uni"], S["reg"]
    c, vw = f["close"], f["vwap"].to_numpy()
    dates = c.index
    tr0, tr1 = S["windows"]["train"]
    cost = cnc_round_trip(10_000)
    rows = []
    for name, (kind, p) in SIGNALS.items():
        sc = r.make_score(kind, f, uni, **p).to_numpy()
        fwd = {h: [] for h in HOLDS}
        cal = {h: [] for h in HOLDS}
        wd = {h: [] for h in HOLDS}
        for t in np.flatnonzero((dates >= tr0) & (dates <= tr1) & reg):
            if t + 1 + max(HOLDS) >= len(dates):
                break
            row = sc[t]
            ok = np.flatnonzero(~np.isnan(row))
            if not len(ok):
                continue
            top = ok[np.argsort(-row[ok])][:5]
            e = vw[t + 1, top]
            for h in HOLDS:
                x = vw[t + 1 + h, top] / e - 1
                x = x[np.isfinite(x)]
                if not len(x):
                    continue
                fwd[h].append(float(x.mean()))
                cal[h].append((dates[t + 1 + h] - dates[t + 1]).days)
                wd[h].append(dates[t + 1].dayofweek)
        for h in HOLDS:
            g = np.array(fwd[h]) - cost            # net return per ₹ invested, CNC costs paid
            d = np.array(cal[h], dtype=float)
            interest = ZERODHA_MTF.daily_rate * d  # per ₹ borrowed
            for borrowed in (10_000, 25_000):
                fee = mtf_leg_fee_frac(borrowed)
                m = interest + fee
                rows.append({
                    "signal": name, "hold_sessions": h, "borrowed_leg": borrowed,
                    "entries": len(g), "avg_calendar_days": d.mean(),
                    "gross_ret": float(np.mean(fwd[h])), "net_ret_cnc": float(g.mean()),
                    "interest_per_borrowed": float(interest.mean()), "mtf_fees_per_borrowed": fee,
                    "mtf_cost_per_borrowed": float(m.mean()),
                    "return_to_interest": float(g.mean() / interest.mean()),
                    "return_to_mtf_cost": float(g.mean() / m.mean()),
                    "mtf_gain_per_borrowed": float((g - m).mean()),
                    "mtf_gain_per_day_bp": float((g - m).mean() / d.mean() * 1e4),
                    "hit_rate_vs_mtf_cost": float((g > m).mean()),
                    "fri_entry_gain_bp_per_day": _wd_gain(g, m, d, np.array(wd[h]), 4),
                    "mon_entry_gain_bp_per_day": _wd_gain(g, m, d, np.array(wd[h]), 0),
                })
        print(f"{name}: done", flush=True)
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "holding_period_train.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(df[df.borrowed_leg == 10_000][["signal", "hold_sessions", "avg_calendar_days", "net_ret_cnc",
                                              "mtf_cost_per_borrowed", "return_to_interest",
                                              "return_to_mtf_cost", "mtf_gain_per_day_bp"]].round(4))


def _wd_gain(g, m, d, wd, day) -> float:
    k = wd == day
    return float(((g - m)[k]).mean() / d[k].mean() * 1e4) if k.any() else float("nan")


# --------------------------------------------------------------------------- step 2
BT = dict(capital=CAPITAL, costs=EQUITY_DELIVERY, slippage=SLIPPAGE, stale_exit_days=5,
          cash_rate=IDLE_CASH_RATE)


def stock_targets(name: str, hold: int, slots: int, leverage: float, cond: bool = False) -> pd.DataFrame:
    S = stock_setup()
    kind, p = SIGNALS[name]
    c = S["f"]["close"]
    sc = r.make_score(kind, S["f"], S["uni"], **p)
    if not cond:
        tg = mo.slot_targets(c, sc, slots=slots, max_hold=hold, cooldown=hold, regime=S["reg"])
        return tg * leverage
    n5 = S["n5"]
    strong = mo.breadth_ok(c, S["uni"], STRONG_BREADTH) & (n5 > n5.rolling(50).mean()).to_numpy()
    size = np.where(strong, leverage, 1.0)
    return mo.slot_targets(c, sc, slots=slots, max_hold=hold, cooldown=hold, regime=S["reg"], size=size)


def tom_targets(close: pd.DataFrame, etf: str, pre: int, post: int, leverage: float) -> pd.DataFrame:
    """Turn of the month: hold ``etf`` over the last ``pre`` sessions of a month and the first
    ``post`` sessions of the next. Weight is set on the signal day before (fills next VWAP)."""
    d = close.index
    m = d.to_period("M")
    pos_in_month = pd.Series(range(len(d)), index=d).groupby(m).cumcount().to_numpy()
    size = pd.Series(1, index=d).groupby(m).transform("size").to_numpy()
    from_end = size - pos_in_month  # 1 = last session of the month
    hold = (from_end <= pre) | (pos_in_month < post)
    sig = np.roll(hold, -1)  # decide at today's close for tomorrow's session
    sig[-1] = hold[-1]
    tg = pd.DataFrame(0.0, index=d, columns=close.columns)
    tg[etf] = sig * leverage
    return tg


def _run(job):
    kind, name, p = job
    if kind == "stock":
        S = stock_setup()
        f, wins = S["f"], S["windows"]
        tg = stock_targets(name.removesuffix("_condlev"), p["hold"], p["slots"], p["leverage"],
                           cond=name.endswith("_condlev"))
        o, c, bt = f["vwap"], f["close"], BT
    else:
        E = etf_frames()
        c, o = E["close"], E["vwap"]
        wins = windows(c.index)
        tg = tom_targets(c, p["etf"], p["pre"], p["post"], p["leverage"])
        bt = {**BT, "costs": EQUITY_ETF_DELIVERY}
    lev = p["leverage"]
    out = {"strategy": name, "params": p}
    for w, (s, e) in wins.items():
        res = run_backtest(o, c, tg, start=s, end=e, mtf=ZERODHA_MTF if lev > 1 else None,
                           leverage=lev, **bt)
        sm = summarize(res.equity, res.trades_frame())
        profit = float(res.equity.iloc[-1] - CAPITAL)
        sm.update(interest=res.total_interest, mtf_fees=res.mtf_fees, costs=res.total_costs,
                  net_profit=profit,
                  return_to_interest=(profit / res.total_interest) if res.total_interest > 0 else None,
                  avg_borrowed=float(res.debt.mean()) if res.debt is not None else 0.0,
                  squareoffs=int((res.fills["side"] == "squareoff").sum()) if len(res.fills) else 0)
        out[w] = sm
        if w == "test":
            out["_test_equity"] = res.equity
    return out


def cmd_grid(a):
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = []
    names = a.only.split(",") if a.only else (list(SIGNALS) + ["tom_etf"]
                                              + [k + "_condlev" for k in SIGNALS])
    for name in names:
        grid = TOM_GRID if name == "tom_etf" else COND_GRID if name.endswith("_condlev") else STOCK_GRID
        for vals in itertools.product(*grid.values()):
            jobs.append(("etf" if name == "tom_etf" else "stock", name, dict(zip(grid, vals))))
    t0 = time.time()
    if any(j[0] == "stock" for j in jobs):
        stock_setup()  # build frames once before forking
    if any(j[0] == "etf" for j in jobs):
        etf_frames()
    with ProcessPoolExecutor(a.workers) as ex:
        results = []
        for res in ex.map(_run, jobs):
            results.append(res)
            tr, te = res["train"], res["test"]
            print(f"{res['strategy']} {res['params']}: train {tr['cagr']:.1%}/{tr['sharpe']:.2f}/"
                  f"{tr['max_drawdown']:.1%} int ₹{tr['interest']:.0f} | test {te['cagr']:.1%}/"
                  f"{te['sharpe']:.2f}/{te['max_drawdown']:.1%} int ₹{te['interest']:.0f} "
                  f"[{time.time() - t0:.0f}s]", flush=True)
    prev = json.loads((OUT / "grid.json").read_text()) if (OUT / "grid.json").exists() else []
    prev = [x for x in prev if x["strategy"] not in names]
    for res in results:
        res.pop("_test_equity")
        prev.append(res)
    (OUT / "grid.json").write_text(json.dumps(prev, indent=1, default=r._jsonable))
    render(prev)


def pick(runs: list[dict], base_runs: list[dict] | None = None) -> dict | None:
    """Train-only pick among leveraged runs: leverage must beat the same set-up without MTF on
    train CAGR, then the highest train net-profit / interest ratio wins (aman's objective),
    ties broken by train Sharpe."""
    base = {json.dumps({k: v for k, v in x["params"].items() if k != "leverage"}, sort_keys=True): x
            for x in (base_runs or runs) if x["params"]["leverage"] == 1.0}
    cands = []
    for x in runs:
        if x["params"]["leverage"] == 1.0:
            continue
        b = base[json.dumps({k: v for k, v in x["params"].items() if k != "leverage"}, sort_keys=True)]
        if x["train"]["cagr"] > b["train"]["cagr"] and x["train"]["return_to_interest"]:
            cands.append((x["train"]["return_to_interest"], x["train"]["sharpe"], x, b))
    if not cands:
        return None
    _, _, x, b = max(cands, key=lambda t: (round(t[0], 1), t[1]))
    return {"pick": x, "no_mtf_twin": b, "candidates": len(cands)}


def render(runs: list[dict]):
    by = {}
    for x in runs:
        by.setdefault(x["strategy"], []).append(x)
    hp = OUT / "holding_period_train.csv"
    lines = ["# Milestone 4: MTF (margin trading) strategies on Nifty 500, 80/20 split", ""]
    w = runs[0]
    lines += [
        "Bar on the test window: >=60% positive months, max drawdown under 15%, Sharpe above 1.",
        "MTF model: 0.04%/calendar day interest on the borrowed amount, ₹20 brokerage + ₹15 "
        "pledge/unpledge + GST on each borrowed leg, cash covers what it can (CNC leg) and only the "
        "shortfall is borrowed, square-off if exposure passes 3x equity. ₹50,000 start per window, "
        "next-day VWAP fills, 0.1% slippage per side.", "",
        "| Strategy | Trials | Pick (train only) | Train CAGR / Sharpe / DD | Test CAGR / Sharpe / DD / +months "
        "| Test interest ₹ | Test profit / interest | Same set-up without MTF (test) | 2025-26 ref | Passes bar |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    detail = []
    for name, rs in by.items():
        pk = pick(rs, by.get(name.removesuffix("_condlev")) if name.endswith("_condlev") else None)
        if pk is None:
            lines.append(f"| {name} | {len(rs)} | leverage never beat cash-only on train | - | - | - | - | - | - | no |")
            continue
        x, b = pk["pick"], pk["no_mtf_twin"]
        tr, te, ref = x["train"], x["test"], x["2025_26_reference"]
        c = check(te)
        ok = c["positive_months>=60%"] and c["max_dd<15%"] and c["sharpe>1"]
        rti = te["return_to_interest"]
        lines.append(
            f"| {name} | {len(rs)} | `{x['params']}` | {tr['cagr']:.1%} / {tr['sharpe']:.2f} / "
            f"{tr['max_drawdown']:.1%} | {te['cagr']:.1%} / {te['sharpe']:.2f} / {te['max_drawdown']:.1%} / "
            f"{te['pct_positive_months']:.0%} | {te['interest']:,.0f} | "
            f"{(f'{rti:.1f}x' if rti is not None else '-')} | "
            f"{b['test']['cagr']:.1%} / {b['test']['sharpe']:.2f} / {b['test']['max_drawdown']:.1%} | "
            f"{ref['cagr']:.1%} / {ref['sharpe']:.2f} / {ref['max_drawdown']:.1%} | {'yes' if ok else 'no'} |")
        detail.append((name, rs))
    lines += ["", f"Total trials: {len(runs)}.", ""]
    if hp.exists():
        h = pd.read_csv(hp)
        h = h[h.borrowed_leg == 10_000]
        lines += ["## Holding-period study (train window, top-5 picks a day, regime on)", "",
                  "Return = average forward return per ₹ invested after delivery costs. MTF cost = interest "
                  "for the calendar days held + fixed MTF fees, per ₹ borrowed on a ₹10,000 leg. "
                  "Return/interest > 1 means a borrowed rupee pays its interest; return/MTF cost > 1 "
                  "means it also pays the pledge fees and brokerage.", "",
                  "| Signal | Hold (sessions) | Calendar days | Net return | Interest | MTF cost | Return / interest "
                  "| Return / MTF cost | MTF gain bp/day |", "|---|---|---|---|---|---|---|---|---|"]
        for _, q in h.iterrows():
            lines.append(f"| {q.signal} | {q.hold_sessions} | {q.avg_calendar_days:.1f} | {q.net_ret_cnc:.2%} | "
                         f"{q.interest_per_borrowed:.2%} | {q.mtf_cost_per_borrowed:.2%} | {q.return_to_interest:.1f} | "
                         f"{q.return_to_mtf_cost:.2f} | {q.mtf_gain_per_day_bp:.1f} |")
        lines.append("")
    lines += ["## All trials (train | test)", ""]
    for name, rs in by.items():
        lines += [f"**{name}**", "", "| Params | Train CAGR | Train Sharpe | Train DD | Train interest ₹ "
                  "| Train profit/interest | Test CAGR | Test Sharpe | Test DD |", "|---|---|---|---|---|---|---|---|---|"]
        for x in rs:
            tr, te = x["train"], x["test"]
            rti = tr["return_to_interest"]
            lines.append(f"| `{x['params']}` | {tr['cagr']:.1%} | {tr['sharpe']:.2f} | {tr['max_drawdown']:.1%} | "
                         f"{tr['interest']:,.0f} | {(f'{rti:.1f}' if rti is not None else '-')} | "
                         f"{te['cagr']:.1%} | {te['sharpe']:.2f} | {te['max_drawdown']:.1%} |")
        lines.append("")
    (OUT / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines[:20]))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("holding")
    g = sub.add_parser("grid")
    g.add_argument("--only")
    g.add_argument("--workers", type=int, default=4)
    sub.add_parser("report")
    a = p.parse_args()
    if a.cmd == "report":
        render(json.loads((OUT / "grid.json").read_text()))
    else:
        {"holding": cmd_holding, "grid": cmd_grid}[a.cmd](a)


if __name__ == "__main__":
    main()
