"""Candidate 1: short-term mean reversion on liquid NSE stocks (2-10 day holds).

Buy a liquid stock that is in a long-term uptrend after a sharp short-term dip,
sell when it bounces back above a short moving average or after a time stop.

Signal on day t uses closes up to and including t; the backtester fills at t+1.

* Universe (point in time, no survivorship bias): every month, the ``top_n`` EQ-series
  stocks by median daily turnover over the previous ``liq_days`` sessions, with at least
  ``min_history`` sessions of data and a price between ``min_price`` and ``max_price``.
  It is built from the full daily bhavcopy, so stocks that were later delisted, suspended
  or moved out of EQ are in it for as long as they qualified at the time.
* Entry: close > SMA(``trend``), RSI(2) < ``rsi_entry``, and (if ``min_drop`` > 0) a fall
  of at least ``min_drop`` over the last ``drop_days`` sessions, optionally only when the market
  (``regime`` close series, e.g. Nifty 50) is above its own SMA(``trend``).
  Candidates are ranked by RSI(2), lowest first, into free slots.
* Exit: close > SMA(``exit_ma``), or ``max_hold`` sessions held, or close below
  entry-signal close * (1 - ``stop``) when ``stop`` > 0.
* No re-entry into the same stock for ``cooldown`` sessions after an exit, so a time
  stop really ends the trade instead of rolling straight into a new one.
* Sizing: ``slots`` equal weights of 1/slots each; unused slots stay in cash.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def rsi(close: pd.DataFrame, n: int = 2) -> pd.DataFrame:
    """Wilder RSI per column."""
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.where(dn != 0, 100.0).where(close.notna())


def liquid_universe(close: pd.DataFrame, turnover: pd.DataFrame, top_n: int = 100,
                    liq_days: int = 126, min_history: int = 252, min_price: float = 50.0,
                    max_price: float = 5_000.0) -> pd.DataFrame:
    """Boolean frame: symbol is in the tradable universe on that day (rebuilt monthly)."""
    med = turnover.rolling(liq_days, min_periods=liq_days // 2).median()
    hist = close.notna().cumsum()
    elig = (hist >= min_history) & (close >= min_price) & (close <= max_price)
    score = med.where(elig)
    month = close.index.to_period("M")
    first_of_month = ~pd.Series(month, index=close.index).duplicated()
    uni = pd.DataFrame(False, index=close.index, columns=close.columns)
    current = pd.Series(False, index=close.columns)
    for day in close.index:
        if first_of_month[day]:
            # rank on the previous session's data only
            i = close.index.get_loc(day)
            if i > 0:
                s = score.iloc[i - 1].dropna()
                current = pd.Series(False, index=close.columns)
                current[s.nlargest(top_n).index] = True
        uni.loc[day] = current.values
    return uni


def targets(close: pd.DataFrame, universe: pd.DataFrame, regime: pd.Series | None = None,
            rsi_entry: float = 10.0, exit_ma: int = 5, max_hold: int = 10, slots: int = 4,
            trend: int = 200, stop: float = 0.0, use_regime: bool = False,
            cooldown: int = 5, min_drop: float = 0.0, drop_days: int = 3) -> pd.DataFrame:
    universe = universe.reindex(index=close.index, columns=close.columns).fillna(False).astype(bool)
    r2 = rsi(close, 2).to_numpy()
    sma_t = close.rolling(trend, min_periods=trend).mean().to_numpy()
    sma_x = close.rolling(exit_ma, min_periods=exit_ma).mean().to_numpy()
    px = close.to_numpy()
    drop = (close / close.shift(drop_days) - 1).to_numpy()
    uni = universe.to_numpy()
    if use_regime and regime is not None:
        reg = regime.reindex(close.index).ffill()
        reg_ok = (reg > reg.rolling(trend, min_periods=trend).mean()).to_numpy()
    else:
        reg_ok = np.ones(len(close), dtype=bool)

    w = np.zeros_like(px, dtype=float)
    held: dict[int, list] = {}  # col -> [bars, entry_close, days_without_price]
    last_exit: dict[int, int] = {}  # col -> day index of the last exit signal
    wt = 1.0 / slots
    for t in range(len(close)):
        # exits (decided on today's close)
        for j in list(held):
            h = held[j]
            h[0] += 1
            p = px[t, j]
            if np.isnan(p):
                h[2] += 1
                if h[2] >= 5:  # suspended/delisted: the backtester writes it off, free the slot
                    del held[j]
                    last_exit[j] = t
                continue  # no print today; keep holding, the backtester can't sell anyway
            h[2] = 0
            if (p > sma_x[t, j]) or h[0] >= max_hold or (stop > 0 and p < h[1] * (1 - stop)):
                del held[j]
                last_exit[j] = t
        # entries
        free = slots - len(held)
        if free > 0 and reg_ok[t]:
            ok = uni[t] & (px[t] > sma_t[t]) & (r2[t] < rsi_entry)
            if min_drop > 0:
                ok &= drop[t] <= -min_drop
            cand = np.flatnonzero(ok)
            cand = [j for j in cand if j not in held and t - last_exit.get(j, -10**9) > cooldown]
            cand.sort(key=lambda j: r2[t, j])
            for j in cand[:free]:
                held[j] = [0, px[t, j], 0]
        for j in held:
            w[t, j] = wt
    return pd.DataFrame(w, index=close.index, columns=close.columns)
