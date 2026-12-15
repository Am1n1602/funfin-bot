"""Walk-forward evaluation: tune on a rolling train window, trade the next test window.

For each test year the parameter set with the best train-window objective is chosen,
and its targets are spliced into one target series. A single backtest over the spliced
targets gives the stitched out-of-sample equity, including the cost of switching
parameters between years. Nothing after ``holdout_start`` is used unless asked.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Callable

import pandas as pd

from .backtest import BacktestResult, run_backtest
from .metrics import summarize

TargetFn = Callable[..., pd.DataFrame]


@dataclass
class Fold:
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp
    params: dict
    train_score: float


def param_grid(grid: dict[str, list]) -> list[dict]:
    keys = list(grid)
    return [dict(zip(keys, vals)) for vals in itertools.product(*grid.values())]


def make_folds(first: pd.Timestamp, last: pd.Timestamp, train_years: int = 3, test_years: int = 1):
    """Calendar-year folds: train [y-3, y-1], test [y], for every full test year <= last."""
    y = first.year + (1 if first > pd.Timestamp(first.year, 1, 1) + pd.Timedelta(days=7) else 0)
    y += train_years
    while pd.Timestamp(y + test_years - 1, 12, 31) <= last + pd.Timedelta(days=7):
        yield (pd.Timestamp(y - train_years, 1, 1), pd.Timestamp(y - 1, 12, 31),
               pd.Timestamp(y, 1, 1), pd.Timestamp(y + test_years - 1, 12, 31))
        y += test_years


def walk_forward(
    open_: pd.DataFrame,
    close: pd.DataFrame,
    target_fn: TargetFn,
    grid: dict[str, list],
    holdout_start: pd.Timestamp,
    data_start: pd.Timestamp | None = None,
    objective: str = "sharpe",
    train_years: int = 3,
    **bt_kwargs,
) -> tuple[BacktestResult, list[Fold]]:
    close_is = close[close.index < holdout_start]
    open_is = open_[open_.index < holdout_start]
    data_start = data_start or close_is.index[0]
    combos = param_grid(grid)
    # targets per combo are computed on all in-sample data (indicators only look back)
    tgt_cache = {i: target_fn(close_is, **p) for i, p in enumerate(combos)}
    full_runs = {i: run_backtest(open_is, close_is, t, **bt_kwargs) for i, t in tgt_cache.items()}

    folds: list[Fold] = []
    spliced = pd.DataFrame(0.0, index=close_is.index, columns=close_is.columns)
    for tr_s, tr_e, te_s, te_e in make_folds(data_start, close_is.index[-1], train_years):
        best_i, best = None, -float("inf")
        for i, res in full_runs.items():
            eq = res.equity[(res.equity.index >= tr_s) & (res.equity.index <= tr_e)]
            if len(eq) < 50:
                continue
            score = summarize(eq)[objective]
            if pd.notna(score) and score > best:
                best_i, best = i, score
        if best_i is None:
            continue
        mask = (spliced.index >= te_s) & (spliced.index <= te_e)
        spliced.loc[mask] = tgt_cache[best_i].loc[mask]
        folds.append(Fold(tr_s, tr_e, te_s, te_e, combos[best_i], best))

    if not folds:
        raise ValueError("not enough data for a single walk-forward fold")
    oos_start = folds[0].test_start
    # signal of the last pre-OOS day must not leak a position into the first OOS day
    result = run_backtest(open_is, close_is, spliced, start=oos_start, **bt_kwargs)
    return result, folds
