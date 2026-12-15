"""NSE daily index closes (``ind_close_all_DDMMYYYY.csv``), cached per day."""

from __future__ import annotations

import datetime as dt
import io
import time
from pathlib import Path
from typing import Callable

import pandas as pd

from . import _http

BASE = "https://nsearchives.nseindia.com/content/indices"


def url(day: dt.date) -> str:
    return f"{BASE}/ind_close_all_{day:%d%m%Y}.csv"


def parse(blob: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(blob), skipinitialspace=True)
    df.columns = [c.strip() for c in df.columns]
    out = pd.DataFrame({
        "date": pd.to_datetime(df["Index Date"].str.strip(), dayfirst=True),
        "index": df["Index Name"].str.strip(),
    })
    for src, dst in (("Open Index Value", "open"), ("High Index Value", "high"),
                     ("Low Index Value", "low"), ("Closing Index Value", "close")):
        out[dst] = pd.to_numeric(df.get(src), errors="coerce")
    return out


class IndexStore:
    def __init__(self, root: Path | str, fetch: Callable[[str], bytes | None] | None = None,
                 pause: float = 0.35):
        self.root, self.fetch, self.pause = Path(root), fetch or _http.fetch, pause

    def get_day(self, day: dt.date) -> pd.DataFrame | None:
        if day.weekday() >= 5:
            return None
        p = self.root / str(day.year) / f"{day.isoformat()}.csv"
        marker = p.with_suffix(".none")
        if p.exists():
            return pd.read_csv(p, parse_dates=["date"])
        if marker.exists():
            return None
        blob = self.fetch(url(day))
        if self.pause:
            time.sleep(self.pause)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not blob:
            if (dt.date.today() - day).days > 7:
                marker.touch()
            return None
        df = parse(blob)
        df.to_csv(p, index=False)
        return df

    def sync(self, start: dt.date, end: dt.date) -> int:
        return sum(self.get_day(d) is not None for d in pd.bdate_range(start, end).date)

    def load(self, names: list[str] | None = None) -> pd.DataFrame:
        parts = [pd.read_csv(p, parse_dates=["date"]) for p in sorted(self.root.glob("*/*.csv"))]
        if not parts:
            return pd.DataFrame(columns=["date", "index", "open", "high", "low", "close"])
        df = pd.concat(parts, ignore_index=True)
        return df[df["index"].isin(names)] if names else df
