"""Daily-bar, cash-only, long-only portfolio backtester.

Conventions (from the plan's "Model reality" rules):

* ``targets`` holds portfolio weights decided with data up to the close of day t.
  They are executed at the open of day t+1. No look-ahead.
* Whole shares only, no leverage, no shorting. Sells execute before buys.
* Every fill pays slippage (a fraction of price, against you) plus Zerodha charges
  from ``funfin.costs``.
* Orders only happen when a symbol's target weight changes (or when ``rebalance``
  marks a day), so a constant target does not churn on price drift.
* Idle cash can earn ``cash_rate`` per year (0 by default; e.g. a liquid ETF).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

from .costs import EQUITY_DELIVERY, ZerodhaCosts


@dataclass
class Trade:
    symbol: str
    entry_date: pd.Timestamp
    entry_price: float
    qty: int
    entry_cost: float
    exit_date: pd.Timestamp | None = None
    exit_price: float | None = None
    exit_cost: float = 0.0
    bars_held: int = 0

    @property
    def pnl(self) -> float:
        if self.exit_price is None:
            return float("nan")
        return (self.exit_price - self.entry_price) * self.qty - self.entry_cost - self.exit_cost

    @property
    def ret(self) -> float:
        return self.pnl / (self.entry_price * self.qty)


@dataclass
class BacktestResult:
    equity: pd.Series                     # mark-to-close equity per day
    positions: pd.DataFrame               # shares held at each close
    trades: list[Trade]
    fills: pd.DataFrame                   # every order
    total_costs: float
    params: dict = field(default_factory=dict)

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().fillna(0.0)

    def trades_frame(self) -> pd.DataFrame:
        rows = [
            {
                "symbol": t.symbol, "entry_date": t.entry_date, "exit_date": t.exit_date,
                "qty": t.qty, "entry_price": t.entry_price, "exit_price": t.exit_price,
                "costs": t.entry_cost + t.exit_cost, "pnl": t.pnl, "ret": t.ret,
                "bars_held": t.bars_held,
            }
            for t in self.trades
        ]
        return pd.DataFrame(rows)


def run_backtest(
    open_: pd.DataFrame,
    close: pd.DataFrame,
    targets: pd.DataFrame,
    capital: float = 50_000.0,
    costs: ZerodhaCosts = EQUITY_DELIVERY,
    slippage: float = 0.0005,
    cash_rate: float = 0.0,
    rebalance: pd.Series | None = None,
    start: pd.Timestamp | None = None,
    end: pd.Timestamp | None = None,
    stale_exit_days: int = 0,
    stale_haircut: float = 0.25,
) -> BacktestResult:
    """Simulate ``targets`` (weights, rows = signal dates) on ``open_``/``close`` (wide frames).

    ``stale_exit_days`` > 0: a held stock with no close for that many sessions in a row
    (suspended, delisted, moved out of the EQ series) is written off and sold at its last
    close less ``stale_haircut``, so a dead position can't sit in the book at a stale price.
    """
    open_, close = open_.align(close, join="inner")
    targets = targets.reindex(index=close.index, columns=close.columns).fillna(0.0)
    if (targets < 0).any().any() or (targets.sum(axis=1) > 1 + 1e-9).any():
        raise ValueError("targets must be long-only and sum to at most 1 (no leverage)")

    dates = close.index
    if start is not None:
        dates = dates[dates >= start]
    if end is not None:
        dates = dates[dates <= end]
    symbols = list(close.columns)
    pos = dict.fromkeys(symbols, 0)
    open_trades: dict[str, Trade] = {}
    cash = float(capital)
    trades: list[Trade] = []
    fills = []
    total_costs = 0.0
    eq_vals, pos_rows = [], []
    prev_target = pd.Series(0.0, index=symbols)
    daily_cash = (1 + cash_rate) ** (1 / 252) - 1

    loc = {d: i for i, d in enumerate(close.index)}
    missing = dict.fromkeys(symbols, 0)
    stale_exits = []
    for n, day in enumerate(dates):
        i = loc[day]
        cash *= 1 + daily_cash
        # --- execute yesterday's signal at today's open -------------------------
        if i > 0 and n > 0:
            sig_day = close.index[i - 1]
            tgt = targets.loc[sig_day]
            force = bool(rebalance.get(sig_day, False)) if rebalance is not None else False
            changed = (tgt - prev_target).abs() > 1e-12
            if changed.any() or force:
                px_open = open_.loc[day]
                held_val = sum(pos[s] * px_open[s] for s in symbols if pos[s] and not math.isnan(px_open[s]))
                equity_open = cash + held_val
                desired = {}
                for s in symbols:
                    if not (changed[s] or force):
                        continue
                    p = px_open[s]
                    if math.isnan(p) or p <= 0:
                        continue  # no price: cannot trade today, retry tomorrow
                    desired[s] = int(equity_open * tgt[s] // p)
                # sells first
                for s, want in desired.items():
                    if want < pos[s]:
                        qty = pos[s] - want
                        px = px_open[s] * (1 - slippage)
                        c = costs.charges("sell", qty * px)
                        cash += qty * px - c
                        total_costs += c
                        fills.append((day, s, "sell", qty, px, c))
                        _close_trade(open_trades, trades, s, day, px, qty, c)
                        pos[s] = want
                # then buys, shrinking qty until it fits in cash
                for s, want in desired.items():
                    if want > pos[s]:
                        qty = want - pos[s]
                        px = px_open[s] * (1 + slippage)
                        while qty > 0 and qty * px + costs.charges("buy", qty * px) > cash:
                            qty -= 1
                        if qty <= 0:
                            continue
                        c = costs.charges("buy", qty * px)
                        cash -= qty * px + c
                        total_costs += c
                        fills.append((day, s, "buy", qty, px, c))
                        _open_trade(open_trades, s, day, px, qty, c)
                        pos[s] += qty
                prev_target = prev_target.copy()
                for s in desired:
                    prev_target[s] = tgt[s]
                # symbols we could not price keep their old target so we retry
        # --- mark to close --------------------------------------------------------
        px_close = close.loc[day]
        if stale_exit_days:
            for s in symbols:
                if not pos[s]:
                    missing[s] = 0
                    continue
                missing[s] = missing[s] + 1 if math.isnan(px_close[s]) else 0
                if missing[s] >= stale_exit_days:
                    qty = pos[s]
                    px = _last_valid(close[s], day) * (1 - stale_haircut)
                    c = costs.charges("sell", qty * px)
                    cash += qty * px - c
                    total_costs += c
                    fills.append((day, s, "stale_exit", qty, px, c))
                    _close_trade(open_trades, trades, s, day, px, qty, c)
                    pos[s] = 0
                    missing[s] = 0
                    stale_exits.append((day, s))
        val = cash
        for s in symbols:
            if pos[s]:
                p = px_close[s]
                val += pos[s] * (p if not math.isnan(p) else _last_valid(close[s], day))
        for t in open_trades.values():
            t.bars_held += 1
        eq_vals.append(val)
        pos_rows.append(dict(pos))

    for t in open_trades.values():
        trades.append(t)  # still open at the end
    equity = pd.Series(eq_vals, index=dates, name="equity")
    positions = pd.DataFrame(pos_rows, index=dates)
    fills_df = pd.DataFrame(fills, columns=["date", "symbol", "side", "qty", "price", "costs"])
    return BacktestResult(equity, positions, trades, fills_df, total_costs)


def _last_valid(s: pd.Series, day) -> float:
    v = s.loc[:day].dropna()
    return float(v.iloc[-1]) if len(v) else 0.0


def _open_trade(open_trades, s, day, px, qty, c):
    t = open_trades.get(s)
    if t is None:
        open_trades[s] = Trade(s, day, px, qty, c)
    else:  # add to position: average in
        tot = t.qty + qty
        t.entry_price = (t.entry_price * t.qty + px * qty) / tot
        t.qty = tot
        t.entry_cost += c


def _close_trade(open_trades, trades, s, day, px, qty, c):
    t = open_trades.get(s)
    if t is None:
        return
    if qty >= t.qty:
        t.exit_date, t.exit_price, t.exit_cost = day, px, c
        trades.append(t)
        del open_trades[s]
    else:  # partial exit: split the trade
        frac = qty / t.qty
        part = Trade(s, t.entry_date, t.entry_price, qty, t.entry_cost * frac,
                     day, px, c, t.bars_held)
        trades.append(part)
        t.qty -= qty
        t.entry_cost *= 1 - frac


def wide(df: pd.DataFrame, field: str) -> pd.DataFrame:
    """Long bhavcopy frame -> wide (date x symbol) frame of one field."""
    return df.pivot_table(index="date", columns="symbol", values=field, aggfunc="last").sort_index()
