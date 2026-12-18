# Milestone 4: strategies using Zerodha MTF (margin trading)

**Verdict: no MTF version passes the bar.** Borrowing through MTF raised returns and paid its
interest 5-13x over on train, but it scales drawdowns by about the leverage factor, and every
stock strategy already sat at a -20% to -30% test drawdown without leverage. The bar wants under
-15%. Full tables: `reports/mtf/summary.md`; raw runs: `reports/mtf/grid.json`;
holding-period study: `reports/mtf/holding_period_train.csv`.

Protocol unchanged: Nifty 500 point-in-time proxy, 80/20 split of 2013-2024 (train 2013-01 to
2022-08, test 2022-08 to 2024-12), picks on train only, ₹50,000 start, next-day VWAP fills,
0.1% slippage per side, idle cash at 5.5%/yr. 2025-26 is shown for reference only (milestone 3
already looked at it).

## MTF terms used (support.zerodha.com, read 18 Dec 2026)

* Interest 0.04% per calendar day on the funded amount (14.6%/yr), from T+1 until sold.
* MTF brokerage min(₹20, 0.3%) per order; pledge ₹15 and unpledge ₹15 per stock per buy day;
  all + 18% GST. CNC (delivery) stays free, so only the borrowed leg pays these.
* Funded amount = value minus the stock's margin (VaR + 3-5x ELM, so 2-5x leverage), whatever
  spare cash you hold. The backtest splits each buy into a cash (CNC) leg and an MTF leg for the
  shortfall only, which is how you'd place it on Kite to keep the interest down.

The fixed fees are the surprise: ~₹83 a round trip per borrowed leg, which is 0.83% of a ₹10,000
leg, the same as 21 days of interest.

## Best holding period (train window only)

For each signal's top 5 picks a day, the table compares the net return per ₹ (after delivery
costs) with the cost of borrowing that ₹ for the hold (₹10,000 leg).

| Hold | lowvol_momentum return / interest | return / all MTF costs | gain per borrowed ₹ per day |
|---|---|---|---|
| 1-3 sessions | negative | negative | -23 to -87 bp |
| 5 sessions | 1.4 | 0.36 | -9.7 bp |
| 10 sessions | 2.2 | 0.93 | -0.6 bp |
| 15 sessions | 2.4 | 1.23 | +1.8 bp |
| 20 sessions | 2.4 | 1.43 | +2.9 bp |

The other three signals have the same shape. A borrowed rupee only pays for itself on holds of
about 10+ sessions with ₹10,000 legs (7-10 with ₹25,000 legs). Return per rupee of interest peaks
at 15-20 sessions (3-4 weeks), which also matches your max-hold rule. Short holds and BTST lose
to the fixed fees, not to the interest. Entry weekday made no real difference at 15-20 sessions.

## Portfolio results (pick = highest train profit / interest among leveraged runs that beat cash-only on train)

| Strategy | Pick | Test CAGR / Sharpe / DD / +months | Test profit / interest | Same without MTF (test) |
|---|---|---|---|---|
| lowvol_momentum, borrow only in strong market | 15 sessions, 1.5x, 3 slots | 38.2% / 1.32 / -22.6% / 69% | 8.0x | 30.6% / 1.47 / -20.4% |
| lowvol_momentum | 15 sessions, 1.5x, 3 slots | 36.9% / 1.21 / -31.4% / 69% | 5.9x | 30.6% / 1.47 / -20.4% |
| residual_momentum, strong market | 15 sessions, 1.5x, 5 slots | 37.5% / 1.11 / -29.6% / 59% | 6.2x | 27.2% / 1.12 / -25.0% |
| lowvol_high52, strong market | 20 sessions, 1.5x, 3 slots | 30.3% / 1.10 / -30.4% / 66% | 6.8x | 27.2% / 1.33 / -21.0% |
| momentum_riskadj | 20 sessions, 1.5x, 3 slots | -4.7% / 0.13 / -39.2% / 62% | -1.0x | 4.8% / 0.31 / -25.4% |
| Turn-of-month JUNIORBEES (ETF) | last 1 + first 1 session, 1.5x | 7.9% / 0.92 / -11.3% / 66% | 9.6x | 8.6% / 1.47 / -6.4% |

* "Strong market" = breadth >= 70% and Nifty 500 above its 50-day average on the entry day;
  otherwise the slot is bought with cash only. It cut test drawdown by ~9 points and lifted
  profit/interest, so it is the right way to use MTF, but train drawdown is still -48%.
* 2x leverage was never better on a risk basis; 1.5x won every pick.
* Short holds (5 sessions) with 5 slots at 2x lost 40-50% a year on train: fees ate the book.
* Turn of the month on JUNIORBEES is the best lead, but not because of MTF. Cash-only, last 3 +
  first 1 sessions of each month: train 16.1% / Sharpe 2.12 / DD -10.7% / 74% +months, test
  13.6% / 1.94 / -4.4% / 79%, so it clears the bar on both. At 1.5x MTF: test 15.0% / 1.44 /
  -8.4% / 72% (also clears) with ~6x profit/interest. It is in the market only ~4 sessions a
  month, so the 5.5% idle-cash yield is a big share of the return, and the 2025-26 reference run
  is flat (-0.3%/yr cash-only, -6.1% at 1.5x, DD -12% / -21%). It was one of 18 cash-only
  turn-of-month variants, so treat it as a lead to confirm, not a finding.

## What this means

MTF is a return multiplier, not a fix: it only helps a strategy that already passes the bar on
its own, and even then it doubles the drawdown you live through. If you want to use it later:
1.5x at most, only on entries in a strong market, 15-20 session holds, ₹20,000+ per borrowed leg
(so the ₹83 fee is under 0.5%), and only on stocks you'd hold anyway with cash. Total trials: 182
(150 in round 1, 32 added in round 2 after seeing round 1).
