from pathlib import Path
import sys, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data'/'raw'
SEED=20251112
NAV=10_000_000
WEIGHTS=np.array([.4,.3,.2,.1])
ASSETS=['SPY','TLT','GLD','FXE']
plt.rcParams.update({'figure.figsize':(11,4.5),'axes.spines.top':False,'axes.spines.right':False,'font.size':10})

def directory(name):
    p=ROOT/name;p.mkdir(exist_ok=True);return p

def write_json(path,obj):
    path.write_text(json.dumps(obj,indent=2,default=lambda x: x.item() if hasattr(x,'item') else str(x)),encoding='utf8')

def market_data():
    series={}
    for sym in ASSETS:
        obj=json.loads((RAW/f'{sym}.json').read_text())['chart']['result'][0]
        dates=pd.to_datetime(obj['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
        series[sym]=pd.Series(obj['indicators']['adjclose'][0]['adjclose'],index=dates)
    prices=pd.DataFrame(series).sort_index().loc['2015-01-01':'2025-12-31']
    if prices.index.duplicated().any() or (prices.dropna()<=0).any().any():raise ValueError('Invalid prices')
    complete=prices.dropna()
    returns=complete.pct_change(fill_method=None).dropna()
    directory('data')
    complete.to_csv(ROOT/'data'/'adjusted_prices.csv',index_label='date')
    returns.to_csv(ROOT/'data'/'returns.csv',index_label='date')
    write_json(ROOT/'data'/'quality.json',dict(raw_rows=len(prices),aligned_rows=len(complete),missing=prices.isna().sum().to_dict(),first=str(complete.index[0].date()),last=str(complete.index[-1].date()),moves_over_15pct=(returns.abs()>.15).sum().to_dict(),join='complete cases, no forward filling',returns='adjusted close simple returns, daily rebalanced constant weights'))
    return complete,returns

def treasury():
    frames=[pd.read_csv(RAW/f'treasury_{y}.csv',parse_dates=['Date']) for y in [2023,2024,2025]]
    df=pd.concat(frames).set_index('Date').sort_index()
    if df.index.duplicated().any():raise ValueError('Duplicate Treasury dates')
    return df.loc[:'2025-12-31']

def fred(name):
    d=pd.read_csv(RAW/f'{name}.csv',na_values=['.'],parse_dates=[0]).set_index('observation_date')
    return d[name].loc[:'2025-12-31'].dropna()

def table(df):return df.to_markdown(index=False,floatfmt='.5g')

def report(folder,title,body):
    (folder/'REPORT.md').write_text(f'# {title}\n\nResearch portfolio project. Historical cutoff: 31 December 2025. Amounts in USD unless stated.\n\n'+body,encoding='utf8')

def chart(path,title,x,ys,ylabel):
    fig,ax=plt.subplots()
    for label,y in ys.items():ax.plot(x,y,label=label,lw=1.3)
    ax.set(title=title,ylabel=ylabel);ax.grid(alpha=.2);ax.legend();fig.tight_layout();fig.savefig(path,dpi=150);plt.close(fig)
