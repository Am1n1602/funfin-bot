"""Milestone 3: momentum, breakout and event strategies on a Nifty 500 universe.

All strategies share one slot engine (``slot_targets``): each day, on the close,

1. held positions are checked for exits: time stop (``max_hold`` sessions), hard stop
   (close below entry close * (1 - ``stop``)), trailing stop (close below the highest
   close since entry * (1 - ``trail``)), and an optional trend exit (close < SMA(``exit_ma``));
2. free slots are filled with the best-scoring candidates of the day (a strategy turns its
   rules into a ``score`` frame: NaN = no signal, higher = better).

Signals use closes up to and including day t; the backtester fills at t+1, so there is no
look-ahead. A symbol that just exited cannot re-enter for ``cooldown`` sessions, which keeps
every holding inside the 20-session cap instead of silently rolling it over.

Universe: ``nifty500_universe`` approximates Nifty 500 membership point in time. NSE ranks
Nifty 500 by free-float market cap among liquid stocks; the bhavcopy has no share counts,
so we rank by 6-month median turnover (traded value), which overlaps heavily with market cap
among large and mid caps, and rebuild the list monthly from the full bhavcopy (delisted
stocks included, so no survivorship bias).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .mean_reversion import liquid_universe


def nifty500_universe(close: pd.DataFrame, turnover: pd.DataFrame, top_n: int = 500,
                      liq_days: int = 126, min_history: int = 252, min_price: float = 20.0,
                      max_price: float = float("inf")) -> pd.DataFrame:
    return liquid_universe(close, turnover, top_n=top_n, liq_days=liq_days,
                           min_history=min_history, min_price=min_price, max_price=max_price)


def market_ok(index_close: pd.Series | None, dates: pd.DatetimeIndex, sma: int = 200) -> np.ndarray:
    """True on days the market index closes above its own SMA (or always, without an index)."""
    if index_close is None:
        return np.ones(len(dates), dtype=bool)
    s = index_close.reindex(dates).ffill()
    return (s > s.rolling(sma, min_periods=sma).mean()).to_numpy()


def slot_targets(close: pd.DataFrame, score: pd.DataFrame, slots: int = 5, max_hold: int = 20,
                 stop: float = 0.0, trail: float = 0.0, exit_ma: int = 0, cooldown: int = 20,
                 regime: np.ndarray | None = None, regime_exit: bool = False,
                 size: np.ndarray | None = None, dd_pause: float = 0.0,
                 pause_days: int = 40) -> pd.DataFrame:
    """Equal-weight slot portfolio from a daily candidate ``score`` (NaN = not a candidate).

    Crash guards (all off by default):
    * ``size``: per-day multiplier (0-1) applied to a new position's weight at entry, e.g.
      volatility targeting; the weight then stays fixed for the trade, so it doesn't churn.
    * ``dd_pause``: track the book's own paper equity (close to close, before costs); when it
      falls ``dd_pause`` below its peak, open no new trades for ``pause_days`` sessions, then
      restart the peak from there.
    """
    px = close.to_numpy()
    rets = np.nan_to_num(close.pct_change(fill_method=None).to_numpy(), nan=0.0)
    paper, peak, paused_until = 1.0, 1.0, -1
    sc = score.reindex_like(close).to_numpy()
    sma_x = close.rolling(exit_ma, min_periods=exit_ma).mean().to_numpy() if exit_ma else None
    reg = np.ones(len(close), dtype=bool) if regime is None else regime
    w = np.zeros_like(px, dtype=float)
    held: dict[int, list] = {}  # col -> [bars, entry_close, peak_close, days_without_price, weight]
    last_exit: dict[int, int] = {}
    wt = 1.0 / slots
    for t in range(len(close)):
        if t > 0 and dd_pause > 0:
            paper *= 1 + float(w[t - 1] @ rets[t])
            peak = max(peak, paper)
            if t > paused_until and paper < peak * (1 - dd_pause):
                paused_until = t + pause_days
            if t == paused_until:
                peak = paper
        for j in list(held):
            h = held[j]
            h[0] += 1
            p = px[t, j]
            if np.isnan(p):
                h[3] += 1
                if h[3] >= 5:  # suspended/delisted: the backtester writes it off
                    del held[j]
                    last_exit[j] = t
                continue
            h[3] = 0
            h[2] = max(h[2], p)
            if (h[0] >= max_hold
                    or (stop > 0 and p < h[1] * (1 - stop))
                    or (trail > 0 and p < h[2] * (1 - trail))
                    or (sma_x is not None and p < sma_x[t, j])
                    or (regime_exit and not reg[t])):
                del held[j]
                last_exit[j] = t
        free = slots - len(held)
        if free > 0 and reg[t] and t > paused_until:
            row = sc[t]
            cand = np.flatnonzero(~np.isnan(row) & ~np.isnan(px[t]))
            cand = [j for j in cand if j not in held and t - last_exit.get(j, -10**9) > cooldown]
            cand.sort(key=lambda j: -row[j])
            for j in cand[:free]:
                held[j] = [0, px[t, j], px[t, j], 0, wt * (1.0 if size is None else float(size[t]))]
        for j, h in held.items():
            w[t, j] = h[4]
    return pd.DataFrame(w, index=close.index, columns=close.columns)


# --------------------------------------------------------------------------- scores
def _ret(close: pd.DataFrame, n: int, skip: int = 0) -> pd.DataFrame:
    return close.shift(skip) / close.shift(n) - 1


def _vol(close: pd.DataFrame, n: int) -> pd.DataFrame:
    return close.pct_change(fill_method=None).rolling(n, min_periods=n // 2).std() * np.sqrt(252)


def breakout_score(close, volume, universe, lookback: int = 55, vol_mult: float = 1.5,
                   trend: int = 200) -> pd.DataFrame:
    """Close at a new ``lookback``-day closing high on volume >= ``vol_mult`` x its 50-day average,
    above SMA(``trend``). Ranked by 6-month return (strongest first)."""
    prior_high = close.shift(1).rolling(lookback, min_periods=lookback).max()
    rel_vol = volume / volume.shift(1).rolling(50, min_periods=40).mean()
    sma = close.rolling(trend, min_periods=trend).mean()
    ok = universe & (close > prior_high) & (rel_vol >= vol_mult) & (close > sma)
    return _ret(close, 126).where(ok)


def momentum_score(close, universe, lookback: int = 126, skip: int = 0, risk_adj: bool = False,
                   trend: int = 200, top_pct: float = 1.0) -> pd.DataFrame:
    """Cross-sectional momentum: rank the universe by ``lookback``-day return (optionally divided
    by volatility), skipping the last ``skip`` days. Only stocks above SMA(``trend``) and inside
    the top ``top_pct`` by score qualify. The slot engine takes the best into free slots."""
    r = _ret(close, lookback, skip)
    if risk_adj:
        r = r / _vol(close, lookback)
    sma = close.rolling(trend, min_periods=trend).mean()
    s = r.where(universe & (close > sma))
    if top_pct < 1.0:
        s = s.where(s.rank(axis=1, pct=True) >= 1 - top_pct)
    return s


def lowvol_momentum_score(close, universe, lookback: int = 126, vol_days: int = 126,
                          vol_pct: float = 0.5, trend: int = 200) -> pd.DataFrame:
    """Momentum among the calmest stocks: keep the ``vol_pct`` least volatile names of the
    universe each day, then rank by ``lookback``-day return."""
    v = _vol(close, vol_days).where(universe)
    calm = v.rank(axis=1, pct=True) <= vol_pct
    sma = close.rolling(trend, min_periods=trend).mean()
    return _ret(close, lookback).where(universe & calm & (close > sma))


def gap_drift_score(close, open_, volume, universe, min_gap: float = 0.04, vol_mult: float = 3.0,
                    trend: int = 50) -> pd.DataFrame:
    """Earnings-style news gap (post-announcement drift proxy): the stock opens >= ``min_gap``
    above the previous close on >= ``vol_mult`` x average volume and holds the gap (closes above
    the open), in an uptrend. Ranked by the day's relative volume."""
    gap = open_ / close.shift(1) - 1
    rel_vol = volume / volume.shift(1).rolling(50, min_periods=40).mean()
    sma = close.rolling(trend, min_periods=trend).mean()
    ok = universe & (gap >= min_gap) & (rel_vol >= vol_mult) & (close >= open_) & (close > sma)
    return rel_vol.where(ok)


def squeeze_breakout_score(close, high, low, universe, squeeze_days: int = 20, pct: float = 0.2,
                           lookback: int = 20, trend: int = 200) -> pd.DataFrame:
    """Volatility-contraction breakout: the last ``squeeze_days`` range (as % of price) sits in
    the bottom ``pct`` of the stock's own past year, and today closes above the prior
    ``lookback``-day high, above SMA(``trend``). Ranked by tightness (tightest first)."""
    rng = (high.rolling(squeeze_days).max() / low.rolling(squeeze_days).min() - 1)
    prev_rng = rng.shift(1)
    tight_rank = prev_rng.rolling(252, min_periods=126).rank(pct=True)
    prior_high = close.shift(1).rolling(lookback, min_periods=lookback).max()
    sma = close.rolling(trend, min_periods=trend).mean()
    ok = universe & (tight_rank <= pct) & (close > prior_high) & (close > sma)
    return (-prev_rng).where(ok)


def high52_score(close, universe, near: float = 0.95, trend: int = 200) -> pd.DataFrame:
    """52-week-high proximity (George & Hwang): stocks within ``near`` of their 252-day closing
    high, ranked by closeness to it, then by 6-month return as a tie-breaker."""
    hi = close.rolling(252, min_periods=200).max()
    prox = close / hi
    sma = close.rolling(trend, min_periods=trend).mean()
    ok = universe & (prox >= near) & (close > sma)
    return (prox + 0.01 * _ret(close, 126).clip(-1, 5)).where(ok)


def residual_momentum_score(close, universe, index_close: pd.Series, lookback: int = 252,
                            skip: int = 21, trend: int = 200) -> pd.DataFrame:
    """Residual (idiosyncratic) momentum (Blitz, Huij & Martens 2011): strip each stock's
    market beta to the Nifty 500 out of its daily returns over ``lookback`` days, then rank by
    the sum of residual returns (skipping the last ``skip`` days) divided by their volatility.
    It tends to crash less than plain momentum when the market turns."""
    r = close.pct_change(fill_method=None)
    m = index_close.reindex(close.index).ffill().pct_change(fill_method=None)
    mp = lookback // 2
    cov = r.rolling(lookback, min_periods=mp).cov(m)
    var = m.rolling(lookback, min_periods=mp).var()
    beta = cov.div(var, axis=0)
    resid = r - beta.mul(m, axis=0)
    num = resid.shift(skip).rolling(lookback - skip, min_periods=mp).sum()
    den = resid.shift(skip).rolling(lookback - skip, min_periods=mp).std()
    sma = close.rolling(trend, min_periods=trend).mean()
    return (num / den).where(universe & (close > sma))


def momentum_pullback_score(close, universe, lookback: int = 126, top_pct: float = 0.2,
                            dip: float = 0.05, dip_days: int = 5, trend: int = 200) -> pd.DataFrame:
    """Buy the dip in a leader: the stock is in the top ``top_pct`` of the universe by
    ``lookback``-day return and has just fallen at least ``dip`` over ``dip_days`` sessions,
    still above SMA(``trend``). Ranked by momentum. Expected moves are bigger than a plain
    RSI(2) bounce, which matters against ~0.6% round-trip costs."""
    mom = _ret(close, lookback).where(universe)
    leader = mom.rank(axis=1, pct=True) >= 1 - top_pct
    drop = close / close.shift(dip_days) - 1
    sma = close.rolling(trend, min_periods=trend).mean()
    return mom.where(leader & (drop <= -dip) & (close > sma))


def lowvol_high52_score(close, universe, vol_pct: float = 0.5, near: float = 0.90,
                        lookback: int = 252, trend: int = 200) -> pd.DataFrame:
    """Consensus of the two best round-1 signals: a calm stock (bottom ``vol_pct`` by
    6-month volatility) within ``near`` of its 52-week high, ranked by ``lookback``-day return."""
    v = _vol(close, 126).where(universe)
    calm = v.rank(axis=1, pct=True) <= vol_pct
    hi = close.rolling(252, min_periods=200).max()
    sma = close.rolling(trend, min_periods=trend).mean()
    return _ret(close, lookback).where(universe & calm & (close / hi >= near) & (close > sma))


def breadth_ok(close: pd.DataFrame, universe: pd.DataFrame, min_share: float = 0.5,
               sma: int = 200) -> np.ndarray:
    """True when at least ``min_share`` of the universe closes above its own SMA(``sma``).
    Catches mid/small-cap bear phases that a cap-weighted index filter misses."""
    above = (close > close.rolling(sma, min_periods=sma).mean()) & universe
    share = above.sum(axis=1) / universe.sum(axis=1).replace(0, np.nan)
    return (share >= min_share).to_numpy()


def vol_target_size(index_close: pd.Series, dates: pd.DatetimeIndex, target: float = 0.15,
                    window: int = 20) -> np.ndarray:
    """Position-size multiplier min(1, target / realised index volatility)."""
    s = index_close.reindex(dates).ffill()
    vol = s.pct_change(fill_method=None).rolling(window, min_periods=window // 2).std() * np.sqrt(252)
    return (target / vol).clip(upper=1.0).fillna(1.0).to_numpy()
