"""Round 4 crash guards for lowvol_high52, chosen on TRAIN data only.

Guards: market breadth (share of the universe above its 200-day SMA), a large-cap-only
universe (top 200 by traded value, a Nifty 200 proxy), volatility-targeted position sizes
(15% target on the Nifty 500's 20-day volatility), and a pause on new trades after the book's
own 8% drawdown. 24 combinations. `train` prints train metrics only; `final --pick ...` runs
the chosen combination once on test and on the untouched 2025-26 holdout.

    python scripts/crash_guard_round4.py train
    python scripts/crash_guard_round4.py final --pick breadth=0.5,top=200,vt=0.15,dd=0.08
"""
import itertools
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_momentum_n500 as r  # noqa: E402
from funfin.backtest import run_backtest  # noqa: E402
from funfin.costs import EQUITY_DELIVERY  # noqa: E402
from funfin.metrics import summarize  # noqa: E402
from funfin.strategies import momentum as mo  # noqa: E402

GRID = {"breadth": [0.0, 0.5, 0.6], "top": [500, 200], "vt": [0.0, 0.15], "dd": [0.0, 0.08]}
BT = dict(capital=50_000, costs=EQUITY_DELIVERY, slippage=0.001, stale_exit_days=5)
# idle cash parked in a liquid ETF (LIQUIDBEES-style), net of fees; the final run assumes it
CASH_RATE = 0.055
OUT = r.ROOT / "reports" / "nifty500"


def setup(end):
    px = r.load(r.DATA_END)
    px = px[px["date"] <= pd.Timestamp(end)]
    f = r.build_frames(px)
    c = f["close"]
    unis = {n: mo.nifty500_universe(c, f["turnover"], top_n=n) for n in (500, 200)}
    cols = unis[500].any()
    cols = cols[cols].index
    f = {k: v[cols] for k, v in f.items()}
    unis = {k: v[cols] for k, v in unis.items()}
    n5 = r.index_series(r.NIFTY500_NAMES, f["close"].index)
    return f, unis, n5


def targets(f, unis, n5, breadth, top, vt, dd):
    c = f["close"]
    uni = unis[top]
    score = r.make_score("lowvol_high52", f, uni, vol_pct=0.5)
    reg = mo.market_ok(n5, c.index)
    if breadth:
        reg = reg & mo.breadth_ok(c, unis[500], breadth)
    size = mo.vol_target_size(n5, c.index, vt) if vt else None
    return mo.slot_targets(c, score, slots=5, max_hold=20, cooldown=20, regime=reg,
                           size=size, dd_pause=dd)


def main():
    mode = sys.argv[1]
    if mode == "train":
        f, unis, n5 = setup("2024-12-31")
        split = r.split_date(f["close"].index)
        rows = []
        for vals in itertools.product(*GRID.values()):
            p = dict(zip(GRID, vals))
            tg = targets(f, unis, n5, **p)
            s = summarize(run_backtest(f["vwap"], f["close"], tg, start=r.EVAL_START,
                                       end=split - pd.Timedelta(days=1), **BT).equity)
            rows.append({**p, **{k: s[k] for k in ("cagr", "sharpe", "max_drawdown",
                                                   "pct_positive_months", "worst_month")}})
            print(rows[-1], flush=True)
        pd.DataFrame(rows).to_csv(OUT / "crash_guard_round4_train.csv", index=False)
    else:
        pick = dict(kv.split("=") for kv in sys.argv[3].split(","))
        pick = {"breadth": float(pick["breadth"]), "top": int(pick["top"]),
                "vt": float(pick["vt"]), "dd": float(pick["dd"])}
        f, unis, n5 = setup(r.DATA_END)
        split = r.split_date(f["close"][f["close"].index <= "2024-12-31"].index)
        tg = targets(f, unis, n5, **pick)
        out = {"pick": pick, "idle_cash_rate": CASH_RATE}
        for name, (s, e) in {"train": (r.EVAL_START, split - pd.Timedelta(days=1)),
                             "test": (split, pd.Timestamp("2024-12-31")),
                             "holdout_2025_26": (pd.Timestamp("2025-01-01"), f["close"].index[-1])}.items():
            res = run_backtest(f["vwap"], f["close"], tg, start=s, end=e, **BT, cash_rate=CASH_RATE)
            out[name] = summarize(res.equity, res.trades_frame())
            ix = n5[(n5.index >= s) & (n5.index <= e)].dropna()
            out[name + "_nifty500_bh"] = summarize(ix / ix.iloc[0] * 50_000)
            if name == "holdout_2025_26":
                res.trades_frame().to_csv(OUT / "crash_guard_holdout_trades.csv", index=False)
        (OUT / "crash_guard_final.json").write_text(json.dumps(out, indent=2, default=float))
        print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
