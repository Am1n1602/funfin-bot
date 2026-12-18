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


## Follow-up (18 Dec 2026): +5% target, -3% stop loss, or 21 days

Same setup; both exits are resting orders that fill inside the day (`--sl 0.03`). A day that
touches both the stop and the target is counted as a stop (we can't see which came first in daily
data); the optimistic row assumes the target instead, as an upper bound.

| Version | Window | CAGR | Sharpe | Max DD | Trades | Hit +5% | Stopped | Avg stop loss |
|---|---|---|---|---|---|---|---|---|
| **+5% target, -3% stop, 21 days** | Train 2013-22 | -47.9% | -3.61 | -99.8% | 1300 | 34% | 66% | -5.8% |
|  | Test 2022-24 | -56.7% | -4.74 | -86.7% | 882 | 33% | 67% | -4.0% |
|  | 2025-26 | -42.3% | -3.32 | -66.6% | 598 | 34% | 66% | -3.9% |
| same, only buy when Nifty 500 > 200-day avg | Train 2013-22 | -47.4% | -3.77 | -99.8% | 1247 | 34% | 65% | -5.6% |
|  | Test 2022-24 | -54.5% | -4.58 | -85.0% | 846 | 33% | 67% | -4.0% |
|  | 2025-26 | -21.7% | -1.97 | -42.7% | 364 | 35% | 65% | -3.6% |
| same, optimistic: target assumed first on days that touch both | Train 2013-22 | -47.2% | -3.66 | -99.8% | 1500 | 37% | 63% | -5.4% |
|  | Test 2022-24 | -47.6% | -3.68 | -79.2% | 906 | 36% | 64% | -3.9% |
|  | 2025-26 | -40.8% | -3.21 | -64.8% | 596 | 34% | 65% | -3.9% |

**It fails badly, worse than without the stop.** Two in three trades hit the -3% stop before the
+5% target. A stock that just made a 52-week high typically moves 3-4% a day, so a 3% stop is
inside its normal noise. Stops also fill below -3% (average -4% to -6% after slippage and gaps). Even
before any costs the average trade loses 0.2-0.5%, so this is not a cost problem: the price path
after a 52-week high doesn't favour +5% over -3%. Costs then add 0.6% per trade, and the account
shrinks until fixed DP charges on tiny orders finish it off (the -99.8% training drawdown).


## Follow-up (18 Dec 2026): +5% target, -5% stop loss, or 21 days

| Version | Window | CAGR | Sharpe | Max DD | Trades | Hit +5% | Stopped | Avg stop loss |
|---|---|---|---|---|---|---|---|---|
| **+5% target, -5% stop, 21 days** | Train 2013-22 | -47.7% | -3.58 | -99.8% | 1139 | 45% | 54% | -7.5% |
|  | Test 2022-24 | -31.5% | -1.79 | -60.2% | 679 | 49% | 51% | -5.8% |
|  | 2025-26 | -20.8% | -1.19 | -41.0% | 461 | 49% | 50% | -5.7% |
| same, optimistic: target assumed first on days that touch both | Train 2013-22 | -47.3% | -3.48 | -99.8% | 1237 | 46% | 52% | -7.5% |
|  | Test 2022-24 | -25.3% | -1.38 | -51.1% | 682 | 50% | 49% | -5.8% |
|  | 2025-26 | -20.0% | -1.12 | -39.5% | 462 | 49% | 50% | -5.7% |

**Fails too.** It's now roughly a coin flip (about half hit +5%, half hit -5%), but stops fill
worse than -5% (average -5.7% to -7.5%, because of gap-downs), and costs take ~0.5% per trade.
Before costs the average trade is -0.1% to -0.5%: buying a fresh 52-week high has no short-term
edge in these data, so no choice of symmetric target/stop around it makes money.
