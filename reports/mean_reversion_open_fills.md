# Milestone 2: short-term mean reversion on liquid NSE stocks

Out-of-sample 2015-01-01 to 2024-12-31, walk-forward (3-year train, 1-year test, best train Sharpe picks next year's params), ₹50,000 start, 0.10% slippage per side, fills at next day's open. Universe: top 100 EQ stocks by 6-month median turnover, rebuilt monthly from the full bhavcopy (includes stocks later delisted: 53 of 285 were gone by end-2024). Costs: Zerodha equity delivery. 2025 onward is locked as holdout and not loaded.

| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |
|---|---|---|---|---|---|---|---|
| Mean reversion (walk-forward OOS) | 2.2% | 0.22 | -37.1% | 45% | 4 | 223 | ₹62,191 |
| NIFTYBEES trend filter (milestone 1) | 8.4% | 0.88 | -19.0% | 48% | 5 | 37 | ₹111,572 |
| 2x costs and slippage | -1.5% | -0.02 | -47.0% | 40% | 4 | 223 | ₹42,909 |
| entries and exits 1 day late | 0.2% | 0.09 | -31.9% | 40% | 5 | 223 | ₹51,194 |
| no costs, no slippage (edge before costs) | 5.7% | 0.43 | -32.8% | 48% | 4 | 223 | ₹87,173 |
| fixed params {'rsi_entry': 10.0, 'exit_ma': 5, 'max_hold': 10, 'slots': 5, 'use_regime': False} | -24.4% | -1.53 | -94.1% | 32% | 13 | 1924 | ₹3,037 |
| fixed params, survivors-only universe (biased, for comparison) | -19.8% | -1.21 | -89.5% | 38% | 9 | 1999 | ₹5,484 |

## Pass criteria (walk-forward OOS)

- positive_months>=60%: FAIL
- losing_streak<=3m: FAIL
- max_dd<15%: FAIL
- sharpe>1: FAIL
- hold<=20d: pass
- trades>=100: pass
- cagr>benchmark: FAIL

## Calendar-year returns (OOS)

| Year | Return |
|---|---|
| 2015 | -1.2% |
| 2016 | 4.5% |
| 2017 | 4.0% |
| 2018 | -11.3% |
| 2019 | 10.2% |
| 2020 | -15.0% |
| 2021 | -17.4% |
| 2022 | 10.7% |
| 2023 | 11.7% |
| 2024 | 36.6% |

## Trades

223 closed trades (22/yr), average hold 6.0 sessions, win rate 61%, average trade 0.92% after costs (avg win 5.60%, avg loss -6.52%, worst -39.5%). Charges were ₹9,758 in total. Stale write-offs: 0.

## Chosen parameters per test year

| Train | Test | Params | Train Sharpe |
|---|---|---|---|
| 2012-01-01..2014-12-31 | 2015-01-01..2015-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.864 |
| 2013-01-01..2015-12-31 | 2016-01-01..2016-12-31 | {'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.829 |
| 2014-01-01..2016-12-31 | 2017-01-01..2017-12-31 | {'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.408 |
| 2015-01-01..2017-12-31 | 2018-01-01..2018-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 0.604 |
| 2016-01-01..2018-12-31 | 2019-01-01..2019-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 3, 'use_regime': False} | 0.449 |
| 2017-01-01..2019-12-31 | 2020-01-01..2020-12-31 | {'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 3, 'use_regime': False} | 0.579 |
| 2018-01-01..2020-12-31 | 2021-01-01..2021-12-31 | {'rsi_entry': 20.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 3, 'use_regime': True} | 0.684 |
| 2019-01-01..2021-12-31 | 2022-01-01..2022-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 0.995 |
| 2020-01-01..2022-12-31 | 2023-01-01..2023-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 1.114 |
| 2021-01-01..2023-12-31 | 2024-01-01..2024-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': False} | 1.231 |
