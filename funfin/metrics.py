"""Performance metrics, with the plan's consistency-first pass criteria."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

TRADING_DAYS = 252


@dataclass
class Criteria:
    min_positive_months: float = 0.60
    max_losing_streak_months: int = 3
    max_drawdown: float = 0.15
    min_sharpe: float = 1.0
    max_bars_held: int = 20
    min_trades: int = 100


def monthly_returns(equity: pd.Series) -> pd.Series:
    m = equity.resample("ME").last()
    first = equity.iloc[0]
    return m.pct_change().fillna(m.iloc[0] / first - 1)


def max_drawdown(equity: pd.Series) -> float:
    peak = equity.cummax()
    return float((equity / peak - 1).min())


def longest_losing_streak(monthly: pd.Series) -> int:
    best = cur = 0
    for r in monthly:
        cur = cur + 1 if r < 0 else 0
        best = max(best, cur)
    return best


def summarize(equity: pd.Series, trades: pd.DataFrame | None = None, rf: float = 0.0) -> dict:
    rets = equity.pct_change().dropna()
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1 if years > 0 else float("nan")
    vol = rets.std() * np.sqrt(TRADING_DAYS)
    excess = rets - ((1 + rf) ** (1 / TRADING_DAYS) - 1)
    sharpe = excess.mean() / rets.std() * np.sqrt(TRADING_DAYS) if rets.std() > 0 else float("nan")
    mon = monthly_returns(equity)
    out = {
        "start": equity.index[0].date().isoformat(),
        "end": equity.index[-1].date().isoformat(),
        "final_equity": round(float(equity.iloc[-1]), 2),
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "max_drawdown": max_drawdown(equity),
        "months": len(mon),
        "pct_positive_months": float((mon > 0).mean()),
        "longest_losing_streak_m": longest_losing_streak(mon),
        "worst_month": float(mon.min()),
    }
    if trades is not None and len(trades):
        closed = trades.dropna(subset=["exit_date"])
        out.update({
            "trades": len(closed),
            "win_rate": float((closed["pnl"] > 0).mean()) if len(closed) else float("nan"),
            "avg_trade_ret": float(closed["ret"].mean()) if len(closed) else float("nan"),
            "max_bars_held": int(trades["bars_held"].max()),
            "total_trade_costs": float(trades["costs"].sum()),
        })
    else:
        out.update({"trades": 0, "win_rate": float("nan"), "avg_trade_ret": float("nan"),
                    "max_bars_held": 0, "total_trade_costs": 0.0})
    return out


def check(summary: dict, benchmark_cagr: float | None = None, c: Criteria = Criteria()) -> dict:
    """Pass/fail per criterion (holdout and doubled-cost checks are run separately)."""
    res = {
        "positive_months>=60%": summary["pct_positive_months"] >= c.min_positive_months,
        "losing_streak<=3m": summary["longest_losing_streak_m"] <= c.max_losing_streak_months,
        "max_dd<15%": summary["max_drawdown"] > -c.max_drawdown,
        "sharpe>1": summary["sharpe"] > c.min_sharpe,
        "hold<=20d": summary["max_bars_held"] <= c.max_bars_held,
        "trades>=100": summary["trades"] >= c.min_trades,
    }
    if benchmark_cagr is not None:
        res["cagr>benchmark"] = summary["cagr"] > benchmark_cagr
    return res


def fmt(summary: dict) -> str:
    pct = {"cagr", "vol", "max_drawdown", "pct_positive_months", "worst_month",
           "win_rate", "avg_trade_ret"}
    parts = []
    for k, v in summary.items():
        if k in pct and isinstance(v, float):
            parts.append(f"{k}={v:.2%}")
        elif isinstance(v, float):
            parts.append(f"{k}={v:.2f}")
        else:
            parts.append(f"{k}={v}")
    return ", ".join(parts)


__all__ = ["Criteria", "summarize", "check", "fmt", "monthly_returns", "max_drawdown", "asdict"]
