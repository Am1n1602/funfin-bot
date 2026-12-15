"""Polite HTTP fetch for NSE archive files."""

from __future__ import annotations

import time

import requests

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120.0 Safari/537.36")
_session: requests.Session | None = None


def fetch(url: str, retries: int = 3, timeout: float = 30.0) -> bytes | None:
    """Return the body, or None when the file does not exist (404 / holiday)."""
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"User-Agent": UA, "Accept": "*/*", "Referer": "https://www.nseindia.com/"})
    last: Exception | None = None
    for i in range(retries):
        try:
            r = _session.get(url, timeout=timeout)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content
        except requests.RequestException as e:  # network or 5xx/403: back off and retry
            last = e
            time.sleep(2 ** i)
    raise RuntimeError(f"failed to fetch {url}: {last}")
