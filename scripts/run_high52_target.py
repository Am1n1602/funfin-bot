"""aman's 52-week-high rule (16 Dec 2026): buy a stock when it makes a new 52-week high, sell when
it is up 5% or after 21 trading days, whichever comes first.

Run as given, on the point-in-time Nifty 500 proxy with the 80/20 split (train 2013-01-01 to
2022-08-03, test 2022-08-04 to 2024-12-31), plus 2025-26 shown separately.

How the rules are made concrete (event simulation, not the weights backtester, because the +5%
exit is a resting sell order that fills inside the day):

* Signal: today's close is above the highest close of the previous 252 sessions, the stock is in
  the universe and priced at most ₹8,000. Buy at the next session's VWAP (+0.1% slippage).
* If more stocks signal than there are free slots, take the strongest 6-month return first.
* After the buy, a GTT/limit sell sits at entry * 1.05. From the next session on, if the day's
  high reaches it, it fills at the target (or at the open, if the stock gaps above it).
* Otherwise the stock is sold at the VWAP of the 21st session after the buy (-0.1% slippage).
* No stop loss (the rule has none). 5 slots of equal size from the current equity, cash only.
* Every fill pays Zerodha delivery charges (STT 0.1% each side, stamp, DP ₹15.34 per sell, ...).
* Idle cash earns nothing (``--cash-rate`` to change).

    python scripts/run_high52_target.py                       # aman's rule, 5 slots
    python scripts/run_high52_target.py --target 0.05 --days 21 --slots 5
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_momentum_n500 as r  # noqa: E402
from funfin.costs import EQUITY_DELIVERY  # noqa: E402
from funfin.metrics import check, monthly_returns, summarize  # noqa: E402
from funfin.strategies import momentum as mo  # noqa: E402

OUT = r.ROOT / "reports" / "nifty500"
SLIP = 0.001


def simulate(f, uni, start, end, target=0.05, days=21, slots=5, capital=50_000.0, stop=0.0, sl=0.0, target_first=False,
             cash_rate=0.0, costs=EQUITY_DELIVERY, slip=SLIP, regime=None):
    c = f["close"]
    dates = c.index
    px, hi, lo, op, vw = (f[k].to_numpy() for k in ("close", "high", "low", "open", "vwap"))
    prior_hi = c.shift(1).rolling(252, min_periods=252).max().to_numpy()
    mom = (c / c.shift(126) - 1).to_numpy()
    ok = (uni & (c <= r.MAX_ENTRY_PRICE)).to_numpy() & (px > prior_hi)
    i0, i1 = dates.searchsorted(start), dates.searchsorted(end, side="right")
    cash, daily = capital, (1 + cash_rate) ** (1 / 252) - 1
    pos = {}  # j -> dict(qty, entry, entry_cost, entry_i, last_px)
    trades, eq = [], []
    pending = []  # columns to buy at today's VWAP (signalled yesterday)
    for i in range(i0, i1):
        cash *= 1 + daily
        # buys from yesterday's signals
        if pending:
            equity = cash + sum(p["qty"] * p["last_px"] for p in pos.values())
            for j in pending:
                if len(pos) >= slots or j in pos:
                    continue
                v = vw[i, j]
                if np.isnan(v):
                    continue
                buy_px = v * (1 + slip)
                qty = int(min(equity / slots, cash) // buy_px)
                while qty > 0 and qty * buy_px + costs.charges("buy", qty * buy_px) > cash:
                    qty -= 1
                if qty <= 0:
                    continue
                ch = costs.charges("buy", qty * buy_px)
                cash -= qty * buy_px + ch
                pos[j] = dict(qty=qty, entry=buy_px, entry_cost=ch, entry_i=i, last_px=buy_px)
            pending = []
        # exits: target fill intraday (not on the buy day), else time stop at VWAP
        for j in list(pos):
            p = pos[j]
            held = i - p["entry_i"]
            if held == 0:
                continue
            tgt = p["entry"] * (1 + target)
            sell_px, why = None, None
            sl_px = p["entry"] * (1 - sl)
            hit_t = not np.isnan(hi[i, j]) and hi[i, j] >= tgt
            if sl and not np.isnan(lo[i, j]) and lo[i, j] <= sl_px and not (target_first and hit_t):
                # resting stop-loss (SL-M) order: fills at the stop, or at the open on a gap down.
                # If the same day also touched the target we can't know which came first, so we
                # assume the stop (conservative).
                o = op[i, j]
                fill = min(sl_px, o) if not np.isnan(o) else sl_px
                sell_px, why = fill * (1 - slip), "stop"
            elif not np.isnan(hi[i, j]) and hi[i, j] >= tgt:
                o = op[i, j]
                # gap above the target: fill at the open, unless the open is a bad print
                # (ADANIENT's 2015 demerger day opened at the old price)
                gap_ok = not np.isnan(o) and o <= tgt * 1.2
                sell_px, why = (max(tgt, o) if gap_ok else tgt), "target"
            elif stop and not np.isnan(px[i - 1, j]) and px[i - 1, j] < p["entry"] * (1 - stop) \
                    and not np.isnan(vw[i, j]):  # yesterday closed below the stop: sell today
                sell_px, why = vw[i, j] * (1 - slip), "stop"
            elif held >= days and not np.isnan(vw[i, j]):
                sell_px, why = vw[i, j] * (1 - slip), "time"
            elif held >= days + 5:  # no print for a week past the time stop: write off at -25%
                sell_px, why = p["last_px"] * 0.75, "stale"
            if sell_px is None:
                continue
            ch = costs.charges("sell", p["qty"] * sell_px)
            cash += p["qty"] * sell_px - ch
            trades.append({"symbol": c.columns[j], "entry_date": dates[p["entry_i"]], "exit_date": dates[i],
                           "entry_price": p["entry"], "exit_price": sell_px, "qty": p["qty"], "exit": why,
                           "bars_held": held, "costs": p["entry_cost"] + ch,
                           "pnl": (sell_px - p["entry"]) * p["qty"] - p["entry_cost"] - ch})
            del pos[j]
        # mark to close
        for j, p in pos.items():
            if not np.isnan(px[i, j]):
                p["last_px"] = px[i, j]
        eq.append(cash + sum(p["qty"] * p["last_px"] for p in pos.values()))
        # today's signals, best 6-month return first
        if len(pos) < slots and (regime is None or regime[i]):
            cand = [j for j in np.flatnonzero(ok[i]) if j not in pos]
            cand.sort(key=lambda j: -(mom[i, j] if not np.isnan(mom[i, j]) else -9))
            pending = cand[: slots - len(pos)]
    equity = pd.Series(eq, index=dates[i0:i1])
    tr = pd.DataFrame(trades)
    if len(tr):
        tr["ret"] = tr["pnl"] / (tr["entry_price"] * tr["qty"])
    return equity, tr


def describe(equity, tr):
    s = summarize(equity, tr if len(tr) else None)
    if len(tr):
        s["share_hit_target"] = float((tr["exit"] == "target").mean())
        s["avg_days_to_target"] = float(tr.loc[tr["exit"] == "target", "bars_held"].mean())
        s["share_stopped"] = float((tr["exit"] == "stop").mean())
        s["avg_stop_ret"] = float(tr.loc[tr["exit"] == "stop", "ret"].mean()) if (tr["exit"] == "stop").any() else 0.0
        s["avg_time_exit_ret"] = float(tr.loc[tr["exit"] == "time", "ret"].mean())
        s["worst_trade"] = float(tr["ret"].min())
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=float, default=0.05)
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--slots", type=int, default=5)
    ap.add_argument("--sl", type=float, default=0.0,
                    help="intraday stop-loss order at entry*(1-sl), e.g. 0.03 (aman, 18 Dec 2026)")
    ap.add_argument("--target-first", action="store_true",
                    help="optimistic bound: when a day touches both stop and target, assume the target")
    ap.add_argument("--stop", type=float, default=0.0, help="not in aman's rule; for sensitivity only")
    ap.add_argument("--cash-rate", type=float, default=0.0)
    ap.add_argument("--regime", action="store_true", help="only buy when Nifty 500 > its 200-day SMA")
    ap.add_argument("--tag", default="high52_target")
    a = ap.parse_args()

    px = r.load(r.DATA_END)
    f = r.build_frames(px)
    c = f["close"]
    uni = mo.nifty500_universe(c, f["turnover"])
    cols = uni.any()
    cols = cols[cols].index
    f = {k: v[cols] for k, v in f.items()}
    uni = uni[cols]
    n5 = r.index_series(r.NIFTY500_NAMES, f["close"].index)
    reg = mo.market_ok(n5, f["close"].index) if a.regime else None
    split = r.split_date(f["close"].index[f["close"].index <= "2024-12-31"])
    windows = {"train": (r.EVAL_START, split - pd.Timedelta(days=1)),
               "test": (split, pd.Timestamp("2024-12-31")),
               "2025_26": (pd.Timestamp("2025-01-01"), f["close"].index[-1])}
    kw = dict(target=a.target, days=a.days, slots=a.slots, stop=a.stop, sl=a.sl, target_first=a.target_first, cash_rate=a.cash_rate, regime=reg)
    out = {"rules": vars(a)}
    for name, (s, e) in windows.items():
        eqty, tr = simulate(f, uni, s, e, **kw)
        out[name] = describe(eqty, tr)
        out[name]["criteria"] = check(out[name])
        ix = n5[(n5.index >= s) & (n5.index <= e)].dropna()
        out[name + "_nifty500_bh"] = summarize(ix / ix.iloc[0] * 50_000)
        tr.to_csv(OUT / f"{a.tag}_{name}_trades.csv", index=False)
        monthly_returns(eqty).to_csv(OUT / f"{a.tag}_{name}_monthly.csv", header=["ret"])
        # stress: double costs and slippage
        eq2, tr2 = simulate(f, uni, s, e, costs=EQUITY_DELIVERY.scaled(2), slip=SLIP * 2, **kw)
        out[name + "_2x_costs"] = summarize(eq2, tr2 if len(tr2) else None)
    (OUT / f"{a.tag}.json").write_text(json.dumps(out, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    for name in windows:
        s, b, d = out[name], out[name + "_nifty500_bh"], out[name + "_2x_costs"]
        print(f"{name:8s} CAGR {s['cagr']:.1%} Sharpe {s['sharpe']:.2f} DD {s['max_drawdown']:.1%} "
              f"+m {s['pct_positive_months']:.0%} trades {s['trades']} win {s['win_rate']:.0%} "
              f"hit5% {s.get('share_hit_target', 0):.0%} stop {s.get('share_stopped', 0):.0%} avgStop {s.get('avg_stop_ret', 0):.1%} avgTimeExit {s.get('avg_time_exit_ret', 0):.1%} "
              f"worst {s.get('worst_trade', 0):.1%} | 2x costs CAGR {d['cagr']:.1%} S {d['sharpe']:.2f} | "
              f"N500 {b['cagr']:.1%} S {b['sharpe']:.2f} DD {b['max_drawdown']:.1%} +m {b['pct_positive_months']:.0%}")


if __name__ == "__main__":
    main()
