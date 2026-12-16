# Milestone 2: short-term mean reversion on liquid NSE stocks

Out-of-sample 2015-01-01 to 2024-12-31, walk-forward (3-year train, 1-year test, best train Sharpe picks next year's params), ₹50,000 start, 0.10% slippage per side, fills at next day's open. Universe: top 100 EQ stocks by 6-month median turnover, rebuilt monthly from the full bhavcopy (includes stocks later delisted: 51 of 285 were gone by end-2024). Costs: Zerodha equity delivery. 2025 onward is locked as holdout and not loaded.

| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |
|---|---|---|---|---|---|---|---|
| Mean reversion (walk-forward OOS) | 4.2% | 0.36 | -33.0% | 51% | 3 | 221 | ₹75,484 |
| NIFTYBEES trend filter (milestone 1) | 8.4% | 0.88 | -19.0% | 48% | 5 | 37 | ₹111,572 |
| 2x costs and slippage | 0.6% | 0.12 | -42.1% | 46% | 3 | 221 | ₹53,068 |
| entries and exits 1 day late | 2.2% | 0.23 | -31.9% | 42% | 3 | 221 | ₹62,058 |
| no costs, no slippage (edge before costs) | 7.7% | 0.58 | -27.3% | 53% | 3 | 221 | ₹104,560 |
| fixed params {'rsi_entry': 10.0, 'exit_ma': 5, 'max_hold': 10, 'slots': 5, 'use_regime': False} | -21.9% | -1.31 | -91.8% | 36% | 12 | 2014 | ₹4,226 |
| fixed params, survivors-only universe (biased, for comparison) | -19.8% | -1.18 | -89.6% | 38% | 9 | 2012 | ₹5,495 |

## Pass criteria (walk-forward OOS)

- positive_months>=60%: FAIL
- losing_streak<=3m: pass
- max_dd<15%: FAIL
- sharpe>1: FAIL
- hold<=20d: pass
- trades>=100: pass
- cagr>benchmark: FAIL

## Calendar-year returns (OOS)

| Year | Return |
|---|---|
| 2015 | -1.2% |
| 2016 | -2.8% |
| 2017 | 4.0% |
| 2018 | -19.1% |
| 2019 | 12.4% |
| 2020 | -16.8% |
| 2021 | 13.3% |
| 2022 | 11.2% |
| 2023 | 11.7% |
| 2024 | 41.9% |

## Trades

221 closed trades (22/yr), average hold 4.9 sessions, win rate 66%, average trade 1.10% after costs (avg win 5.22%, avg loss -6.76%, worst -70.6%). Charges were ₹9,371 in total. Stale write-offs: 0.

## Chosen parameters per test year

| Train | Test | Params | Train Sharpe |
|---|---|---|---|
| 2012-01-01..2014-12-31 | 2015-01-01..2015-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.87 |
| 2013-01-01..2015-12-31 | 2016-01-01..2016-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': False} | 0.832 |
| 2014-01-01..2016-12-31 | 2017-01-01..2017-12-31 | {'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.352 |
| 2015-01-01..2017-12-31 | 2018-01-01..2018-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 0.605 |
| 2016-01-01..2018-12-31 | 2019-01-01..2019-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.603 |
| 2017-01-01..2019-12-31 | 2020-01-01..2020-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.951 |
| 2018-01-01..2020-12-31 | 2021-01-01..2021-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': True} | 0.742 |
| 2019-01-01..2021-12-31 | 2022-01-01..2022-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 0.998 |
| 2020-01-01..2022-12-31 | 2023-01-01..2023-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 1.099 |
| 2021-01-01..2023-12-31 | 2024-01-01..2024-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': False} | 1.263 |
