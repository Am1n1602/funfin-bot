"""Round 3 check: do hard stops (7%/10%) or selling everything when the Nifty 500 drops below
its 200-day average fix the training drawdown of the low-vol strategies? (12 trials; it does not)."""
import sys,time; sys.path.insert(0,'scripts')
import run_momentum_n500 as r, pandas as pd
from funfin.strategies import momentum as mo
from funfin.backtest import run_backtest
from funfin.metrics import summarize
from funfin.costs import EQUITY_DELIVERY
px=r.load(r.DATA_END); px=px[px.date<='2024-12-31']
f=r.build_frames(px); c=f['close']; uni=mo.nifty500_universe(c,f['turnover'])
cols=uni.any(); cols=cols[cols].index; f={k:v[cols] for k,v in f.items()}; uni=uni[cols]; c=f['close']
n5=r.index_series(r.NIFTY500_NAMES,c.index); reg=mo.market_ok(n5,c.index)
sp=r.split_date(c.index); bt=dict(capital=50000,costs=EQUITY_DELIVERY,slippage=0.001,stale_exit_days=5)
for name,sp_ in [('lowvol_high52',dict(vol_pct=0.5)),('lowvol_momentum',dict(lookback=252,vol_pct=0.5))]:
    sc=r.make_score(name,f,uni,**sp_)
    for stop in [0.0,0.07,0.10]:
      for rx in [False,True]:
        tg=mo.slot_targets(c,sc,slots=5,max_hold=20,cooldown=20,stop=stop,regime=reg,regime_exit=rx)
        a=summarize(run_backtest(f['vwap'],c,tg,start=r.EVAL_START,end=sp-pd.Timedelta(days=1),**bt).equity)
        b=summarize(run_backtest(f['vwap'],c,tg,start=sp,**bt).equity)
        print(name,stop,rx,'TRAIN %.1f%% S%.2f DD%.1f%% +m%.0f%% | TEST %.1f%% S%.2f DD%.1f%% +m%.0f%%'%(a['cagr']*100,a['sharpe'],a['max_drawdown']*100,a['pct_positive_months']*100,b['cagr']*100,b['sharpe'],b['max_drawdown']*100,b['pct_positive_months']*100),flush=True)
