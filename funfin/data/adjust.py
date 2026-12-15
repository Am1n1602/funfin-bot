"""Split/bonus adjustment using NSE's own adjusted ``prev_close``.

On an ex-date NSE publishes ``prev_close`` already adjusted for the action, so
``prev_close[t] / close[t-1]`` is the adjustment ratio. Ordinary days have a ratio
of 1 (dividends are not adjusted by NSE), so anything off by more than ``tol`` is
treated as a corporate action and all earlier prices are scaled back.

NSE does not always adjust ``prev_close`` (NIFTYBEES' 1:10 split on 2019-12-19 kept
the old 1,292 prev close). So when ``prev_close`` says nothing happened but the
price jumps by close to a standard split/bonus ratio (1:2, 1:5, 1:10, ...),
that jump is treated as the action instead.
"""

from __future__ import annotations

import pandas as pd

PRICE_COLS = ["open", "high", "low", "close", "prev_close"]
SPLIT_RATIOS = (2, 3, 4, 5, 10, 20, 50, 100)


def adjust_symbol(df: pd.DataFrame, tol: float = 0.01) -> pd.DataFrame:
    df = df.sort_values("date").reset_index(drop=True).copy()
    ratio = (df["prev_close"] / df["close"].shift(1)).fillna(1.0)
    is_action = (ratio - 1).abs() > tol
    # fallback for unadjusted prev_close: a price jump near a standard split ratio
    jump = (df["open"] / df["close"].shift(1)).fillna(1.0)
    for k in SPLIT_RATIOS:
        for r in (1 / k, float(k)):
            hit = ~is_action & ((jump / r - 1).abs() < 0.08)
            ratio = ratio.where(~hit, r)
            is_action = is_action | hit
    ratio = ratio.where(is_action, 1.0)
    # factor for row i = product of ratios of all later ex-dates
    factor = ratio[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    for c in PRICE_COLS:
        if c in df:
            df[c] = df[c] * factor
    if "volume" in df:
        df["volume"] = df["volume"] / factor
    df.attrs["actions"] = pd.DataFrame({"date": df.loc[is_action, "date"],
                                        "ratio": ratio[is_action]}).reset_index(drop=True)
    return df
