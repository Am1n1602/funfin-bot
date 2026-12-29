# Yearly Nifty 50 winner, 2015 to 2026

Rule: at the first session of each year, put everything in the Nifty 50 stock with the best price return in the previous calendar year. Hold for the year, then switch. Start ₹50,000, data to 2026-12-29 (2026 is not quite complete).

**Result: ₹50,000 became ₹96,113 (5.6% a year), against ₹170,141 (10.8% a year) in NIFTYBEES. Worst fall -78% against -36%.**

| Year | Stock held | Its return the year before | Strategy return | NIFTYBEES | Strategy value at year end |
|---|---|---|---|---|---|
| 2015 | AXISBANK | +93.3% | -9.7% | -4.0% | ₹45,161 |
| 2016 | MARUTI | +38.8% | +13.9% | +3.9% | ₹51,457 |
| 2017 | HINDALCO | +82.9% | +76.3% | +29.5% | ₹90,729 |
| 2018 | BAJFINANCE | +108.6% | +50.6% | +4.8% | ₹136,663 |
| 2019 | BAJFINANCE | +50.6% | +59.5% | +13.5% | ₹218,039 |
| 2020 | BAJFINANCE | +60.1% | +25.0% | +15.3% | ₹272,632 |
| 2021 | DIVISLAB | +108.1% | +21.6% | +25.8% | ₹331,450 |
| 2022 | TATAMOTORS | +162.4% | -22.5% | +5.4% | ₹256,992 |
| 2023 | ADANIENT | +125.7% | -24.8% | +20.9% | ₹193,151 |
| 2024 | TATAMOTORS | +101.0% | -4.0% | +10.3% | ₹185,343 |
| 2025 | TRENT | +133.2% | -39.4% | +11.6% | ₹112,292 |
| 2026 | SHRIRAMFIN | +72.4% | -14.4% | -2.7% | ₹96,113 |

## Variants

| Portfolio | Final | Per year | Worst fall | Sharpe | Positive months |
|---|---|---|---|---|---|
| Top 1 (the rule) | ₹96,113 | 5.6% | -78.4% | 0.34 | 62% |
| Top 1, dividends left out | ₹91,478 | 5.2% | -78.3% | 0.33 | 62% |
| Top 1, ranked with dividends for 2016 (BPCL, not MARUTI) | ₹122,303 | 7.7% | -78.3% | 0.39 | 62% |
| NIFTYBEES buy and hold | ₹170,141 | 10.8% | -36.1% | 0.79 | 58% |
| Top 2 equally, no dividends | ₹164,313 | 10.4% | -54.9% | 0.49 | 62% |
| Top 3 equally, no dividends | ₹188,040 | 11.7% | -42.9% | 0.58 | 66% |
| Top 5 equally, no dividends | ₹113,737 | 7.1% | -44.3% | 0.43 | 64% |
| Top 10 equally, no dividends | ₹171,513 | 10.8% | -37.9% | 0.64 | 62% |
| All members equally, no dividends | ₹117,042 | 7.4% | -44.4% | 0.53 | 62% |

The top 2 to top 10 rows allow fractional shares and are context only. Results jump around with the number of stocks (7% to 12% a year), which says the ranking itself is not reliable.

## Method and limits

- Members are from NSE's official list for each previous December, so companies that later left the index are included.
- Trades fill at the first session's average price (VWAP) with 0.1% slippage and Zerodha delivery charges, in whole shares. Capital gains tax is not deducted.
- Prices are adjusted for splits and bonuses. Dividends are held as cash until the next switch. NIFTYBEES reinvests its dividends.
- Ranking uses price return, not dividends. The 2016 pick was a near tie: MARUTI +38.8%, BPCL +38.1%. Counting dividends would pick BPCL and end at ₹122,303, still well behind the index.
- Twelve picks is a very small sample.
- Small demergers that NSE did not flag (such as Reliance/Jio Financial 2023 and ITC Hotels 2025) are not adjusted. They do not affect any stock this rule held, only the wider portfolios.

## Data fix found on the way

The bhavcopy loader skipped Saturday and Sunday sessions (budget days, Diwali muhurat). The next session's `prev_close` then looked like a corporate action and that day's move was erased, for example 1 Feb 2020. This is fixed here. The reports for milestones 1 to 4 were made before the fix and have not been re-run.

Reproduce: `python scripts/run_yearly_winner.py` (data needs are in its docstring).
