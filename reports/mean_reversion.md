# Milestone 2: short-term mean reversion on liquid NSE stocks

Out-of-sample 2015-01-01 to 2024-12-31, walk-forward (3-year train, 1-year test, best train Sharpe picks next year's params), ₹50,000 start, 0.10% slippage per side, fills at next day's VWAP. Universe: top 100 EQ stocks by 6-month median turnover, rebuilt monthly from the full bhavcopy (includes stocks later delisted: 51 of 285 were gone by end-2024). Costs: Zerodha equity delivery. 2025 onward is locked as holdout and not loaded.

| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |
|---|---|---|---|---|---|---|---|
| Mean reversion (walk-forward OOS) | 1.0% | 0.15 | -46.2% | 53% | 3 | 218 | ₹55,496 |
| NIFTYBEES trend filter (milestone 1) | 8.4% | 0.88 | -19.0% | 48% | 5 | 37 | ₹111,572 |
| 2x costs and slippage | -2.3% | -0.08 | -51.2% | 48% | 4 | 218 | ₹39,744 |
| entries and exits 1 day late | -3.0% | -0.15 | -51.0% | 49% | 4 | 218 | ₹37,003 |
| no costs, no slippage (edge before costs) | 4.1% | 0.36 | -44.0% | 57% | 3 | 218 | ₹74,939 |
| fixed params {'rsi_entry': 10.0, 'exit_ma': 5, 'max_hold': 10, 'slots': 5, 'use_regime': False} | -20.6% | -1.22 | -90.6% | 32% | 11 | 2084 | ₹4,991 |
| fixed params, survivors-only universe (biased, for comparison) | -21.9% | -1.35 | -92.2% | 33% | 13 | 2005 | ₹4,222 |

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
| 2016 | 1.0% |
| 2017 | 16.3% |
| 2018 | -13.8% |
| 2019 | 6.6% |
| 2020 | -31.4% |
| 2021 | 18.6% |
| 2022 | 3.9% |
| 2023 | 8.6% |
| 2024 | 25.5% |

## Trades

218 closed trades (22/yr), average hold 5.5 sessions, win rate 66%, average trade 0.76% after costs (avg win 4.63%, avg loss -6.63%, worst -71.8%). Charges were ₹8,545 in total. Stale write-offs: 0.

## Chosen parameters per test year

| Train | Test | Params | Train Sharpe |
|---|---|---|---|
| 2012-01-01..2014-12-31 | 2015-01-01..2015-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 3, 'use_regime': False} | 0.806 |
| 2013-01-01..2015-12-31 | 2016-01-01..2016-12-31 | {'rsi_entry': 20.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': False} | 0.726 |
| 2014-01-01..2016-12-31 | 2017-01-01..2017-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': False} | 0.376 |
| 2015-01-01..2017-12-31 | 2018-01-01..2018-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 10, 'slots': 5, 'use_regime': True} | 0.672 |
| 2016-01-01..2018-12-31 | 2019-01-01..2019-12-31 | {'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 0.966 |
| 2017-01-01..2019-12-31 | 2020-01-01..2020-12-31 | {'rsi_entry': 10.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': False} | 1.197 |
| 2018-01-01..2020-12-31 | 2021-01-01..2021-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': True} | 1.162 |
| 2019-01-01..2021-12-31 | 2022-01-01..2022-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 3, 'use_regime': True} | 1.135 |
| 2020-01-01..2022-12-31 | 2023-01-01..2023-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': True} | 1.22 |
| 2021-01-01..2023-12-31 | 2024-01-01..2024-12-31 | {'rsi_entry': 5.0, 'min_drop': 0.1, 'exit_ma': 5, 'slots': 5, 'use_regime': True} | 1.131 |
