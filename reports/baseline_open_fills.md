# Baseline: NIFTYBEES trend filter (milestone 1)

Out-of-sample 2015-01-01 to 2024-12-31, walk-forward (3-year train, 1-year test), ₹50,000 start, Zerodha ETF delivery costs, 0.05% slippage per side, fills at next day's open. 2025 onward is locked as holdout.

| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |
|---|---|---|---|---|---|---|---|
| Trend filter (OOS) | 7.3% | 0.58 | -37.6% | 48% | 4 | 45 | ₹101,377 |
| Buy and hold NIFTYBEES | 12.4% | 0.87 | -35.4% | 59% | 4 | 0 | ₹160,984 |
| Trend filter, 2x costs | 6.6% | 0.53 | -38.1% | 48% | 4 | 45 | ₹94,785 |
| Trend filter, entries 1 day late | 18.0% | 1.12 | -16.3% | 55% | 3 | 45 | ₹261,369 |

## Pass criteria (trend filter, out of sample)

- positive_months>=60%: FAIL
- losing_streak<=3m: FAIL
- max_dd<15%: FAIL
- sharpe>1: FAIL
- hold<=20d: FAIL
- trades>=100: FAIL
- cagr>benchmark: FAIL

## Chosen parameters per test year

| Train | Test | Params | Train Sharpe |
|---|---|---|---|
| 2012-01-01..2014-12-31 | 2015-01-01..2015-12-31 | {'sma': 150, 'band': 0.0} | 1.148 |
| 2013-01-01..2015-12-31 | 2016-01-01..2016-12-31 | {'sma': 150, 'band': 0.01} | 0.607 |
| 2014-01-01..2016-12-31 | 2017-01-01..2017-12-31 | {'sma': 50, 'band': 0.01} | 0.962 |
| 2015-01-01..2017-12-31 | 2018-01-01..2018-12-31 | {'sma': 100, 'band': 0.0} | 1.159 |
| 2016-01-01..2018-12-31 | 2019-01-01..2019-12-31 | {'sma': 50, 'band': 0.02} | 1.636 |
| 2017-01-01..2019-12-31 | 2020-01-01..2020-12-31 | {'sma': 50, 'band': 0.0} | 1.57 |
| 2018-01-01..2020-12-31 | 2021-01-01..2021-12-31 | {'sma': 50, 'band': 0.0} | 1.843 |
| 2019-01-01..2021-12-31 | 2022-01-01..2022-12-31 | {'sma': 50, 'band': 0.01} | 2.006 |
| 2020-01-01..2022-12-31 | 2023-01-01..2023-12-31 | {'sma': 50, 'band': 0.01} | 1.782 |
| 2021-01-01..2023-12-31 | 2024-01-01..2024-12-31 | {'sma': 50, 'band': 0.01} | 1.456 |

Data: 2012-01-02 to 2026-12-15 (3688 days). Corporate actions applied: {'JUNIORBEES': [{'date': '2012-03-05', 'ratio': 0.9889673860447111}, {'date': '2012-04-30', 'ratio': 0.9865646758850641}, {'date': '2020-02-03', 'ratio': 0.9716254285035468}, {'date': '2020-11-17', 'ratio': 1.0130172470325922}, {'date': '2026-02-02', 'ratio': 0.9842655665355463}], 'NIFTYBEES': [{'date': '2019-12-19', 'ratio': 0.1}, {'date': '2020-02-03', 'ratio': 0.9806558150507194}, {'date': '2026-02-02', 'ratio': 0.9849335611899697}]}.
