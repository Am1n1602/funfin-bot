# Milestone 3: momentum and newer strategies on Nifty 500 (80/20 split)

Train (80%): 2013-01-01 to 2022-08-03. Test (20%): 2022-08-04 to 2024-12-31. Universe: point-in-time Nifty 500 proxy (top 500 EQ stocks by 6-month median traded value, rebuilt monthly, delisted stocks included). ₹50,000 start in each window, 5 equal slots, max 20 sessions per holding, fills at next day's VWAP with 0.1% slippage per side plus Zerodha delivery charges. Each strategy's parameters were picked on train Sharpe only; the test column is one run of that pick.

Bar on the test window: >=60% positive months, max drawdown under 15%, Sharpe above 1.

| Strategy | Trials | Train CAGR | Train Sharpe | Train max DD | Train +months | Test CAGR | Test Sharpe | Test max DD | Test +months | Test trades | Median test Sharpe (all trials) | Passes bar |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| breakout | 16 | 6.1% | 0.37 | -45.3% | 42% | 37.4% | 1.30 | -25.9% | 72% | 175 | 0.91 | no |
| momentum | 12 | 20.4% | 0.71 | -58.2% | 57% | 6.7% | 0.37 | -33.9% | 48% | 149 | 0.58 | no |
| lowvol_momentum | 8 | 13.2% | 0.79 | -39.1% | 53% | 22.2% | 1.32 | -12.7% | 59% | 140 | 1.45 | no |
| high52 | 8 | 8.2% | 0.43 | -63.7% | 45% | 42.1% | 1.34 | -21.5% | 72% | 140 | 0.67 | no |
| squeeze_breakout | 8 | 4.2% | 0.33 | -55.9% | 57% | 4.7% | 0.39 | -23.0% | 59% | 143 | 0.35 | no |
| gap_drift | 16 | 4.5% | 0.32 | -50.2% | 41% | -1.4% | 0.03 | -29.8% | 45% | 84 | 0.31 | no |
| residual_momentum | 4 | 35.7% | 1.25 | -33.2% | 59% | 11.9% | 0.57 | -39.5% | 55% | 148 | 0.88 | no |
| momentum_pullback | 8 | 18.6% | 0.77 | -53.3% | 49% | 7.7% | 0.41 | -30.3% | 41% | 137 | 0.71 | no |
| lowvol_high52 | 4 | 17.2% | 0.90 | -36.9% | 51% | 40.0% | 1.97 | -11.9% | 66% | 140 | 1.16 | yes |
| Nifty 500 index buy-and-hold (no costs) | - | 12.6% | 0.80 | -38.3% | 61% | 18.4% | 1.01 | -16.3% | 69% | - | - | - |

Total trials across strategies: 84.

## Picks and stress tests (test window)

**breakout**: New N-day closing high on heavy volume, above the 200-day average. Pick: `{'lookback': 252, 'vol_mult': 2.5, 'trail': 0.1, 'regime': True}`.
- test, 2x costs and slippage: CAGR 28.8%, Sharpe 1.06, DD -26.8%
- test, orders 1 day late: CAGR 42.9%, Sharpe 1.43, DD -23.5%
- test, fills at raw open: CAGR 41.9%, Sharpe 1.42, DD -22.8%

**momentum**: Cross-sectional momentum: strongest N-day return (or return/volatility) in the universe. Pick: `{'lookback': 126, 'risk_adj': False, 'regime': False}`.
- test, 2x costs and slippage: CAGR -0.7%, Sharpe 0.16, DD -36.3%
- test, orders 1 day late: CAGR 4.2%, Sharpe 0.30, DD -34.2%
- test, fills at raw open: CAGR 7.8%, Sharpe 0.40, DD -34.1%

**lowvol_momentum**: Momentum among the calmest 30-50% of the universe. Pick: `{'lookback': 252, 'vol_pct': 0.3, 'regime': True}`.
- test, 2x costs and slippage: CAGR 14.1%, Sharpe 0.88, DD -14.0%
- test, orders 1 day late: CAGR 22.3%, Sharpe 1.33, DD -12.6%
- test, fills at raw open: CAGR 21.9%, Sharpe 1.31, DD -13.8%

**high52**: Near the 52-week high (George-Hwang anchor effect). Pick: `{'near': 0.9, 'trail': 0.0, 'regime': True}`.
- test, 2x costs and slippage: CAGR 34.1%, Sharpe 1.14, DD -22.4%
- test, orders 1 day late: CAGR 36.6%, Sharpe 1.22, DD -17.8%
- test, fills at raw open: CAGR 43.8%, Sharpe 1.39, DD -20.1%

**squeeze_breakout**: Volatility-contraction (squeeze) breakout. Pick: `{'pct': 0.1, 'lookback': 20, 'regime': False}`.
- test, 2x costs and slippage: CAGR -2.1%, Sharpe -0.07, DD -32.0%
- test, orders 1 day late: CAGR 6.4%, Sharpe 0.50, DD -22.7%
- test, fills at raw open: CAGR 3.0%, Sharpe 0.27, DD -24.1%

**gap_drift**: Post-announcement drift proxy: big gap up on 2-4x volume that holds into the close. Pick: `{'min_gap': 0.05, 'vol_mult': 4.0, 'trail': 0.0, 'regime': True}`.
- test, 2x costs and slippage: CAGR -5.3%, Sharpe -0.18, DD -33.0%
- test, orders 1 day late: CAGR 9.8%, Sharpe 0.58, DD -21.7%
- test, fills at raw open: CAGR 0.8%, Sharpe 0.14, DD -27.0%

**residual_momentum**: Residual momentum: beta-stripped 12-1 month return over its own volatility. Pick: `{'lookback': 252, 'regime': False}`.
- test, 2x costs and slippage: CAGR 4.1%, Sharpe 0.29, DD -41.7%
- test, orders 1 day late: CAGR 16.0%, Sharpe 0.71, DD -37.8%
- test, fills at raw open: CAGR 6.6%, Sharpe 0.38, DD -40.0%

**momentum_pullback**: Buy a 5-day dip of 5-8% in a top-20% momentum stock. Pick: `{'dip': 0.05, 'trail': 0.0, 'regime': True}`.
- test, 2x costs and slippage: CAGR 1.6%, Sharpe 0.20, DD -32.0%
- test, orders 1 day late: CAGR 11.0%, Sharpe 0.52, DD -31.0%
- test, fills at raw open: CAGR 10.7%, Sharpe 0.50, DD -29.6%

**lowvol_high52**: Calm stock (bottom 30-50% volatility) within 10% of its 52-week high, by 12-month return. Pick: `{'vol_pct': 0.5, 'regime': True, 'regime_exit': False}`.
- test, 2x costs and slippage: CAGR 31.0%, Sharpe 1.58, DD -13.3%
- test, orders 1 day late: CAGR 40.6%, Sharpe 1.99, DD -11.0%
- test, fills at raw open: CAGR 40.2%, Sharpe 1.96, DD -13.1%
