# Milestone 2: short-term mean reversion on liquid NSE stocks

Out-of-sample 2015-01-01 to 2024-12-31, walk-forward (3-year train, 1-year test, best train Sharpe picks next year's params), ₹50,000 start, 0.10% slippage per side, fills at next day's VWAP. Universe: top 100 EQ stocks by 6-month median turnover, rebuilt monthly from the full bhavcopy (includes stocks later delisted: 53 of 285 were gone by end-2024). Costs: Zerodha equity delivery. 2025 onward is locked as holdout and not loaded.

| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |
|---|---|---|---|---|---|---|---|
| Mean reversion (walk-forward OOS) | 2.6% | 0.25 | -31.3% | 48% | 3 | 223 | ₹64,377 |
| NIFTYBEES trend filter (milestone 1) | 8.4% | 0.88 | -19.0% | 48% | 5 | 37 | ₹111,572 |
| 2x costs and slippage | -1.0% | 0.00 | -39.7% | 42% | 4 | 223 | ₹45,231 |
| entries and exits 1 day late | -1.8% | -0.07 | -37.4% | 44% | 3 | 223 | ₹41,529 |
| no costs, no slippage (edge before costs) | 6.0% | 0.47 | -30.9% | 54% | 3 | 223 | ₹89,232 |
| fixed params {'rsi_entry': 10.0, 'exit_ma': 5, 'max_hold': 10, 'slots': 5, 'use_regime': False} | -23.8% | -1.46 | -93.8% | 29% | 17 | 1985 | ₹3,304 |
| fixed params, survivors-only universe (biased, for comparison) | -22.7% | -1.44 | -93.0% | 33% | 13 | 1979 | ₹3,801 |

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
| 2015 | -10.8% |
| 2016 | -2.5% |
| 2017 | 13.2% |
| 2018 | -5.0% |
| 2019 | 5.2% |
| 2020 | -7.8% |
| 2021 | -1.5% |
| 2022 | 4.3% |
| 2023 | 11.9% |
| 2024 | 23.5% |

## Trades

223 closed trades (22/yr), average hold 6.0 sessions, win rate 61%, average trade 0.75% after costs (avg win 4.63%, avg loss -5.42%, worst -39.6%). Charges were ₹9,604 in total. Stale write-offs: 0.

## Chosen parameters per test year

| Train | Test | Params | Train Sharpe |
|---|---|---|---|
| 2012-01-01..2014-12-31 | 2015-01-01..2015-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 3, 'use_regime': False} | 0.784 |
| 2013-01-01..2015-12-31 | 2016-01-01..2016-12-31 | {'rsi_entry': 20.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': False} | 0.716 |
| 2014-01-01..2016-12-31 | 2017-01-01..2017-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 3, 'use_regime': False} | 0.337 |
| 2015-01-01..2017-12-31 | 2018-01-01..2018-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 0.672 |
| 2016-01-01..2018-12-31 | 2019-01-01..2019-12-31 | {'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.743 |
| 2017-01-01..2019-12-31 | 2020-01-01..2020-12-31 | {'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 3, 'use_regime': False} | 0.889 |
| 2018-01-01..2020-12-31 | 2021-01-01..2021-12-31 | {'rsi_entry': 20.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': True} | 1.01 |
| 2019-01-01..2021-12-31 | 2022-01-01..2022-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': True} | 1.149 |
| 2020-01-01..2022-12-31 | 2023-01-01..2023-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 1.206 |
| 2021-01-01..2023-12-31 | 2024-01-01..2024-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': False} | 1.151 |
