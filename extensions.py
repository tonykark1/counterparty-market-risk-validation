"""One additional quantitative challenge per project, using the fixed snapshot."""
from common import *
from scipy import stats

MARKER='\n<!-- EXTENSION -->\n'

def supplement(folder,title,body):
    path=ROOT/folder/'REPORT.md'
    base=path.read_text(encoding='utf8').split(MARKER)[0]
    path.write_text(base+MARKER+f'\n## Extension — {title}\n\n'+body,encoding='utf8')

def volatility_regimes(r):
    lagged=r.shift(1).rolling(20,min_periods=20).std()
    reference=lagged.expanding(min_periods=252).median().shift(1)
    ratio=lagged/reference
    regime=pd.Series(np.where(ratio>=1.5,'High volatility',np.where(ratio<=.75,'Low volatility','Normal volatility')),index=r.index)
    return pd.DataFrame({'lagged_volatility':lagged,'historical_median':reference,'ratio':ratio,'regime':regime.where(reference.notna())})

def market_extension():
    from project1_market import fz0_loss
    out=ROOT/'01_market_risk';_,R=market_data();r=R@WEIGHTS
    regimes=volatility_regimes(r);regimes.to_csv(out/'volatility_regimes.csv',index_label='date')
    f=pd.read_csv(out/'daily_forecasts.csv',parse_dates=['date']).join(regimes,on='date')
    rows=[]
    for (model,confidence,regime),g in f.groupby(['model','confidence','regime']):
        hits=int((g.realized_return < -g['var']).sum());n=len(g);alpha=1-confidence
        rows.append(dict(model=model,confidence=confidence,regime=regime,days=n,exceptions=hits,exception_rate=hits/n,nominal_rate=alpha,exact_binomial_p=stats.binomtest(hits,n,alpha).pvalue,FZ0=fz0_loss(g.realized_return.to_numpy(),g['var'].to_numpy(),g.es.to_numpy(),alpha)))
    result=pd.DataFrame(rows);result.to_csv(out/'regime_diagnostics.csv',index=False)
    fig,ax=plt.subplots();result[result.confidence==.99].pivot(index='regime',columns='model',values='exception_rate').plot.bar(ax=ax,rot=0)
    ax.axhline(.01,color='black',ls='--',label='Nominal 1%');ax.set(ylabel='Exception rate',title='99% VaR failures by prior-day volatility regime');ax.legend();fig.tight_layout();fig.savefig(out/'regime_diagnostics.png',dpi=150);plt.close(fig)
    supplement('01_market_risk','where the forecasts fail',f'''A volatility regime is assigned **before each forecast outcome**: preceding 20-day return volatility divided by the expanding median of earlier such volatilities (minimum 252 observations). High >=1.50; low <=0.75; otherwise normal. Boundaries were fixed for this challenge. Future-data perturbation is tested. This is a diagnostic segmentation, not a newly selected trading model.

{table(result[result.confidence==.99])}

The CSV also supplies matching 97.5% VaR/ES FZ0 scores. Exact binomial p-values are descriptive coverage screens: serial dependence, unequal regime lengths and multiple comparisons limit inference. Independence tests are deliberately not applied to concatenated nonconsecutive regime days. No model is reselected on these results.

![Regime coverage](regime_diagnostics.png)
''')
    return dict(rows=len(result),regimes=3)

def exposure_extension():
    from project2_exposure import inputs,HistoricalExposureEngine
    from src.exposure import time_weights
    out=ROOT/'02_counterparty_exposure';curve,sigma,s,own,_=inputs();rows=[];baseline=None
    scenarios=[('Base',.1,1.),('Slow mean reversion',.03,1.),('Fast mean reversion',.3,1.),('Lower rate volatility',.1,.75),('Higher rate volatility',.1,1.25)]
    for name,a,scale in scenarios:
        print('Exposure sensitivity:',name,flush=True)
        engine=HistoricalExposureEngine(curve,sigma*scale,s,own,n_paths=5000,a=a)
        profile=engine.base_result.uncollateralised
        v=engine._terminate(engine._netted_closeout(engine.csa.without_collateral()))
        weights=time_weights(engine.exposure_times);weights/=weights.sum()
        path_epe=np.maximum(v,0)@weights
        half=len(path_epe)//2;pair=(path_epe[:half]+path_epe[half:])/2
        if baseline is None:baseline=pair.copy()
        delta=pair-baseline
        rows.append(dict(scenario=name,paths=5000,mean_reversion=a,sigma_scale=scale,netted_epe=profile.epe(),csa_epe=engine.base_result.collateralised.epe(),peak_pfe=profile.peak_pfe,epe_mc_se=pair.std(ddof=1)/np.sqrt(half),epe_change_vs_base=delta.mean(),paired_change_se=delta.std(ddof=1)/np.sqrt(half)))
        del engine,v
    result=pd.DataFrame(rows);result.to_csv(out/'rate_model_sensitivity.csv',index=False)
    chart(out/'rate_model_sensitivity.png','Rate-model assumptions change exposure',result.scenario,{'Netted EPE':result.netted_epe,'CSA EPE':result.csa_epe},'USD')
    supplement('02_counterparty_exposure','challenge mean reversion and rate volatility',f'''Five scenarios use **5,000 antithetic paths each**, all with seed {SEED} and the same curve, trades and CSA. This base is a separate lower-path sensitivity run; the original 20,000-path headline is preserved. Mean reversion is varied from 0.03 to 0.30/year; historical sigma is scaled by 0.75 and 1.25. These are assumed model challenges, not observed market quotes.

{table(result)}

EPE uncertainty averages pathwise positive exposure with the same time weights as the engine. Antithetic pairs are sampling units. Paired change SE uses common random draws against the 5,000-path base; the estimate +/-1.96 SE is an approximate Monte Carlo interval conditional on the model assumptions. It excludes calibration and market-data uncertainty. PFE uncertainty remains separately assessed by the original convergence study.

![Rate sensitivity](rate_model_sensitivity.png)
''')
    return dict(scenarios=len(result),paths_per_scenario=5000)

def mpor_extension():
    from project3_saccr import reference,SACCRTrade,AssetClass,sa_ccr_ead
    out=ROOT/'03_saccr';cases=json.loads((out/'workbook_inputs.json').read_text())['cases'];rows=[]
    for case in cases:
        if not case['margined']:continue
        terms={k:case[k] for k in ['mtm','collateral','margined','threshold','mta','nica']}
        base=None
        for days in [10,20,40]:
            ts=[dict(t,mpor=days) for t in case['trades']];ref=reference(ts,**terms)
            lib=sa_ccr_ead([SACCRTrade(asset_class=AssetClass.INTEREST_RATE if t['asset']=='IR' else AssetClass.FX,notional=t['notional'],start=t['start'],end=t['end'],direction=t['direction'],hedging_set=t['set'],margined_mpor=days/250) for t in ts],net_mtm=case['mtm'],**{k:v for k,v in terms.items() if k!='mtm'})
            if base is None:base=ref['ead']
            rows.append(dict(case=case['id'],name=case['name'],mpor_days=days,ead=ref['ead'],ead_change_vs_10d=ref['ead']-base,addon=ref['addon'],multiplier=ref['multiplier'],library_ead=lib.ead,difference=abs(ref['ead']-lib.ead)))
    result=pd.DataFrame(rows);result.to_csv(out/'mpor_stress.csv',index=False)
    assert (result.difference<1e-5).all()
    supplement('03_saccr','margin-period-of-risk stress',f'''The ten margined controlled portfolios are recalculated at **10, 20 and 40 business days** of MPOR, holding marks, collateral, threshold, MTA and NICA fixed. Each uses a common 10-day comparison base, including the case originally configured at 20 days. All 30 results reconcile to baselkit within $0.00001.

{table(result[['case','mpor_days','ead','ead_change_vs_10d','difference']])}

Longer closeout periods increase the prescribed maturity factor and can increase PFE/EAD. Replacement cost can dominate, and exact hedges can leave add-ons at zero, so EAD need not scale by the square root of MPOR. These are controlled stresses, not a determination of which MPOR a regulator requires for a specific netting set. The original workbook remains the 21-case base calculator; this additional stress grid is delivered as auditable CSV.
''')
    return dict(reconciliations=len(result),max_difference=float(result.difference.max()))

def funding_break_even(bcva,annuity):
    if annuity<=0:return None
    return -bcva/annuity

def funding_extension():
    from project4_xva import benchmark
    out=ROOT/'04_xva';meta=json.loads((ROOT/'02_counterparty_exposure'/'inputs.json').read_text());data=np.load(ROOT/'02_counterparty_exposure'/'exposure_paths.npz');t=data['times'];D=data['discount'];rows=[];grid=[]
    for name,key in [('Uncollateralised','uncollateralised'),('CSA','collateralised')]:
        V=data[key];dep=(D*np.maximum(V,0)).mean(0);den=(D*np.maximum(-V,0)).mean(0)
        x=benchmark(dep,den,t,meta['credit_spread_proxy']/.6,meta['own_spread_proxy']/.6,funding=0)
        annuity=float(dep@np.diff(t,prepend=0));root=funding_break_even(x['BCVA_net_cost'],annuity)
        rows.append(dict(scenario=name,BCVA_net_cost=x['BCVA_net_cost'],funding_exposure_annuity=annuity,break_even_funding_bp=None if root is None else root*10000,nonnegative_root=root is not None and root>=0,residual_at_root=None if root is None else x['BCVA_net_cost']+annuity*root))
        for bp in [0,25,50,75,100,150,200]:grid.append(dict(scenario=name,funding_spread_bp=bp,BCVA_net_cost=x['BCVA_net_cost'],FVA_cost=annuity*bp/10000,combined_cost_diagnostic=x['BCVA_net_cost']+annuity*bp/10000))
    result=pd.DataFrame(rows);g=pd.DataFrame(grid);result.to_csv(out/'funding_break_even.csv',index=False);g.to_csv(out/'funding_cost_curve.csv',index=False)
    fig,ax=plt.subplots()
    for name,group in g.groupby('scenario'):ax.plot(group.funding_spread_bp,group.combined_cost_diagnostic,label=name)
    ax.axhline(0,color='black',lw=.8,ls='--');ax.set(title='When funding cost offsets the net bilateral benefit',xlabel='Assumed funding spread, basis points',ylabel='Combined cost diagnostic, USD');ax.grid(alpha=.2);ax.legend();fig.tight_layout();fig.savefig(out/'funding_break_even.png',dpi=150);plt.close(fig)
    supplement('04_xva','funding break-even analysis',f'''Solve **BCVA net cost + funding spread × discounted positive-exposure annuity = 0** using the same endpoint convention as the validated FVA calculator. Positive BCVA means cost; positive DVA offsets it. The signed root is -BCVA/annuity; a negative root would mean no nonnegative break-even funding spread. Zero annuity makes the root unavailable, rather than zero.

{table(result)}

The CSV curve spans assumed funding spreads from 0 to 200bp. This combined-cost diagnostic is an arithmetic challenge of the existing illustrative components; it is not a complete fair-value adjustment, funding policy, executable credit spread or transaction recommendation. Actual funding/credit overlap and double counting require a consistent valuation framework.

![Funding break-even](funding_break_even.png)
''')
    return dict(scenarios=len(result),roots_bp=result.break_even_funding_bp.tolist())

def pla_deterioration(hpl,rtpl,noise,scales):
    from project5_frtb import spearman_corr,ks_stat,zone_spearman,zone_ks,overall_zone
    rows=[]
    for scale in scales:
        challenged=rtpl+scale*noise
        rho=spearman_corr(pd.Series(hpl),pd.Series(challenged));ks=ks_stat(pd.Series(hpl),pd.Series(challenged))
        rows.append(dict(error_scale=scale,spearman=rho,KS=ks,zone=overall_zone(zone_spearman(rho),zone_ks(ks))))
    return pd.DataFrame(rows)

def pla_extension():
    out=ROOT/'05_frtb_validation';p=pd.read_csv(out/'pla_proxy_series.csv').iloc[-250:]
    h=p.HPL_proxy.to_numpy();rt=p.RTPL_proxy.to_numpy()
    # Fixed independent standardised noise; error magnitude tied to observed HPL SD.
    rng=np.random.default_rng(SEED);z=rng.normal(size=len(h));z=(z-z.mean())/z.std(ddof=1);noise=z*h.std(ddof=1)
    result=pla_deterioration(h,rt,noise,np.arange(0,2.01,.1));result.to_csv(out/'pla_deterioration.csv',index=False)
    pd.DataFrame({'date':p.date.to_numpy(),'noise_USD_at_scale_1':noise}).to_csv(out/'pla_injected_noise.csv',index=False)
    first_red=result.loc[result.zone=='red','error_scale'];red=None if first_red.empty else float(first_red.iloc[0])
    fig,ax=plt.subplots()
    ax.plot(result.error_scale,result.spearman,label='Spearman');ax.plot(result.error_scale,result.KS,label='KS');ax.set(title='PLA sensitivity to injected pricing error',xlabel='Injected error standard deviation / HPL standard deviation',ylabel='Diagnostic statistic');ax.grid(alpha=.2);ax.legend();fig.tight_layout();fig.savefig(out/'pla_deterioration.png',dpi=150);plt.close(fig)
    supplement('05_frtb_validation','how much pricing error changes the PLA zone',f'''Starting from the final 250 out-of-sample HPL/RTPL proxy pairs, add a fixed independent Gaussian pricing-error vector to RTPL. Its sample mean is zero and sample standard deviation equals HPL standard deviation at scale 1. The grid spans scale 0 to 2 in 0.1 steps, seed {SEED}. The first sampled red zone occurs at scale **{red if red is not None else 'not reached'}**. This is the first grid crossing, not an exact or universal threshold; zone changes need not be monotonic for another noise realisation.

{table(result)}

Scale zero reproduces the existing proxy diagnosis. These are deliberately injected errors on real-data-derived P&L proxies; no observed desk failure or regulatory eligibility is established. The shock vector is supplied for audit. Noise is not fitted to actual pricing errors, and one realisation does not quantify threshold uncertainty.

![PLA deterioration](pla_deterioration.png)
''')
    return dict(grid_points=len(result),first_red_error_scale=red)

def main():
    results={}
    for name,fn in [('market_regimes',market_extension),('rate_model_sensitivity',exposure_extension),('saccr_mpor',mpor_extension),('funding_break_even',funding_extension),('pla_deterioration',pla_extension)]:
        results[name]=fn();print('Extension complete:',name,flush=True)
    write_json(ROOT/'extensions_summary.json',results)

if __name__=='__main__':main()
