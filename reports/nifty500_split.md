# Mean reversion on Nifty 500, 80/20 train/test split

Train on the first 80% of 2013-2024 trading days, pick the best-Sharpe parameters, run them once on the last 20%. ₹50,000, Zerodha delivery costs, 0.10% slippage per side, next-day VWAP fills. The 2025-26 holdout stays locked.

| Run | Period | CAGR | Sharpe | Max DD | Positive months | Trades | Avg trade (net) |
|---|---|---|---|---|---|---|---|
| Nifty 500 proxy, point in time (top 500 by turnover): train (in-sample) | 2013-01-08..2022-08-04 | 8.0% | 0.42 | -48.6% | 54% | 1164 | 0.32% |
| **Nifty 500 proxy, point in time (top 500 by turnover): test (out of sample)** | 2022-08-05..2024-12-31 | 18.1% | 0.86 | -29.1% | 66% | 282 | 0.54% |
| Nifty 500 proxy, point in time (top 500 by turnover): test, before costs | 2022-08-05..2024-12-31 | 43.9% | 1.77 | -23.9% | 66% | 282 | 1.05% |
| Nifty 500 proxy, point in time (top 500 by turnover): test, 2x costs | 2022-08-05..2024-12-31 | -4.7% | -0.10 | -37.0% | 59% | 282 | -0.02% |
| Nifty 500 proxy, point in time (top 500 by turnover): test, classic RSI(2)<10 untuned | 2022-08-05..2024-12-31 | 8.7% | 0.55 | -22.0% | 59% | 744 | 0.17% |
| Nifty 500 proxy, point in time (top 500 by turnover): yearly walk-forward 2015-24 | 2015-01-01..2024-12-31 | -7.6% | -0.23 | -63.9% | 49% | 1011 | -0.10% |
| Today's Nifty 500 list (look-ahead biased): train (in-sample) | 2013-01-08..2022-08-04 | 24.1% | 1.14 | -41.8% | 63% | 1990 | 0.59% |
| **Today's Nifty 500 list (look-ahead biased): test (out of sample)** | 2022-08-05..2024-12-31 | 17.7% | 1.03 | -22.4% | 59% | 471 | 0.45% |
| Today's Nifty 500 list (look-ahead biased): test, before costs | 2022-08-05..2024-12-31 | 44.8% | 2.23 | -15.4% | 69% | 471 | 1.02% |
| Today's Nifty 500 list (look-ahead biased): test, 2x costs | 2022-08-05..2024-12-31 | -7.2% | -0.35 | -30.0% | 48% | 471 | -0.21% |
| Today's Nifty 500 list (look-ahead biased): test, classic RSI(2)<10 untuned | 2022-08-05..2024-12-31 | 2.4% | 0.22 | -19.4% | 52% | 733 | 0.07% |
| Today's Nifty 500 list (look-ahead biased): yearly walk-forward 2015-24 | 2015-01-01..2024-12-31 | 10.2% | 0.60 | -51.3% | 57% | 1310 | 0.43% |

## Nifty 500 proxy, point in time (top 500 by turnover)

1376 stocks were ever in the universe. Train 2013-01-08..2022-08-04, test 2022-08-05..2024-12-31. Chosen params: `{'rsi_entry': 20.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` (train Sharpe 0.42).

Top 5 on train: `{'rsi_entry': 20.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` 0.42; `{'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': True}` 0.384; `{'rsi_entry': 5.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` 0.374; `{'rsi_entry': 10.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` 0.359; `{'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': True}` 0.349

Test pass criteria: positive_months>=60% pass, losing_streak<=3m FAIL, max_dd<15% FAIL, sharpe>1 FAIL, hold<=20d pass, trades>=100 pass

## Today's Nifty 500 list (look-ahead biased)

467 stocks were ever in the universe. Train 2013-01-08..2022-08-04, test 2022-08-05..2024-12-31. Chosen params: `{'rsi_entry': 20.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 5, 'use_regime': False}` (train Sharpe 1.143).

Top 5 on train: `{'rsi_entry': 20.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 5, 'use_regime': False}` 1.143; `{'rsi_entry': 20.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` 1.129; `{'rsi_entry': 10.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 3, 'use_regime': False}` 1.01; `{'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': False}` 0.98; `{'rsi_entry': 10.0, 'min_drop': 0.0, 'exit_ma': 10, 'slots': 5, 'use_regime': False}` 0.946

Test pass criteria: positive_months>=60% FAIL, losing_streak<=3m pass, max_dd<15% FAIL, sharpe>1 pass, hold<=20d pass, trades>=100 pass
## Context: the indexes over the same windows (price only, no costs)

| Index | Train 2013-01-08..2022-08-04 | Test 2022-08-05..2024-12-31 |
|---|---|---|
| Nifty 500 | 12.7%/yr, Sharpe 0.79, DD -38.3% | 18.4%/yr, Sharpe 0.84, DD -16.3%, 69% positive months |
| Nifty 50 | 12.4%/yr, Sharpe 0.76, DD -38.4% | 13.6%/yr, Sharpe 0.81, DD -12.7% |

## Reading it

- The 20% test window (Aug 2022 to Dec 2024) was a strong bull market for mid and small caps. The strategy's
  ~18%/yr there matches simply holding the Nifty 500 index (18.4%) but with a deeper drawdown (-29% / -22% vs -16%).
- On the train 80% the point-in-time version made 8%/yr with a -49% drawdown, below the index.
- Yearly walk-forward over 2015-24 on the point-in-time universe lost 7.6%/yr, so the good test window is
  not representative.
- The edge before costs is real (~1% per trade in the test window) but 2x costs wipe it out: the
  0.6% round-trip delivery cost is still the deciding factor.
- Today's Nifty 500 list looks better in-sample (24%/yr) because it only holds companies that later
  succeeded. That gap is the size of the survivorship bias; the point-in-time numbers are the honest ones.
