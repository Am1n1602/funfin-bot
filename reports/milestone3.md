# Milestone 3: momentum and newer strategies on Nifty 500 (80/20 split)

Full table: [`reports/nifty500/summary.md`](nifty500/summary.md). Per-strategy JSON (every grid
point's train and test numbers), test trades and equity curves are next to it.

> **Correction, 16 Dec 2026 (data fix, everything below the line is the original 15 Dec text).**
> Two loader bugs were found while testing aman's 52-week-high rule: ETFs (LIQUIDBEES, GOLDBEES,
> CPSEETF...) were in the universe, and stocks moved to NSE's BE (trade-for-trade) series for a
> few weeks showed a fake gap that the backtest wrote off at -25%. Momentum strategies pick such
> stocks often, so their results were understated. After the fix (`reports/nifty500/summary.md`,
> same picks procedure, same 84 trials):
>
> | Strategy | Train CAGR / Sharpe / DD / +months | Test CAGR / Sharpe / DD / +months | Bar on test |
> |---|---|---|---|
> | lowvol_momentum | 23.3% / 1.14 / -30.3% / 53% | 49.6% / 2.38 / -11.8% / 83% | pass |
> | lowvol_high52 | 21.2% / 1.06 / -36.8% / 55% | 48.5% / 2.35 / -11.9% / 83% | pass |
> | residual_momentum | 34.4% / 1.20 / -41.0% / 60% | 37.0% / 1.45 / -19.2% / 66% | no (DD) |
> | momentum | 34.8% / 1.15 / -55.6% / 62% | 31.3% / 1.13 / -23.7% / 62% | no (DD) |
> | breakout | 11.7% / 0.56 / -50.3% / 48% | 36.6% / 1.17 / -19.9% / 66% | no |
> | Nifty 500 B&H | 12.6% / 0.80 / -38.3% / 61% | 18.4% / 1.01 / -16.3% / 69% | - |
>
> Every pass still fails the bar in training (drawdowns of -30% or worse). The round-4 guarded
> version (breadth filter, picked on the old data, not re-picked) re-run on fixed data: train
> 19.4% / 1.11 / -28.6% / 78%, test 16.3% / 0.97 / -13.9% / 69%, **2025-26 holdout 6.8% / Sharpe
> 0.79 / DD -7.0% / 71% positive months** (Nifty 500: 3.9% / 0.34 / -14.8%). It beats the index
> on the holdout with half the drawdown, but misses Sharpe > 1, so it still fails the bar. This
> holdout run is a bug-fix re-run of an already-spent holdout, not a fresh test.
>
> Caveat: some picks are BE-series stocks (surveillance, 2-5% price bands, no intraday). Exits
> there can get stuck at a band; the backtest assumes the next day's VWAP fills.

---

## Setup

- Universe: point-in-time Nifty 500 proxy. NSE does not publish historical constituents and the
  bhavcopy has no share counts, so each month we take the top 500 EQ stocks by 6-month median
  traded value (min ₹20, at least a year listed), delisted names included. On the latest (Dec 2026) data it
  matches 385 of today's 500 official members.
- Split: evaluation 2013-01-01 to 2024-12-31, train first 80% (to 2022-08-03), test the last 20%
  (2022-08-04 to 2024-12-31). 2025-26 stays an untouched holdout. Same windows as the
  mean-reversion re-run.
- ₹50,000, 5 equal slots (~₹10k tickets), every holding exits within 20 sessions, a stock that
  exits can't come back for 20 sessions, next-day VWAP fills, 0.1% slippage per side, Zerodha
  delivery charges (≈0.38% round trip on ₹10k incl. DP) on top.
- Parameters picked on train Sharpe only; the pick is run once on test.

## Result

Only `lowvol_high52` clears the bar on the test window (40.0%/yr, Sharpe 1.97, max DD -11.9%,
66% positive months; still Sharpe 1.58 with costs and slippage doubled). Read it with three caveats:

1. **It failed the same bar in training.** 2013-2022: 17.2%/yr and Sharpe 0.90 (beats the
   Nifty 500's 12.6% / 0.80), but max DD -36.9% (Mar 2020) and only 51% positive months.
2. **The test window was kind to these strategies.** Aug 2022 - Dec 2024 was a strong mid and
   small cap run (Nifty 500 index: 18.4%/yr, 69% positive months). Every breakout/momentum
   variant looks better in test than train.
3. **It was designed after seeing round-1 test numbers** (it combines the two best round-1
   signals), so its test result is not fully out of sample. 84 trials in total across 9 strategies.

The 2025-26 holdout (which includes the early-2025 small-cap fall) is the honest check for it.

## What we learned

- Plain breakouts, squeezes and gap-drift lose to costs in 2013-2022 (train Sharpe 0.3-0.4).
- Momentum families earn money but carry -50% or worse drawdowns without a crash guard: the
  market filter only blocks new entries, and 20-day holds still ride a crash month.
- Low volatility is the ingredient that helps consistency most (lowvol_momentum: 4 of 8 grid
  points pass on test; median test Sharpe 1.45).
- Residual momentum had the best training run (35.7%/yr, Sharpe 1.25) but fell apart on test
  (Sharpe 0.57, DD -39.5%): a reminder that the best train Sharpe is not a forecast.

## Round 3: crash guards (12 more trials, 96 total)

Tried on train data for `lowvol_high52` and `lowvol_momentum`: hard stops of 7% and 10%, and
selling everything when the Nifty 500 closes below its 200-day average. None brings the training
drawdown under -31% (range -31% to -43%), and most cut training returns. The losses come from long
mid/small-cap bear phases (2015-16, 2018-19, March 2020), not single crash days, so 20-day trades
keep re-entering into them. Script: `scripts/crash_guard_check.py`.

## Round 4: broader crash guards, then the 2025-26 holdout (aman chose "fix crash risk first")

24 combinations on **train only** (`scripts/crash_guard_round4.py`, table in
`reports/nifty500/crash_guard_round4_train.csv`): market breadth filter (share of the universe
above its 200-day average >= 50% / 60%), top-200 universe, 15% volatility-targeted sizing, and an
8% drawdown pause. Drawdown pauses and the top-200 universe hurt. Breadth >= 60% helped most
(train DD -36.9% to -22.6%). With idle cash in a liquid ETF at 5.5%/yr (the book is ~50% in cash),
that version was picked and run once on test and once on the untouched holdout:

| Window | CAGR | Sharpe | Max DD | +months | Trades | Nifty 500 B&H CAGR / Sharpe / DD |
|---|---|---|---|---|---|---|
| Train 2013-01 to 2022-08 | 18.1% | 1.07 | -20.9% | 78% | 301 | 12.6% / 0.80 / -38.3% |
| Test 2022-08 to 2024-12 | 27.4% | 1.61 | -12.5% | 72% | 105 | 18.4% / 1.01 / -16.3% |
| **Holdout 2025-01 to 2026-12** | **2.0%** | **0.23** | **-12.0%** | 67% | 50 | 3.9% / 0.34 / -14.8% |

**It fails the holdout.** It made 2%/yr, less than the index and less than the 5.5% the idle cash
alone was assumed to earn, so the stock trades lost money in 2025-26. The drawdown guard did hold
(-12%), but there was no edge left. The holdout is now spent for this strategy family; 120 trials in total.
