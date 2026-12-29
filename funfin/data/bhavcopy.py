"""NSE capital-market bhavcopy: download, parse (legacy and UDiFF), cache per day.

* Legacy format (until early July 2024):
  ``content/historical/EQUITIES/YYYY/MON/cmDDMONYYYYbhav.csv.zip``
* UDiFF format (from 8 July 2024):
  ``content/cm/BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip``

Each trading day is cached as ``<root>/YYYY/YYYY-MM-DD.csv.gz`` (parsed, all series).
Days with no file (holidays) older than a week get an empty ``.none`` marker so they
are not requested again.
"""

from __future__ import annotations

import datetime as dt
import io
import time
import zipfile
from pathlib import Path
from typing import Callable, Iterable

import pandas as pd

from . import _http

BASE = "https://nsearchives.nseindia.com"
UDIFF_FROM = dt.date(2024, 7, 8)
# Saturday/Sunday sessions (budget days, Diwali muhurat, disaster-recovery drills). Skipping one
# makes the next session's prev_close disagree with our last close, which adjust.py would then
# mistake for a corporate action and erase that day's real move.
WEEKEND_SESSIONS = frozenset(dt.date.fromisoformat(d) for d in (
    "2012-01-07", "2012-03-03", "2012-09-08", "2013-05-11", "2013-11-03", "2014-03-22", "2015-02-28",
    "2016-10-30", "2019-10-27", "2020-02-01", "2020-11-14", "2023-11-12", "2024-01-20",
    "2024-03-02", "2024-05-18", "2025-02-01", "2026-02-01", "2026-11-08"))
COLUMNS = ["date", "symbol", "series", "open", "high", "low", "close", "prev_close",
           "volume", "turnover", "trades", "isin"]

_LEGACY = {"TIMESTAMP": "date", "SYMBOL": "symbol", "SERIES": "series", "OPEN": "open", "HIGH": "high",
           "LOW": "low", "CLOSE": "close", "PREVCLOSE": "prev_close", "TOTTRDQTY": "volume",
           "TOTTRDVAL": "turnover", "TOTALTRADES": "trades", "ISIN": "isin"}
_UDIFF = {"TradDt": "date", "TckrSymb": "symbol", "SctySrs": "series", "OpnPric": "open", "HghPric": "high",
          "LwPric": "low", "ClsPric": "close", "PrvsClsgPric": "prev_close", "TtlTradgVol": "volume",
          "TtlTrfVal": "turnover", "TtlNbOfTxsExctd": "trades", "ISIN": "isin"}


def legacy_url(day: dt.date) -> str:
    mon = day.strftime("%b").upper()
    return f"{BASE}/content/historical/EQUITIES/{day.year}/{mon}/cm{day:%d}{mon}{day.year}bhav.csv.zip"


def udiff_url(day: dt.date) -> str:
    return f"{BASE}/content/cm/BhavCopy_NSE_CM_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"


def _read_zip_csv(blob: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
        with zf.open(name) as f:
            return pd.read_csv(f, dtype=str, skipinitialspace=True)


def parse(raw: pd.DataFrame) -> pd.DataFrame:
    """Normalise either bhavcopy format to ``COLUMNS``."""
    raw = raw.rename(columns=lambda c: str(c).strip())
    if "TckrSymb" in raw.columns:
        df, fmt = raw.rename(columns=_UDIFF), "%Y-%m-%d"
    elif "SYMBOL" in raw.columns:
        df, fmt = raw.rename(columns=_LEGACY), "%d-%b-%Y"
    else:
        raise ValueError(f"unknown bhavcopy columns: {list(raw.columns)[:6]}")
    for c in COLUMNS:
        if c not in df:
            df[c] = pd.NA
    df = df[COLUMNS].copy()
    d = df["date"].str.strip()
    if fmt == "%d-%b-%Y":  # a few 2020 legacy files use two-digit years (13-Jul-20)
        two = d.str.len() == 9
        d = d.where(~two, d.str[:7] + "20" + d.str[7:])
    df["date"] = pd.to_datetime(d, format=fmt)
    for c in ("symbol", "series", "isin"):
        df[c] = df[c].astype("string").str.strip()
    for c in ("open", "high", "low", "close", "prev_close", "volume", "turnover", "trades"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.reset_index(drop=True)


class BhavcopyStore:
    def __init__(self, root: Path | str, fetch: Callable[[str], bytes | None] | None = None,
                 pause: float = 0.35):
        self.root = Path(root)
        self.fetch = fetch or _http.fetch
        self.pause = pause

    def _path(self, day: dt.date) -> Path:
        return self.root / str(day.year) / f"{day.isoformat()}.csv.gz"

    def get_day(self, day: dt.date) -> pd.DataFrame | None:
        if day.weekday() >= 5 and day not in WEEKEND_SESSIONS:
            return None
        p = self._path(day)
        if p.exists():
            return pd.read_csv(p, parse_dates=["date"])
        marker = p.with_suffix("").with_suffix(".none")
        if marker.exists():
            return None
        urls = [udiff_url(day), legacy_url(day)] if day >= UDIFF_FROM else [legacy_url(day), udiff_url(day)]
        for url in urls:
            blob = self.fetch(url)
            if self.pause:
                time.sleep(self.pause)
            if blob:
                df = parse(_read_zip_csv(blob))
                p.parent.mkdir(parents=True, exist_ok=True)
                df.to_csv(p, index=False)
                return df
        if (dt.date.today() - day).days > 7:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch()
        return None

    def sync(self, start: dt.date, end: dt.date) -> int:
        n = 0
        weekends = [d for d in WEEKEND_SESSIONS if start <= d <= end]
        for day in sorted([*pd.bdate_range(start, end).date, *weekends]):
            if self.get_day(day) is not None:
                n += 1
        return n

    def load(self, start: dt.date, end: dt.date, symbols: Iterable[str] | None = None,
             series: Iterable[str] = ("EQ",)) -> pd.DataFrame:
        """Concatenate cached days only (no downloads)."""
        syms, ser = (set(symbols) if symbols else None), set(series)
        parts = []
        for p in sorted(self.root.glob("*/*.csv.gz")):
            day = dt.date.fromisoformat(p.name[:10])
            if not (start <= day <= end):
                continue
            df = pd.read_csv(p, parse_dates=["date"])
            df = df[df["series"].isin(ser)]
            if syms is not None:
                df = df[df["symbol"].isin(syms)]
            parts.append(df)
        if not parts:
            return pd.DataFrame(columns=COLUMNS)
        return pd.concat(parts, ignore_index=True).sort_values(["symbol", "date"]).reset_index(drop=True)
