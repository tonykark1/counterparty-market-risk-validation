from common import *
import math
sys.path.insert(0,str(ROOT/'vendor'/'baselkit'/'src'))
from creditriskengine.ccr.sa_ccr import SACCRTrade,AssetClass,sa_ccr_ead

def reference(trades,mtm=0,collateral=0,margined=False,threshold=0,mta=0,nica=0):
    """Independent linear IR/FX calculation; does not call baselkit helpers."""
    buckets={};fx={}
    for t in trades:
        mf=1.5*math.sqrt(t['mpor']/250) if margined else math.sqrt(min(max(t['end'],10/250),1))
        if t['asset']=='IR':
            sd=(math.exp(-.05*t['start'])-math.exp(-.05*t['end']))/.05
            bucket=0 if t['end']<1 else 1 if t['end']<=5 else 2
            k=t['set'];buckets.setdefault(k,np.zeros(3))[bucket]+=t['notional']*sd*t['direction']*mf
        else:
            k=t['set'];fx[k]=fx.get(k,0)+t['notional']*t['direction']*mf
    corr=np.array([[1,.7,.3],[.7,1,.7],[.3,.7,1]])
    ir_addon=sum(.005*math.sqrt(max(float(b@corr@b),0)) for b in buckets.values())
    fx_addon=sum(.04*abs(v) for v in fx.values())
    addon=ir_addon+fx_addon
    rc=max(mtm-collateral,threshold+mta-nica if margined else 0,0)
    mult=1 if addon==0 or mtm>=collateral else min(1,.05+.95*math.exp((mtm-collateral)/(1.9*addon)))
    return dict(ir_addon=ir_addon,fx_addon=fx_addon,addon=addon,rc=rc,multiplier=mult,pfe=mult*addon,ead=1.4*(rc+mult*addon))

def trade(asset='IR',notional=1e8,start=0,end=5,direction=1,hedge='USD',mpor=10):
    return dict(asset=asset,notional=notional,start=start,end=end,direction=direction,set=hedge,mpor=mpor)

def cases():
    spot=float(fred('DEXUSEU').iloc[-1])
    ir=trade();fx=trade('FX',1e7*spot,end=1,hedge='EURUSD')
    books=[('single_IR',[ir]),('exact_IR_hedge',[ir,trade(direction=-1)]),('cross_bucket',[trade(end=.5),trade(end=3,direction=-1),trade(end=10)]),('currency_separation',[ir,trade(direction=-1,hedge='EUR')]),('single_FX',[fx]),('FX_offset',[fx,trade('FX',5e6*spot,end=1,direction=-1,hedge='EURUSD')]),('FX_pair_separation',[fx,trade('FX',1e7,end=.25,direction=-1,hedge='GBPUSD')]),('mixed_IR_FX',[ir,fx]),('forward_IR',[trade(start=2,end=7),trade(end=5,direction=-1)]),('short_IR',[trade(end=10/250)])]
    result=[]
    for i,(name,book) in enumerate(books):
        for margin in [False,True]:
            terms=dict(mtm=[0,5e5,-5e5][i%3],collateral=(2e6 if i%4==0 else 3e5) if margin else (1e6 if i==8 else 0),margined=margin,threshold=1e5 if margin else 0,mta=5e4 if margin else 0,nica=2e5 if margin and i==6 else 0)
            ts=[dict(t,mpor=20 if i==7 else 10) for t in book]
            result.append(dict(id=f'C{len(result)+1:02}',name=name+('_margined' if margin else '_unmargined'),trades=ts,**terms))
    return result,spot

def main():
    out=directory('03_saccr');cs,spot=cases()
    shared=json.loads((ROOT/'02_counterparty_exposure'/'portfolio.json').read_text())
    cs.append(dict(id='C21',name='same_MC_swap_book',trades=[trade(notional=t['notional'],start=t['start'],end=t['end'],direction=t['direction']) for t in shared],mtm=sum(t['mtm'] for t in shared),collateral=0,margined=False,threshold=0,mta=0,nica=0))
    rows=[]
    for c in cs:
        terms={k:c[k] for k in ['mtm','collateral','margined','threshold','mta','nica']}
        ref=reference(c['trades'],**terms)
        trades=[SACCRTrade(asset_class=AssetClass.INTEREST_RATE if t['asset']=='IR' else AssetClass.FX,notional=t['notional'],start=t['start'],end=t['end'],direction=t['direction'],hedging_set=t['set'],margined_mpor=t['mpor']/250 if c['margined'] else None) for t in c['trades']]
        calc=sa_ccr_ead(trades,net_mtm=c['mtm'],**{k:v for k,v in terms.items() if k!='mtm'})
        row=dict(case=c['id'],name=c['name'],**terms,**ref,baselkit_ead=calc.ead,absolute_difference=abs(ref['ead']-calc.ead))
        row['status']='PASS' if row['absolute_difference']<1e-5 else 'FAIL';rows.append(row)
        c['reference']=ref;c['library_ead']=calc.ead
    df=pd.DataFrame(rows);df.to_csv(out/'reconciliation.csv',index=False)
    write_json(out/'workbook_inputs.json',dict(cases=cs,eurusd_spot=spot,source='https://fred.stlouisfed.org/series/DEXUSEU',date=str(fred('DEXUSEU').index[-1].date())))
    mc=pd.read_csv(ROOT/'02_counterparty_exposure'/'summary.csv');epe=float(mc.loc[mc.scenario=='Netted','epe'].iloc[0]);ead=df.iloc[-1].ead
    comparison=pd.DataFrame([dict(measure='Uncollateralised full-life MC EPE',usd=epe),dict(measure='SA-CCR EAD for same swap book',usd=ead)])
    comparison.to_csv(out/'saccr_vs_mc.csv',index=False)
    report(out,'Regulatory risk — independent SA-CCR reconciliation',f'''## Results
{int((df.status=='PASS').sum())}/{len(df)} portfolios reconcile to baselkit within $0.00001. Twenty deliberately controlled IR/FX portfolios plus the exact eight-swap book from Project 2. These are test portfolios, not observed client positions. EUR notionals are translated using the observed FRED EURUSD spot {spot:.6f}. All nonzero controlled-case marks and CSA terms are test assumptions.

{table(df[['case','name','ead','baselkit_ead','absolute_difference','status']])}

## Methodology
Linear IR/FX scope, BCBS baseline SA-CCR, alpha 1.4. IR supervisory duration = (exp(-0.05S)-exp(-0.05E))/0.05. Maturity buckets <1y, 1-5y, >5y; correlation 0.7 adjacent and 0.3 outer buckets, 0.5% IR supervisory factor. Currencies form separate hedging sets. FX 4% factor, signed offsets only within the same pair; USD reporting notionals. Aggregate add-on sums across classes. Unmargined maturity factor sqrt(min(max(M,10/250),1)); margined factor 1.5sqrt(MPOR/250). The margin flag and trade-level MPOR are deliberately set together: the upstream API does not enforce that consistency.

RC=max(V-C,0) unmargined; RC=max(V-C,TH+MTA-NICA,0) margined. Multiplier=min(1,0.05+0.95exp((V-C)/(1.9 AddOn))), with 1 when add-on is zero. EAD=1.4(RC+multiplier*AddOn). Collateral is assumed eligible cash with no haircut. Workbook provides editable inputs, trade-level builds, hedging-set aggregation, multiplier and EAD formulas, and reconciliation to the separately computed baselkit values. Python reference uses a correlation matrix, while the library uses its own bucket implementation.

## Comparison to simulated exposure
{table(comparison)}

These measure different things. MC EPE averages positive exposure over the swaps' remaining life under the chosen stochastic model; SA-CCR EAD applies prescribed supervisory factors, maturity rules, RC and alpha. Neither should be forced to equal the other. This comparison uses the same trades and initial marks; it is not an IMM capital reconciliation.

## Findings and limitations
PASS: exact offsetting positions, cross-bucket hedges, currency separation, FX pairs, short maturities, forward starts, margin MPOR, negative marks, collateral multiplier and independent amount cases are covered. WARN: no options, commodity/equity/credit asset classes, multiple margin agreements, basis/volatility hedging sets, collateral haircuts or legal-netting enforceability assessment. All test maturities meet the 10-business-day minimum; this does not validate the upstream handling of subminimum contract terms. Regulatory reference: [BCBS SA-CCR standard](https://www.bis.org/publ/bcbs279.htm), [consolidated framework](https://www.bis.org/basel_framework/chapter/CRE/52.htm). This is a baseline research implementation, not a jurisdiction-specific capital filing.
''')
    assert (df.status=='PASS').all()
    print('Project 3 complete',len(df),'reconciliations',flush=True)

if __name__=='__main__':main()
