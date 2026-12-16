# Milestone 2b: short-term mean reversion on index ETFs

Out-of-sample 2015-01-01 to 2024-12-31, walk-forward (3-year train, 1-year test, best train Sharpe picks next year's params), ₹50,000 start, 0.05% slippage per side, fills at next day's VWAP. Universe: NIFTYBEES, BANKBEES, JUNIORBEES. Costs: Zerodha ETF delivery. 2025 onward is locked as holdout and not loaded.

| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |
|---|---|---|---|---|---|---|---|
| Mean reversion (walk-forward OOS) | 1.2% | 0.24 | -16.9% | 41% | 4 | 165 | ₹56,172 |
| NIFTYBEES trend filter (milestone 1) | 8.4% | 0.88 | -19.0% | 48% | 5 | 37 | ₹111,572 |
| 2x costs and slippage | -0.7% | -0.10 | -23.0% | 32% | 6 | 165 | ₹46,551 |
| entries and exits 1 day late | 2.3% | 0.42 | -17.2% | 42% | 4 | 165 | ₹62,948 |
| no costs, no slippage (edge before costs) | 3.0% | 0.57 | -12.7% | 48% | 3 | 165 | ₹67,249 |
| fixed params {'rsi_entry': 10.0, 'exit_ma': 5, 'max_hold': 10, 'slots': 1, 'use_regime': False} | 0.3% | 0.08 | -22.1% | 45% | 4 | 131 | ₹51,661 |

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
| 2015 | 0.4% |
| 2016 | 1.1% |
| 2017 | 2.0% |
| 2018 | -5.1% |
| 2019 | -5.4% |
| 2020 | 8.3% |
| 2021 | 9.8% |
| 2022 | 1.8% |
| 2023 | 0.1% |
| 2024 | -0.2% |

## Trades

165 closed trades (17/yr), average hold 3.4 sessions, win rate 58%, average trade 0.09% after costs (avg win 1.05%, avg loss -1.21%, worst -7.2%). Charges were ₹3,817 in total. Stale write-offs: 0.

## Chosen parameters per test year

| Train | Test | Params | Train Sharpe |
|---|---|---|---|
| 2012-01-01..2014-12-31 | 2015-01-01..2015-12-31 | {'rsi_entry': 5.0, 'exit_ma': 5, 'slots': 2, 'use_regime': False, 'cooldown': 0} | 1.422 |
| 2013-01-01..2015-12-31 | 2016-01-01..2016-12-31 | {'rsi_entry': 5.0, 'exit_ma': 5, 'slots': 2, 'use_regime': False, 'cooldown': 0} | 1.169 |
| 2014-01-01..2016-12-31 | 2017-01-01..2017-12-31 | {'rsi_entry': 5.0, 'exit_ma': 3, 'slots': 2, 'use_regime': False, 'cooldown': 0} | 1.052 |
| 2015-01-01..2017-12-31 | 2018-01-01..2018-12-31 | {'rsi_entry': 10.0, 'exit_ma': 5, 'slots': 2, 'use_regime': True, 'cooldown': 0} | 1.052 |
| 2016-01-01..2018-12-31 | 2019-01-01..2019-12-31 | {'rsi_entry': 20.0, 'exit_ma': 5, 'slots': 2, 'use_regime': False, 'cooldown': 0} | 0.507 |
| 2017-01-01..2019-12-31 | 2020-01-01..2020-12-31 | {'rsi_entry': 20.0, 'exit_ma': 5, 'slots': 1, 'use_regime': False, 'cooldown': 0} | 0.227 |
| 2018-01-01..2020-12-31 | 2021-01-01..2021-12-31 | {'rsi_entry': 10.0, 'exit_ma': 3, 'slots': 2, 'use_regime': True, 'cooldown': 0} | 0.368 |
| 2019-01-01..2021-12-31 | 2022-01-01..2022-12-31 | {'rsi_entry': 5.0, 'exit_ma': 3, 'slots': 1, 'use_regime': True, 'cooldown': 0} | 1.125 |
| 2020-01-01..2022-12-31 | 2023-01-01..2023-12-31 | {'rsi_entry': 5.0, 'exit_ma': 3, 'slots': 1, 'use_regime': True, 'cooldown': 0} | 1.35 |
| 2021-01-01..2023-12-31 | 2024-01-01..2024-12-31 | {'rsi_entry': 5.0, 'exit_ma': 3, 'slots': 1, 'use_regime': True, 'cooldown': 0} | 1.124 |
