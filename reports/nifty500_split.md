# Mean reversion on Nifty 500, 80/20 train/test split

Train on the first 80% of 2013-2024 trading days, pick the best-Sharpe parameters, run them once on the last 20%. ₹50,000, Zerodha delivery costs, 0.10% slippage per side, next-day VWAP fills. The 2025-26 holdout stays locked.

| Run | Period | CAGR | Sharpe | Max DD | Positive months | Trades | Avg trade (net) |
|---|---|---|---|---|---|---|---|
| Nifty 500 proxy, point in time (top 500 by turnover): train (in-sample) | 2013-01-08..2022-08-04 | 5.4% | 0.36 | -46.5% | 62% | 861 | 0.43% |
| **Nifty 500 proxy, point in time (top 500 by turnover): test (out of sample)** | 2022-08-05..2024-12-31 | 6.6% | 0.49 | -21.3% | 62% | 218 | 0.42% |
| Nifty 500 proxy, point in time (top 500 by turnover): test, before costs | 2022-08-05..2024-12-31 | 18.1% | 1.16 | -18.8% | 76% | 218 | 1.00% |
| Nifty 500 proxy, point in time (top 500 by turnover): test, 2x costs | 2022-08-05..2024-12-31 | -4.2% | -0.20 | -23.9% | 48% | 218 | -0.20% |
| Nifty 500 proxy, point in time (top 500 by turnover): test, classic RSI(2)<10 untuned | 2022-08-05..2024-12-31 | 7.1% | 0.45 | -23.8% | 52% | 744 | 0.15% |
| Nifty 500 proxy, point in time (top 500 by turnover): yearly walk-forward 2015-24 | 2015-01-01..2024-12-31 | -13.8% | -0.54 | -78.7% | 47% | 1126 | -0.45% |
| Today's Nifty 500 list (look-ahead biased): train (in-sample) | 2013-01-08..2022-08-04 | 25.3% | 1.18 | -38.9% | 67% | 1988 | 0.61% |
| **Today's Nifty 500 list (look-ahead biased): test (out of sample)** | 2022-08-05..2024-12-31 | 18.4% | 1.05 | -20.1% | 66% | 465 | 0.48% |
| Today's Nifty 500 list (look-ahead biased): test, before costs | 2022-08-05..2024-12-31 | 46.3% | 2.24 | -14.2% | 76% | 465 | 1.05% |
| Today's Nifty 500 list (look-ahead biased): test, 2x costs | 2022-08-05..2024-12-31 | -6.5% | -0.29 | -27.9% | 52% | 465 | -0.19% |
| Today's Nifty 500 list (look-ahead biased): test, classic RSI(2)<10 untuned | 2022-08-05..2024-12-31 | 4.8% | 0.34 | -19.4% | 52% | 738 | 0.12% |
| Today's Nifty 500 list (look-ahead biased): yearly walk-forward 2015-24 | 2015-01-01..2024-12-31 | 13.0% | 0.68 | -42.6% | 59% | 1260 | 0.42% |

## Nifty 500 proxy, point in time (top 500 by turnover)

1379 stocks were ever in the universe. Train 2013-01-08..2022-08-04, test 2022-08-05..2024-12-31. Chosen params: `{'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': False}` (train Sharpe 0.364).

Top 5 on train: `{'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': False}` 0.364; `{'rsi_entry': 10.0, 'min_drop': 0.0, 'exit_ma': 5, 'slots': 3, 'use_regime': False}` 0.321; `{'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': True}` 0.271; `{'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': False}` 0.251; `{'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False}` 0.248

Test pass criteria: positive_months>=60% pass, losing_streak<=3m pass, max_dd<15% FAIL, sharpe>1 FAIL, hold<=20d pass, trades>=100 pass

## Today's Nifty 500 list (look-ahead biased)

467 stocks were ever in the universe. Train 2013-01-08..2022-08-04, test 2022-08-05..2024-12-31. Chosen params: `{'rsi_entry': 20.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 5, 'use_regime': False}` (train Sharpe 1.183).

Top 5 on train: `{'rsi_entry': 20.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 5, 'use_regime': False}` 1.183; `{'rsi_entry': 20.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` 1.178; `{'rsi_entry': 10.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 5, 'use_regime': False}` 1.086; `{'rsi_entry': 10.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` 1.064; `{'rsi_entry': 5.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` 1.051

Test pass criteria: positive_months>=60% pass, losing_streak<=3m pass, max_dd<15% FAIL, sharpe>1 pass, hold<=20d pass, trades>=100 pass
## Context: the indexes over the same windows (price only, no costs)

| Index | Train 2013-01-08..2022-08-04 | Test 2022-08-05..2024-12-31 |
|---|---|---|
| Nifty 500 | 12.7%/yr, Sharpe 0.79, DD -38.3% | 18.4%/yr, Sharpe 0.84, DD -16.3%, 69% positive months |
| Nifty 50 | 12.4%/yr, Sharpe 0.76, DD -38.4% | 13.6%/yr, Sharpe 0.81, DD -12.7% |

## Reading it

Loader fix (16 Dec 2026, from PR 3): ETFs/funds (ISIN INF...) are no longer in the stock universe, and
stocks moved from EQ to the BE surveillance series keep their price history instead of being written
off at -25%.

- On the honest point-in-time universe the strategy made 6.6%/yr in the test window, far below holding
  the Nifty 500 index (18.4%), with a deeper drawdown (-21% vs -16%). Before the fix it read 18.1%; the
  train window then picked different settings (deep-dip filter, 5 slots instead of RSI<20, 3 slots).
- Today's Nifty 500 list looks like it matches the index (18.4%/yr, Sharpe 1.05) but it only holds
  companies that later succeeded; its 25%/yr in-sample is the size of that survivorship bias.
- Yearly walk-forward 2015-24 on the point-in-time universe: -13.8%/yr.
- The edge before costs is ~1% per trade in the test window, but 2x costs make both versions negative.
  The ~0.6% round-trip delivery cost is still the deciding factor.
