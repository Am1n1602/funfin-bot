"""aman's yearly rule: at the start of each year buy the Nifty 50 stock with the best return in
the previous calendar year, hold it for the year, then switch. 2015 to date, nothing tuned.

Index members come from NSE's own month-end list for December of the previous year
(mcwb_decYY.zip), so there is no survivorship bias. Data needed (not in git):
  data/bhav  daily bhavcopies from 2013-12-30   data/mcwb/YY/nifty*mcwb.csv
Benchmark is NIFTYBEES, which reinvests dividends, so held-stock dividends are credited in cash
on the ex-date and reinvested at the next yearly switch (DIVIDENDS, from NSE corporate actions).
"""
from __future__ import annotations

import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from funfin.costs import EQUITY_DELIVERY, EQUITY_ETF_DELIVERY  # noqa: E402
from funfin.data.adjust import adjust_symbol  # noqa: E402

CAPITAL, SLIPPAGE = 50_000.0, 0.001
YEARS = range(2015, 2027)
# old symbol -> symbol used throughout (same company, renamed on NSE)
RENAMES = {"SSLT": "VEDL", "SESAGOA": "VEDL", "INFRATEL": "INDUSTOWER", "TATAMOTORS": "TMPV",
           "ZOMATO": "ETERNAL", "LTI": "LTIM", "TATAGLOBAL": "TATACONSUM", "SRTRANSFIN": "SHRIRAMFIN",
           "IBULHSGFIN": "SAMMAANCAP"}
DIV_FILE = ROOT / "funfin/data/static/yearly_winner_dividends.csv"  # symbol,ex_date,amount (as paid)


def members(year: int) -> list[str]:
    """Nifty 50 list at the end of December before ``year``."""
    d = ROOT / "data/mcwb" / f"{(year - 1) % 100:02d}"
    f = next(p for p in d.glob("nifty*mcwb.csv") if "next" not in p.name)
    rows = [r for r in csv.reader(f.open(encoding="latin-1")) if r and r[0].strip().isdigit()]
    syms = [r[1].strip() for r in rows]
    # drop NSE's temporary demerger placeholder and Tata Motors' second share class
    return [RENAMES.get(s, s) for s in syms if not s.startswith("DUMMY") and s != "TATAMTRDVR"]


def _read(args):
    p, keep = args
    df = pd.read_csv(p, parse_dates=["date"])
    df["symbol"] = df["symbol"].replace(RENAMES)
    return df[df["symbol"].isin(keep) & df["series"].isin(["EQ", "BE"])]


def load(keep: set[str]) -> pd.DataFrame:
    files = sorted((ROOT / "data/bhav").glob("*/*.csv.gz"))
    with ProcessPoolExecutor() as ex:
        raw = pd.concat(ex.map(_read, [(f, keep) for f in files], chunksize=50))
    raw = raw.sort_values("turnover").drop_duplicates(["symbol", "date"], keep="last")
    raw["raw_close"] = raw["close"]
    raw["vwap"] = raw["turnover"] / raw["volume"]
    out = []
    for s, g in raw.groupby("symbol"):
        a = adjust_symbol(g)
        a["factor"] = a["close"] / a["raw_close"]
        a["vwap"] *= a["factor"]
        for r in a.attrs["actions"].itertuples():
            print(f"action {s} {r.date.date()} {r.ratio:.4f}")
        a.attrs = {}
        out.append(a)
    return pd.concat(out)


def simulate(px, fac, vw, picks: dict[int, list[str]], divs, costs=EQUITY_DELIVERY, whole=True):
    """Equal-weight ``picks[year]``, switched at the first session's VWAP. Units are adjusted shares."""
    days = px.index[px.index.year >= 2015]
    first = {y: days[days.year == y][0] for y in YEARS}
    cash, units, eq, trades = CAPITAL, {}, {}, []
    start_value = CAPITAL
    for d in days:
        for s, u in units.items():
            for amt in divs.get((s, d), []):
                cash += u * fac.at[d, s] * amt  # u*factor = shares actually held that day
        y = d.year
        if d == first[y] and units.keys() != set(picks[y]):
            for s, u in list(units.items()):
                val = u * vw.at[d, s] * (1 - SLIPPAGE)
                cash += val - costs.charges("sell", val)
            budget, units = cash / len(picks[y]), {}
            for s in picks[y]:
                p, f = vw.at[d, s] * (1 + SLIPPAGE), fac.at[d, s]
                sh = budget / (p / f * 1.0025)
                sh = np.floor(sh) if whole else sh
                val = sh * p / f
                cash -= val + costs.charges("buy", val)
                units[s] = sh / f
            assert cash > -1e-6
        eq[d] = cash + sum(u * px.at[d, s] for s, u in units.items())
    return pd.Series(eq)


def stats(eq: pd.Series) -> dict:
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    path = pd.concat([pd.Series([CAPITAL]), eq])
    r = eq.pct_change().dropna()
    m = eq.resample("ME").last()
    mr = (m / m.shift(1).fillna(CAPITAL) - 1)
    ye = eq.resample("YE").last()
    return {"final": round(eq.iloc[-1]), "cagr": (eq.iloc[-1] / CAPITAL) ** (1 / yrs) - 1,
            "max_dd": float((path / path.cummax() - 1).min()), "sharpe": float(r.mean() / r.std() * 252 ** .5),
            "pos_months": float((mr > 0).mean()),
            "years": {str(k.year): float(v) for k, v in (ye / ye.shift(1).fillna(CAPITAL) - 1).items()}}


def main():
    mem = {y: members(y) for y in YEARS}
    df = load(set().union(*mem.values()) | {"NIFTYBEES"})
    P = {c: df.pivot(index="date", columns="symbol", values=c) for c in ("close", "vwap", "factor")}
    px, vw, fac = P["close"].ffill(), P["vwap"].ffill(), P["factor"].ffill()
    ye = px.groupby(px.index.year).last()
    ranks, picks = {}, {}
    for y in YEARS:
        r = (ye.loc[y - 1] / ye.loc[y - 2] - 1)[mem[y]]
        if r.isna().any():
            print(y, "no full-year history:", list(r[r.isna()].index))
        ranks[y] = r.sort_values(ascending=False)
        picks[y] = ranks[y].index[0]
        nxt = (ye.loc[y] / ye.loc[y - 1] - 1)[mem[y]]
        print(y, len(mem[y]), "| prev-yr top3", ", ".join(f"{s} {v:+.1%}" for s, v in ranks[y].head(3).items()),
              f"| pick next {nxt[picks[y]]:+.1%}, member mean {nxt.mean():+.1%}, rank {int(nxt.rank(ascending=False)[picks[y]])}")
    divs = {}
    if DIV_FILE.exists():
        for r in pd.read_csv(DIV_FILE, parse_dates=["ex_date"]).itertuples():
            divs.setdefault((r.symbol, r.ex_date), []).append(r.amount)
    sims = {"top1": simulate(px, fac, vw, {y: [picks[y]] for y in YEARS}, divs),
            "top1_price_only": simulate(px, fac, vw, {y: [picks[y]] for y in YEARS}, {}),
            "niftybees": simulate(px, fac, vw, {y: ["NIFTYBEES"] for y in YEARS}, {}, EQUITY_ETF_DELIVERY)}
    # BPCL beats MARUTI for 2015 if dividends are counted in the ranking (38.1% + 3.5% vs 38.8% + 0.8%)
    sims["top1_bpcl_2016"] = simulate(px, fac, vw, {y: ["BPCL" if y == 2016 else picks[y]] for y in YEARS}, divs)
    for n in (2, 3, 5, 10):
        sims[f"top{n}_price_only"] = simulate(px, fac, vw, {y: list(ranks[y].index[:n]) for y in YEARS}, {}, whole=False)
    sims["all50_price_only"] = simulate(px, fac, vw, {y: mem[y] for y in YEARS}, {}, whole=False)
    res = {k: stats(v) for k, v in sims.items()}
    for k, v in res.items():
        print(f"{k:18s} final {v['final']:>8,} cagr {v['cagr']:.1%} dd {v['max_dd']:.1%} sharpe {v['sharpe']:.2f} +m {v['pos_months']:.0%}",
              " ".join(f"{b:+.0%}" for b in v["years"].values()))
    e = sims["top1"]
    trough = (e / e.cummax()).idxmin()
    peak = e[:trough].idxmax()
    print(f"peak {peak.date()} {e[peak]:,.0f}, trough {trough.date()} {e[trough]:,.0f}, as of {e.index[-1].date()}")
    out = {"as_of": str(px.index[-1].date()), "picks": {str(y): {"symbol": picks[y], "prev_year": float(ranks[y].iloc[0])} for y in YEARS}, "results": res}
    (ROOT / "reports/yearly_winner.json").write_text(json.dumps(out, indent=1))
    pd.DataFrame({k: sims[k] for k in ("top1", "niftybees")}).round(2).to_csv(ROOT / "reports/yearly_winner_equity.csv", index_label="date")


if __name__ == "__main__":
    main()
