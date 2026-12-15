"""Candidate 3 (benchmark): hold an index ETF while its close is above an N-day SMA, else cash.

Signal uses closes up to and including day t; the backtester fills at t+1's open.
An optional ``band`` adds hysteresis (enter above SMA*(1+band), exit below SMA*(1-band))
to cut whipsaw trades.
"""

from __future__ import annotations

import pandas as pd


def targets(close: pd.DataFrame, symbol: str, sma: int = 200, band: float = 0.0,
            cash_symbol: str | None = None) -> pd.DataFrame:
    px = close[symbol]
    ma = px.rolling(sma, min_periods=sma).mean()
    upper, lower = ma * (1 + band), ma * (1 - band)
    state, out = 0.0, []
    for p, u, lo in zip(px, upper, lower):
        if pd.isna(u) or pd.isna(p):
            out.append(state)
            continue
        if state == 0.0 and p > u:
            state = 1.0
        elif state == 1.0 and p < lo:
            state = 0.0
        out.append(state)
    w = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    w[symbol] = out
    if cash_symbol is not None:
        w[cash_symbol] = 1.0 - w[symbol]
    return w


def buy_and_hold(close: pd.DataFrame, symbol: str) -> pd.DataFrame:
    w = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    w[symbol] = 1.0
    return w
