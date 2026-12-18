# Milestone 3: momentum and newer strategies on Nifty 500 (80/20 split)

Train (80%): 2013-01-01 to 2022-08-03. Test (20%): 2022-08-04 to 2024-12-31. Universe: point-in-time Nifty 500 proxy (top 500 EQ stocks by 6-month median traded value, rebuilt monthly, delisted stocks included). ₹50,000 start in each window, 5 equal slots, max 20 sessions per holding, fills at next day's VWAP with 0.1% slippage per side plus Zerodha delivery charges. Each strategy's parameters were picked on train Sharpe only; the test column is one run of that pick.

Bar on the test window: >=60% positive months, max drawdown under 15%, Sharpe above 1.

| Strategy | Trials | Train CAGR | Train Sharpe | Train max DD | Train +months | Test CAGR | Test Sharpe | Test max DD | Test +months | Test trades | Median test Sharpe (all trials) | Passes bar |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| breakout | 16 | 11.7% | 0.56 | -50.3% | 48% | 36.6% | 1.17 | -19.9% | 66% | 140 | 0.81 | no |
| momentum | 12 | 34.8% | 1.15 | -55.6% | 62% | 31.3% | 1.13 | -23.7% | 62% | 147 | 0.89 | no |
| lowvol_momentum | 8 | 23.3% | 1.14 | -30.3% | 53% | 49.6% | 2.38 | -11.8% | 83% | 140 | 1.57 | yes |
| high52 | 8 | 23.4% | 0.85 | -54.2% | 54% | 29.1% | 0.97 | -28.8% | 59% | 148 | 0.91 | no |
| squeeze_breakout | 8 | 7.6% | 0.50 | -53.0% | 59% | 8.1% | 0.57 | -19.1% | 55% | 143 | 0.36 | no |
| gap_drift | 16 | 6.4% | 0.39 | -43.2% | 45% | -2.2% | 0.01 | -29.9% | 45% | 124 | 0.46 | no |
| residual_momentum | 4 | 34.4% | 1.20 | -41.0% | 60% | 37.0% | 1.45 | -19.2% | 66% | 146 | 1.13 | no |
| momentum_pullback | 8 | 12.8% | 0.55 | -63.1% | 54% | 12.2% | 0.55 | -26.2% | 59% | 186 | 0.38 | no |
| lowvol_high52 | 4 | 21.2% | 1.06 | -36.8% | 55% | 48.5% | 2.35 | -11.9% | 83% | 140 | 1.51 | yes |
| Nifty 500 index buy-and-hold (no costs) | - | 12.6% | 0.80 | -38.3% | 61% | 18.4% | 1.01 | -16.3% | 69% | - | - | - |

Total trials across strategies: 84.

## Picks and stress tests (test window)

**breakout**: New N-day closing high on heavy volume, above the 200-day average. Pick: `{'lookback': 55, 'vol_mult': 1.5, 'trail': 0.0, 'regime': True}`.
- test, 2x costs and slippage: CAGR 28.2%, Sharpe 0.96, DD -21.9%
- test, orders 1 day late: CAGR 36.6%, Sharpe 1.19, DD -20.7%
- test, fills at raw open: CAGR 32.4%, Sharpe 1.06, DD -21.9%

**momentum**: Cross-sectional momentum: strongest N-day return (or return/volatility) in the universe. Pick: `{'lookback': 252, 'risk_adj': True, 'regime': False}`.
- test, 2x costs and slippage: CAGR 23.4%, Sharpe 0.90, DD -24.1%
- test, orders 1 day late: CAGR 30.1%, Sharpe 1.09, DD -22.9%
- test, fills at raw open: CAGR 30.7%, Sharpe 1.10, DD -24.4%

**lowvol_momentum**: Momentum among the calmest 30-50% of the universe. Pick: `{'lookback': 252, 'vol_pct': 0.5, 'regime': True}`.
- test, 2x costs and slippage: CAGR 41.6%, Sharpe 2.03, DD -12.9%
- test, orders 1 day late: CAGR 50.9%, Sharpe 2.44, DD -11.3%
- test, fills at raw open: CAGR 48.8%, Sharpe 2.31, DD -13.7%

**high52**: Near the 52-week high (George-Hwang anchor effect). Pick: `{'near': 0.97, 'trail': 0.0, 'regime': False}`.
- test, 2x costs and slippage: CAGR 20.0%, Sharpe 0.74, DD -32.9%
- test, orders 1 day late: CAGR 25.4%, Sharpe 0.89, DD -31.7%
- test, fills at raw open: CAGR 34.5%, Sharpe 1.10, DD -27.0%

**squeeze_breakout**: Volatility-contraction (squeeze) breakout. Pick: `{'pct': 0.1, 'lookback': 20, 'regime': False}`.
- test, 2x costs and slippage: CAGR 2.1%, Sharpe 0.21, DD -27.3%
- test, orders 1 day late: CAGR 11.8%, Sharpe 0.79, DD -18.1%
- test, fills at raw open: CAGR 3.5%, Sharpe 0.29, DD -20.9%

**gap_drift**: Post-announcement drift proxy: big gap up on 2-4x volume that holds into the close. Pick: `{'min_gap': 0.03, 'vol_mult': 4.0, 'trail': 0.0, 'regime': True}`.
- test, 2x costs and slippage: CAGR -7.7%, Sharpe -0.24, DD -33.9%
- test, orders 1 day late: CAGR 5.1%, Sharpe 0.34, DD -22.4%
- test, fills at raw open: CAGR -0.9%, Sharpe 0.08, DD -26.9%

**residual_momentum**: Residual momentum: beta-stripped 12-1 month return over its own volatility. Pick: `{'lookback': 252, 'regime': False}`.
- test, 2x costs and slippage: CAGR 29.2%, Sharpe 1.21, DD -20.4%
- test, orders 1 day late: CAGR 35.8%, Sharpe 1.42, DD -21.2%
- test, fills at raw open: CAGR 44.8%, Sharpe 1.69, DD -17.3%

**momentum_pullback**: Buy a 5-day dip of 5-8% in a top-20% momentum stock. Pick: `{'dip': 0.08, 'trail': 0.1, 'regime': False}`.
- test, 2x costs and slippage: CAGR 3.4%, Sharpe 0.27, DD -30.7%
- test, orders 1 day late: CAGR 16.6%, Sharpe 0.69, DD -21.3%
- test, fills at raw open: CAGR 7.2%, Sharpe 0.39, DD -30.5%

**lowvol_high52**: Calm stock (bottom 30-50% volatility) within 10% of its 52-week high, by 12-month return. Pick: `{'vol_pct': 0.5, 'regime': True, 'regime_exit': False}`.
- test, 2x costs and slippage: CAGR 40.5%, Sharpe 2.00, DD -13.3%
- test, orders 1 day late: CAGR 50.3%, Sharpe 2.42, DD -11.0%
- test, fills at raw open: CAGR 47.6%, Sharpe 2.28, DD -13.1%
