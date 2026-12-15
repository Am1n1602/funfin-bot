# Baseline: NIFTYBEES trend filter (milestone 1)

Out-of-sample 2015-01-01 to 2024-12-31, walk-forward (3-year train, 1-year test), ₹50,000 start, Zerodha ETF delivery costs, 0.05% slippage per side, fills at next day's VWAP. 2025 onward is locked as holdout.

| Strategy | CAGR | Sharpe | Max DD | Positive months | Worst losing streak (m) | Trades | Final |
|---|---|---|---|---|---|---|---|
| Trend filter (OOS) | 8.4% | 0.88 | -19.0% | 48% | 5 | 37 | ₹111,572 |
| Buy and hold NIFTYBEES | 12.3% | 0.86 | -35.4% | 59% | 4 | 0 | ₹159,220 |
| Trend filter, 2x costs | 7.8% | 0.82 | -20.2% | 48% | 5 | 37 | ₹105,604 |
| Trend filter, entries 1 day late | 8.0% | 0.82 | -24.7% | 48% | 3 | 37 | ₹108,091 |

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
| 2012-01-01..2014-12-31 | 2015-01-01..2015-12-31 | {'sma': 100, 'band': 0.0} | 1.156 |
| 2013-01-01..2015-12-31 | 2016-01-01..2016-12-31 | {'sma': 150, 'band': 0.01} | 0.548 |
| 2014-01-01..2016-12-31 | 2017-01-01..2017-12-31 | {'sma': 150, 'band': 0.01} | 0.858 |
| 2015-01-01..2017-12-31 | 2018-01-01..2018-12-31 | {'sma': 50, 'band': 0.01} | 0.928 |
| 2016-01-01..2018-12-31 | 2019-01-01..2019-12-31 | {'sma': 50, 'band': 0.02} | 1.609 |
| 2017-01-01..2019-12-31 | 2020-01-01..2020-12-31 | {'sma': 50, 'band': 0.02} | 1.237 |
| 2018-01-01..2020-12-31 | 2021-01-01..2021-12-31 | {'sma': 50, 'band': 0.0} | 1.469 |
| 2019-01-01..2021-12-31 | 2022-01-01..2022-12-31 | {'sma': 50, 'band': 0.01} | 1.706 |
| 2020-01-01..2022-12-31 | 2023-01-01..2023-12-31 | {'sma': 50, 'band': 0.01} | 1.433 |
| 2021-01-01..2023-12-31 | 2024-01-01..2024-12-31 | {'sma': 150, 'band': 0.0} | 1.246 |

Data: 2012-01-02 to 2026-12-15 (3688 days). Corporate actions applied: {'JUNIORBEES': [{'date': '2012-03-05', 'ratio': 0.9889673860447111}, {'date': '2012-04-30', 'ratio': 0.9865646758850641}, {'date': '2020-02-03', 'ratio': 0.9716254285035468}, {'date': '2020-11-17', 'ratio': 1.0130172470325922}, {'date': '2026-02-02', 'ratio': 0.9842655665355463}], 'NIFTYBEES': [{'date': '2019-12-19', 'ratio': 0.1}, {'date': '2020-02-03', 'ratio': 0.9806558150507194}, {'date': '2026-02-02', 'ratio': 0.9849335611899697}]}.
