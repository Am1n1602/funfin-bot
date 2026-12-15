# funfin-bot

Research lab for a small (₹50k), cash-only NSE swing-trading bot on Zerodha Kite.
No F&O, no leverage, holds of at most 20 trading days. Backtests only: this repo
places no orders and holds no broker credentials.

## Layout

| Path | What |
|---|---|
| `funfin/data/bhavcopy.py` | Download + parse NSE CM bhavcopy (legacy and UDiFF formats), cached per day |
| `funfin/data/indices.py` | NSE daily index closes (`ind_close_all`) |
| `funfin/data/adjust.py` | Split/bonus adjustment from NSE's adjusted `prev_close`, with a price-jump fallback when NSE leaves it unadjusted (NIFTYBEES 1:10, Dec 2019) |
| `funfin/costs.py` | Zerodha charges (delivery, ETF delivery, intraday), Dec 2026 rates |
| `funfin/backtest.py` | Next-open fills, whole shares, cash only, slippage + charges on every fill |
| `funfin/metrics.py` | CAGR, Sharpe, drawdown, % positive months, losing streaks, pass criteria |
| `funfin/walkforward.py` | 3-year train / 1-year test walk-forward with a locked holdout (2025 on) |
| `funfin/strategies/trend_filter.py` | Baseline: NIFTYBEES above N-day SMA, else cash |
| `funfin/strategies/mean_reversion.py` | Milestone 2: RSI(2) / deep-dip buying in uptrends, point-in-time liquid universe |
| `scripts/run_baseline.py` | `sync` data, then `run` the milestone-1 report into `reports/` |
| `scripts/run_mean_reversion.py` | Milestone-2 walk-forward on stocks (`--universe stocks`) or index ETFs (`--universe etf`) |
| `reports/milestone2.md` | Milestone-2 summary: mean reversion fails the bar (costs exceed the edge) |

## Run

```bash
pip install -r requirements.txt
python -m pytest -q
python scripts/run_baseline.py sync --start 2012-01-01   # ~3,500 daily files, polite 0.35s pause
python scripts/run_baseline.py run                       # writes reports/baseline.{md,json}; fills at next-day VWAP
python scripts/run_baseline.py run --fill open --tag baseline_open_fills   # same with raw opening prints
python scripts/run_mean_reversion.py run                 # stocks, ~1.5 min after a one-off ~1 min load
python scripts/run_mean_reversion.py run --universe etf  # index ETFs
```

`nsearchives.nseindia.com` must be reachable. It answers 403 to GitHub-hosted runners,
so the `baseline-backtest` workflow only runs the tests on push; the sync + report job is
manual (`workflow_dispatch`) and needs a self-hosted runner. Otherwise run it locally and
commit `reports/`.
