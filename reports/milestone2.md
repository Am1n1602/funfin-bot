# Milestone 2: short-term mean reversion (2-10 day holds), result: fails the bar

All numbers are walk-forward out of sample, 2015-01-01 to 2024-12-31, ₹50,000 start, cash only,
Zerodha delivery costs, fills at the next day's VWAP. The 2025-26 holdout was never loaded.

| Strategy | CAGR | Sharpe | Max DD | Positive months | Trades |
|---|---|---|---|---|---|
| **Bar to pass** | > baseline | > 1.0 | better than -15% | ≥ 60% | ≥ 100 |
| Baseline: NIFTYBEES trend filter (milestone 1) | 8.4% | 0.88 | -19.0% | 48% | 37 |
| Stocks: RSI(2) dip-buy, top-100 liquid, tuned yearly | 1.0% | 0.15 | -46.2% | 53% | 218 |
| Same, before any costs or slippage | 4.1% | 0.36 | -44.0% | 57% | 218 |
| Same, filled at next open instead of VWAP | 4.2% | 0.36 | -33.0% | 51% | 221 |
| Stocks, classic untuned RSI(2)<10, 5 slots | -20.6% | -1.22 | -90.6% | 32% | 2,084 |
| Index ETFs (NIFTYBEES/BANKBEES/JUNIORBEES), tuned yearly | 1.2% | 0.24 | -16.9% | 41% | 165 |
| Index ETFs, before any costs | 3.0% | 0.57 | -12.7% | 48% | 165 |

Stock rows re-run 16 Dec 2026 with the loader fix from PR 3 (funds dropped, EQ+BE series merged); before the fix
the tuned stock run read 2.6%/yr, Sharpe 0.25, DD -31%. The worst trade is now INFIBEAM's real -71% crash in Sep 2018.

Details: [stocks](mean_reversion.md), [stocks, open fills](mean_reversion_open_fills.md),
[ETFs](mean_reversion_etf.md). Trades, daily equity and monthly returns are in the CSVs next to them.

## Why it fails

1. **Costs are larger than the edge.** A ₹10-17k stock delivery round trip costs about 0.6%
   (STT 0.1% each side, DP ₹15.34 per sell, stamp, plus 0.1% slippage per side). The classic
   RSI(2) dip in a top-100 stock bounces only 0.2-0.35% on average before costs, so the
   untuned version trades ~200 times a year and loses most of the account.
2. **Only deep dips cover the costs.** Requiring a 10%+ fall over 3 days lifts the gross bounce
   to about 1.2% per trade, and the walk-forward picked that filter every single year. But those
   setups are rare (~22 trades a year), so the account sits in cash most of the time, and the
   losers are large (avg loss -5.4%, worst -39.6%: buying stocks that are falling hard
   sometimes means buying the start of a collapse). Hence low CAGR *and* a -31% drawdown.
3. **ETFs are cheap to trade but barely mean-revert.** Index dips bounce ~0.4-0.5% before
   costs in the best settings, about 3%/yr gross while invested only part of the time.
4. **Fragile.** Doubling costs or trading one day late turns both versions negative.
   Year-to-year results swing from -11% (2015) to +23% (2024) on stocks.

## What was done about bias

- **Survivorship:** the universe is rebuilt monthly from the full NSE bhavcopy (every EQ stock that
  traded), so 51 of the 285 stocks that were ever in it had disappeared by end-2024 (mergers,
  delistings, moves out of EQ). Restricting to survivors made little difference here (top-100
  liquid stocks rarely die), but the code keeps the unbiased universe.
- **Delisted holdings:** a held stock with no price for 5 sessions is sold at its last close
  minus 25% (it happened 0 times in the tuned run).
- **Corporate actions:** NSE leaves `prev_close` unadjusted for some bonuses and demergers. These
  showed up as fake -60% to -90% "crashes" (ADANIENT 2015, NYKAA 2022, VBL 2024, TATACHEM 2020,
  CENTURYTEX 2019, DEEPAKNTR 2014), which would have wrecked or flattered results. Unexplained
  opening gaps beyond -40%/+100% are now treated as actions; real collapses (YESBANK, DHFL,
  JETAIRWAYS, FINANTECH) open near the prior close and are kept.
- **Dividends** are not added back (bhavcopy prices aren't dividend-adjusted), which understates
  returns by roughly the 1-1.5% dividend yield times the fraction of time invested.
- **Tuning:** each year's parameters come only from the 3 years before it. The grid (48 stock
  combos, 24 ETF combos) was widened once, to add the deep-dip filter, after a first look at
  2015-24 results showed the plain RSI(2) rules losing to costs. That look slightly flatters the
  tuned stock numbers above, so the true out-of-sample result is, if anything, worse.

## Re-run on Nifty 500 with an 80/20 split (aman's request)

See [nifty500_split.md](nifty500_split.md). Train 2013-01 to 2022-08, test 2022-08 to 2024-12, holdout still locked.
After the loader fix: point-in-time Nifty 500 proxy test 6.6%/yr, Sharpe 0.49, DD -21%, 62% positive
months (was 18.1% before the fix). Today's Nifty 500 list (biased): 18.4%/yr, Sharpe 1.05, DD -20%, 66%
positive months. Both fail the 15% drawdown limit; the honest one trails the Nifty 500 index
(18.4%/yr, DD -16%) by a wide margin.

## Recommendation

Drop short-term mean reversion for this account size. Under Indian delivery costs, swing trades
need a per-trade edge well above 0.6%, which points to the plan's next candidate,
**momentum/breakout with a 20-day time stop** (fewer, larger moves per trade), possibly with a
liquid-fund ETF earning ~6% while in cash. The milestone-1 trend filter remains the benchmark.
