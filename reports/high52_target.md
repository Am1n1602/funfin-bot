# aman's 52-week-high rule: buy a new 52-week high, sell at +5% or after 21 days

Script: `scripts/run_high52_target.py`. Point-in-time Nifty 500 proxy (company shares only), 80/20
split (train 2013-01 to 2022-08, test 2022-08 to 2024-12), 2025-26 shown too. ₹50,000, 5 equal slots,
buy at next day's VWAP, a resting sell order at entry +5% that fills inside the day, otherwise sell
at VWAP on the 21st session. 0.1% slippage per side plus Zerodha delivery charges. When more
stocks signal than there are free slots, the strongest 6-month return goes first. No parameters
were tuned for the main rule.

| Version | Window | CAGR | Sharpe | Max DD | +months | Trades | Win rate | Hit +5% |
|---|---|---|---|---|---|---|---|---|
| **aman's rule: new 52w high, sell at +5% or day 21** | Train 2013-22 | -3.2% | 0.01 | -61.4% | 55% | 1084 | 74% | 73% |
|  | Test 2022-24 | -14.6% | -0.46 | -46.2% | 38% | 275 | 72% | 72% |
|  | 2025-26 | -13.5% | -0.46 | -39.9% | 54% | 209 | 71% | 69% |
| same, only buy when Nifty 500 > 200-day avg | Train 2013-22 | -7.0% | -0.19 | -67.4% | 44% | 867 | 73% | 71% |
|  | Test 2022-24 | -6.8% | -0.13 | -39.5% | 45% | 273 | 73% | 73% |
|  | 2025-26 | -2.4% | -0.05 | -20.6% | 38% | 147 | 75% | 72% |
| same + 5% stop loss | Train 2013-22 | -46.6% | -2.87 | -99.8% | 22% | 1623 | 52% | 56% |
|  | Test 2022-24 | -3.5% | -0.04 | -30.8% | 52% | 509 | 60% | 60% |
|  | 2025-26 | -13.4% | -0.58 | -35.8% | 42% | 376 | 59% | 58% |
| +10% target, 5% stop | Train 2013-22 | -9.6% | -0.33 | -77.6% | 46% | 1357 | 43% | 38% |
|  | Test 2022-24 | 7.5% | 0.42 | -25.6% | 52% | 358 | 47% | 42% |
|  | 2025-26 | -0.0% | 0.12 | -24.9% | 58% | 268 | 47% | 41% |
| +10% target, 5% stop, market filter | Train 2013-22 | -14.3% | -0.68 | -79.7% | 34% | 1107 | 42% | 38% |
|  | Test 2022-24 | 3.5% | 0.27 | -22.8% | 48% | 338 | 46% | 41% |
|  | 2025-26 | -4.0% | -0.16 | -22.2% | 33% | 170 | 43% | 39% |
| Nifty 500 buy-and-hold | Train 2013-22 | 12.6% | 0.80 | -38.3% | 61% | - | - | - |
| Nifty 500 buy-and-hold | Test 2022-24 | 18.4% | 1.01 | -16.3% | 69% | - | - | - |
| Nifty 500 buy-and-hold | 2025-26 | 3.9% | 0.34 | -14.8% | 50% | - | - | - |

**It fails everywhere, with or without a market filter.** About 72% of trades do hit +5%, usually
within a week. But the ~28% that don't are held for 21 days and lose about 13% on
average (worst -66%). So roughly three wins of ~+4.6% are wiped out by one loss of ~-13%, and costs
(~0.4% per round trip on a ₹10k ticket) push the average trade below zero. That is the classic shape
of a small fixed target with no stop.

Adding a 5% stop makes it worse: 52-week-high stocks are volatile, so the stop gets hit by normal
swings (and often gaps through it). A 10% target with a 5% stop still loses about 10% a year before 2022
and slightly positive in the 2022-24 test, but nowhere near the bar. The four extra versions were
checks of nearby ideas, not tuning; none was picked.

Data fixes found while building this (they apply to all of milestone 3, which was re-run):
ETFs (ISIN INF..., e.g. LIQUIDBEES, GOLDBEES, which are always at 52-week highs) had slipped into the
universe, and stocks moved to NSE's BE (trade-for-trade) series showed a fake gap that the backtest
wrote off at -25%. The loader now keeps company shares only and merges EQ with BE.
