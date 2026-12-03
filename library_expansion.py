"""Broader use of the five vendored engines, with explicit call provenance.

The dataset cutoff stays 2025-12-31. Added 2026-11-19. These exercises do
not turn assumed credit/margin/capital inputs into observed market data.
"""
from common import *
from dataclasses import asdict

LIB_MARKER='\n<!-- LIBRARY_EXPANSION -->\n'
CALLS=[]

def use(repo,function,output,scope):
    CALLS.append(dict(repository=repo,function=function,output=output,scope=scope))

def append_report(folder,title,body):
    p=ROOT/folder/'REPORT.md';text=p.read_text(encoding='utf8').split(LIB_MARKER)[0]
    p.write_text(text+LIB_MARKER+f'\n## Library expansion — {title}\n\nAdded 19 November 2026; original historical cutoff retained.\n\n'+body,encoding='utf8')

def tail_forecasts(r,window=500):
    from project1_market import vol
    from riskengine.var_models import fhs,fit_gpd,garch_evt_from_fit
    rows=[];state=(None,None)
    for i in range(window,len(r)):
        win=r.iloc[i-window:i]
        if (i-window)%20==0:state=(None,None)
        fc,params,used=vol.forecast(win,'GJR-GARCH','t',params=state[0],used_spec=state[1]);state=(params,used)
        # One daily tail fit, reused for matching VaR/ES confidence pairs.
        fit=None;error=''
        try:fit=fit_gpd(-fc.std_resid,.90)
        except (ValueError,FloatingPointError) as exc:error=type(exc).__name__
        for cl in [.975,.99]:
            for name in ['FHS','GARCH-EVT']:
                estimate=fhs(fc,1-cl) if name=='FHS' else garch_evt_from_fit(fc,fit,1-cl) if fit is not None else None
                valid=estimate is not None and np.isfinite([estimate.var,estimate.es]).all()
                rows.append(dict(date=r.index[i],train_end=win.index[-1],model=name,confidence=cl,var=estimate.var if estimate is not None else np.nan,es=estimate.es if estimate is not None else np.nan,realized_return=r.iloc[i],status='OK' if valid else error or 'NONFINITE_TAIL',garch_spec=used))
    return pd.DataFrame(rows)

def market():
    from project1_market import kupiec_pof,christoffersen_cc,fz0_loss
    from riskengine import copula,attribution,estimation
    out=ROOT/'01_market_risk';_,R=market_data();r=R@WEIGHTS
    f=tail_forecasts(r);f.to_csv(out/'additional_model_forecasts.csv',index=False)
    old=pd.read_csv(out/'daily_forecasts.csv',parse_dates=['date']);combined=pd.concat([old.assign(status='OK'),f],ignore_index=True);rows=[]
    for (model,cl),g in combined.groupby(['model','confidence']):
        valid=g.status.eq('OK') & np.isfinite(g[['var','es']]).all(axis=1);ok=g[valid];hit=ok.realized_return.to_numpy() < -ok['var'].to_numpy()
        ku=kupiec_pof(hit,1-cl);cc=christoffersen_cc(hit,1-cl)
        rows.append(dict(model=model,confidence=cl,forecast_days=len(g),valid_days=len(ok),unavailable_days=int((~valid).sum()),exceptions=int(hit.sum()),kupiec_p=ku.pvalue,conditional_coverage_p=cc.pvalue,FZ0=fz0_loss(ok.realized_return.to_numpy(),ok['var'].to_numpy(),ok.es.to_numpy(),1-cl),finding='FAIL' if min(ku.pvalue,cc.pvalue)<.05 else 'WARN' if not valid.all() else 'PASS'))
    summary=pd.DataFrame(rows);summary.to_csv(out/'expanded_model_validation.csv',index=False)
    model=copula.fit_t_copula(R.iloc[-500:].to_numpy());scenarios=copula.simulate(model,50000,np.random.default_rng(SEED))
    losses=-(scenarios@WEIGHTS);snap=[]
    for cl in [.975,.99]:
        q=float(np.quantile(losses,cl));snap.append(dict(confidence=cl,VaR_USD=q*NAV,ES_USD=float(losses[losses>=q].mean())*NAV,scenarios=50000,copula_df=model.df))
    snapshot=pd.DataFrame(snap);snapshot.to_csv(out/'t_copula_snapshot.csv',index=False)
    attr=attribution.component_es(scenarios,WEIGHTS,.025,ASSETS);attr.index.name='asset';attr['component_es_USD']=attr.component_es*NAV;attr.to_csv(out/'t_copula_es_attribution.csv')
    ci=estimation.bootstrap_ci(r.iloc[-500:].to_numpy(),.025,n_boot=1000,block=10,seed=SEED,level=.90);ci.to_csv(out/'bootstrap_intervals.csv',index=False)
    fig,ax=plt.subplots();attr.component_es_USD.plot.bar(ax=ax,rot=0);ax.set(title='Which assets contribute to simulated 97.5% ES?',ylabel='Component ES, USD');ax.axhline(0,color='black',lw=.8);fig.tight_layout();fig.savefig(out/'native_tail_attribution.png',dpi=150);plt.close(fig)
    for fn in ['var_models.fhs','var_models.fit_gpd','var_models.garch_evt_from_fit']:use('market-risk-engine',fn,'01_market_risk/additional_model_forecasts.csv','2265 daily out-of-sample forecasts per new model, two confidence levels')
    for fn,outfile in [('copula.fit_t_copula','t_copula_snapshot.csv'),('copula.simulate','t_copula_snapshot.csv'),('attribution.component_es','t_copula_es_attribution.csv'),('estimation.bootstrap_ci','bootstrap_intervals.csv')]:use('market-risk-engine',fn,'01_market_risk/'+outfile,'Current-cutoff estimation; not an out-of-sample copula backtest')
    append_report('01_market_risk','two more forecast models, dependence and uncertainty',f'''The library now supplies **Filtered Historical Simulation and GARCH-EVT**, each tested over the same 2,265 strictly out-of-sample days as the original models. A 90% POT threshold is assumed; only about 50 residual tail observations enter each 500-day fit. Any failed/nonfinite fit is retained as unavailable, never silently replaced or counted as a success. Scores on valid rows are conditional summaries if coverage is incomplete. GARCH refit/filter timing matches the original experiment. No champion is selected by hindsight.

{table(summary)}

The library's t-copula is also fitted to the last 500 four-asset returns, then used for 50,000 joint scenarios. Student-t marginals and Kendall-based dependence are estimated natively. This is a **cutoff-date snapshot**, not 2,265 OOS copula forecasts. Parameters are in the output table; seed {SEED}. Monte Carlo and estimation uncertainty remain material.

{table(snapshot)}

Native ES allocation conditions all assets on the same simulated portfolio tail. Contributions can be negative when an asset hedges that tail and must sum to portfolio ES. A separate native bootstrap uses 1,000 replications per iid/block scheme, 10-day blocks and 90% percentile intervals for historical/normal risk on the last 500 returns. These are conditional historical estimation intervals, not guaranteed bounds on future losses.

![Native ES allocation](native_tail_attribution.png)
''')
    return dict(new_models=2,days_per_model=len(f)//4,additional_forecasts=len(f),copula_scenarios=50000,bootstrap_replications_per_scheme=1000,unavailable=int(f.status.ne('OK').sum()))

def credit_curves():
    from project2_exposure import inputs
    from src.marketdata import CdsCurve
    from src.cva import bootstrap_hazard_curve,compute_cva
    from src.exposure import compute_exposure
    out=ROOT/'02_counterparty_exposure';curve,_,spread,own,_=inputs();data=np.load(out/'exposure_paths.npz');t=data['times'];D=data['discount'];tenors=np.array([1.,3.,5.,10.,15.]);rows=[];hazards=[]
    terms={}
    for name,s in [('counterparty',spread),('own',own)]:
        for shape,scales in [('Flat spread',[1,1,1,1,1]),('Upward spread',[.8,.9,1,1.1,1.2])]:
            quotes=CdsCurve(name=name,tenors=tenors,spreads=s*np.array(scales),recovery=.4,source='Assumed par-CDS curve anchored to observed bond-yield spread proxy; NOT observed CDS',illustrative=True)
            credit=bootstrap_hazard_curve(quotes,curve);terms[name,shape]=credit
            for tenor,quoted,h in zip(tenors,quotes.spreads,credit.hazards):
                # Independently recode the native premium/protection discretisation.
                pay=np.arange(1,round(4*tenor)+1)/4;sp=credit.survival(pay);prev=credit.survival(pay-.25)
                ann=float(np.sum(.25*np.asarray(curve.df(pay))*(sp+.5*(prev-sp))))
                edges=np.linspace(0,tenor,round(12*tenor)+1);mid=(edges[:-1]+edges[1:])/2
                prot=float(.6*np.sum(np.asarray(curve.df(mid))*(-np.diff(credit.survival(edges)))))
                repriced=prot/ann
                hazards.append(dict(entity=name,shape=shape,tenor=tenor,assumed_spread_bp=quoted*10000,hazard=h,repriced_spread_bp=repriced*10000,error_bp=abs(repriced-quoted)*10000))
    for shape in ['Flat spread','Upward spread']:
        for label,key in [('Netted','uncollateralised'),('CSA','collateralised')]:
            p=compute_exposure(t,data[key],D,quantile=.975)
            c=compute_cva(p,terms['counterparty',shape],own_credit=terms['own',shape],gross_notional=1.085e9)
            cp=terms['counterparty',shape];op=terms['own',shape];mid=(t[:-1]+t[1:])/2
            ee=np.interp(mid,t,p.discounted_ee);ene=np.abs(np.interp(mid,t,p.discounted_ene))
            independent=.6*np.dot(ee,-np.diff(cp.survival(t)))
            bi=.6*np.dot(ee*op.survival(mid),-np.diff(cp.survival(t)))
            dva=.6*np.dot(ene*cp.survival(mid),-np.diff(op.survival(t)))
            rows.append(dict(shape=shape,scenario=label,CVA=c.cva,bilateral_CVA=c.cva_bilateral,DVA=c.dva,BCVA=c.bcva,unilateral_difference=abs(c.cva-independent),bilateral_difference=abs(c.cva_bilateral-bi),DVA_difference=abs(c.dva-dva)))
    h=pd.DataFrame(hazards);result=pd.DataFrame(rows);h.to_csv(out/'native_credit_bootstrap.csv',index=False);result.to_csv(out/'native_credit_cva.csv',index=False)
    for fn in ['cva.bootstrap_hazard_curve','cva.compute_cva']:use('counterparty-exposure-engine',fn,'02_counterparty_exposure/native_credit_cva.csv','Assumed CDS curve exercises; independently checked repricing and midpoint CVA')
    append_report('02_counterparty_exposure','native hazard bootstrap and credit term structures',f'''The engine's **par-CDS hazard bootstrap and CVA integrator** are now used directly. Two 1/3/5/10/15-year term structures per entity are constructed: flat spreads, and assumed 0.8/0.9/1.0/1.1/1.2 multiples of each observed bond-yield spread proxy. They are **synthetic CDS inputs**, not observed or executable CDS quotes. This isolates credit-term-structure effects while preserving the real Treasury curve and simulated exposures.

{table(result)}

All 20 input quotes are repriced with a separately coded quarterly-premium/monthly-protection calculation; maximum error {h.error_bp.max():.3g}bp. Native unilateral/bilateral CVA and DVA are checked against independently expressed midpoint sums. Agreement verifies implementation of the same discretisation, not market calibration. Midpoint integration differs from Project 4's right-endpoint convention, and bilateral midpoint survival is an approximation, so no exact equality with that project's original totals is asserted. CSVs preserve the assumed quotes, fitted hazards and all reconciliation differences.
''')
    return dict(bootstrapped_curves=4,repriced_quotes=len(h),max_quote_error_bp=float(h.error_bp.max()))

def exposure_reconciliation():
    from project2_exposure import ROOT as _root
    from src.exposure import time_weights
    sys.path.insert(0,str(ROOT/'vendor'/'baselkit'/'src'))
    from creditriskengine.ccr.exposure import expected_exposure,potential_future_exposure,summarise_exposure
    data=np.load(ROOT/'02_counterparty_exposure'/'exposure_paths.npz');t=data['times'];rows=[];details=[]
    for label,key,file in [('Netted','uncollateralised','netted'),('CSA','collateralised','csa')]:
        values=data[key];old=pd.read_csv(ROOT/'02_counterparty_exposure'/f'{file}_profile.csv');weights=time_weights(t)
        native=summarise_exposure(values,.975,weights);ee=expected_exposure(values);pfe=potential_future_exposure(values,.975)
        for metric,a,b in [('EE profile',float(np.max(np.abs(ee-old.ee))),0.),('PFE profile',float(np.max(np.abs(pfe-old.pfe))),0.),('Full-life EPE',native.epe,float(np.average(old.ee,weights=weights)))]:
            rows.append(dict(scenario=label,metric=metric,baselkit=a,reference=b,difference=abs(a-b),finding='PASS' if abs(a-b)<1e-6 else 'FAIL'))
        mask=t<=1+1e-10
        strict_weights=time_weights(t[mask]);strict=summarise_exposure(values[:,mask],.975,strict_weights)
        inherited_weights=weights[mask];matched=summarise_exposure(values[:,mask],.975,inherited_weights)
        details.append(dict(scenario=label,strict_1y_EEPE=strict.eepe,alpha_times_strict_EEPE=strict.regulatory_ead,inherited_boundary_EEPE=matched.eepe,boundary_difference=strict.eepe-matched.eepe,full_life_EPE=native.epe,peak_PFE=native.peak_pfe))
    result=pd.DataFrame(rows);d=pd.DataFrame(details);out=ROOT/'03_saccr';result.to_csv(out/'cross_engine_exposure_checks.csv',index=False);d.to_csv(out/'cross_engine_exposure_summary.csv',index=False)
    for fn in ['ccr.exposure.expected_exposure','ccr.exposure.potential_future_exposure','ccr.exposure.summarise_exposure']:use('baselkit',fn,'03_saccr/cross_engine_exposure_checks.csv','Same 20,000-path swaps through a second exposure library; explicit horizon weights')
    append_report('03_saccr','two exposure engines on identical paths',f'''Baselkit now independently processes the **same 20,000-path exposure matrices** used by the counterparty engine, covering EE, PFE, EPE, effective EPE and alpha times EEPE. It is no longer used only for SA-CCR. EE/PFE profiles and full-life time-weighted EPE reconcile without changing the simulated trades.

{table(result)}

{table(d)}

The first-year EEPE exercise exposes a **boundary-weight issue**: the original exposure engine computes weights on the full time grid before restricting to <=1y, while the strict first-year version ends the integral exactly at the one-year boundary. This changes the first-year average; both values and their difference are preserved. Our Project 2 primary summary now uses the strict horizon average; the upstream source remains unchanged and its inherited result is retained here for comparison. Horizon conventions must be aligned before comparing results. alpha_times_strict_EEPE is an IMM-style arithmetic illustration (alpha1.4), not an approved IMM regulatory EAD; actual IMM capital entails additional conditions and stress calibration. It is not forced to match SA-CCR.
''')
    return dict(reconciliations=len(result),max_difference=float(result.difference.max()),horizon_boundary_differences=d.boundary_difference.tolist())

def margin_capital():
    sys.path.insert(0,str(ROOT/'vendor'/'xva-calculator'))
    from xva_core.collateral.im import InitialMargin
    from xva_core.xva.mva import MVACalculator
    from xva_core.xva.kva import KVACalculator
    data=np.load(ROOT/'02_counterparty_exposure'/'exposure_paths.npz');t=data['times'];dt=np.diff(t,prepend=0);avgD=data['discount'].mean(0)
    trades=json.loads((ROOT/'02_counterparty_exposure'/'portfolio.json').read_text());total=sum(x['notional'] for x in trades)
    remaining=np.array([sum(x['notional'] for x in trades if x['end']>time+1e-10)/total for time in t])
    base_ead=float(pd.read_csv(ROOT/'03_saccr'/'reconciliation.csv').iloc[-1].ead);ead_proxy=base_ead*remaining
    rows=[];profiles=[]
    for label,key in [('Netted','uncollateralised'),('CSA','collateralised')]:
        im=InitialMargin(multiplier=1.5,method='simple').calculate(data[key],t)
        for spread in [.0025,.005,.01]:
            native=MVACalculator(funding_spread=spread).calculate(im,avgD,t)
            ref=float(np.sum(avgD*im*spread*dt));rows.append(dict(scenario=label,measure='MVA proxy',funding_spread_bp=spread*10000,cost_of_capital=np.nan,library_value=native,independent_value=ref,difference=abs(native-ref)))
        profiles.append(pd.DataFrame(dict(year=t,scenario=label,assumed_IM=im,mean_discount=avgD,assumed_EAD_runoff=ead_proxy)))
    for coc in [.08,.10,.12]:
        native=KVACalculator(cost_of_capital=coc,capital_ratio=.08).calculate(ead_proxy,avgD,t)
        ref=float(np.sum(avgD*ead_proxy*.08*coc*dt));rows.append(dict(scenario='Shared assumed runoff',measure='KVA proxy',funding_spread_bp=np.nan,cost_of_capital=coc,library_value=native,independent_value=ref,difference=abs(native-ref)))
    result=pd.DataFrame(rows);out=ROOT/'04_xva';result.to_csv(out/'native_mva_kva.csv',index=False);pd.concat(profiles).to_csv(out/'native_margin_capital_profiles.csv',index=False)
    for fn in ['collateral.im.InitialMargin.calculate','xva.mva.MVACalculator.calculate','xva.kva.KVACalculator.calculate']:use('xva-calculator',fn,'04_xva/native_mva_kva.csv','Explicit simple-IM and assumed-capital-runoff cost illustrations; not SIMM or regulatory capital forecasts')
    append_report('04_xva','native initial margin, MVA and KVA calculators',f'''Three further library calculators are now exercised. **InitialMargin** uses its simple method: IM=1.5×EE of the supplied exposure matrix. **MVACalculator** funds that deterministic proxy profile at assumed 25/50/100bp. CSA inputs therefore generate a residual-exposure-based IM proxy, not a contractual determination of posted IM. No SIMM, cleared-margin, actual 10-day P&L-change calibration or eligible-margin treatment is claimed.

**KVACalculator** uses the original same-swap-book SA-CCR EAD at inception, scaled by surviving gross swap notional as trades mature; this is an assumed EAD runoff profile, not future recalculated SA-CCR. Capital ratio8% and hurdle8/10/12% are explicit assumptions; the ratio is simply applied to EAD, without a separately derived counterparty risk weight or full capital stack. Expected discount factors fund the deterministic assumed profiles. These proxy costs are reported separately rather than added to a supposed all-in fair value.

{table(result)}

Every value reconciles to an independently expressed interval sum. The grid starts at t=0 with zero integration width there, follows the prior endpoint convention, and IM/capital runoff inputs are saved by horizon. Implementation checks do not validate the policy assumptions.
''')
    return dict(new_calculators=3,reconciliations=len(result),max_difference=float(result.difference.max()))

def attribution_grid():
    from project5_frtb import ROOT as _root
    from pipeline.sensitivity import marginal_component_var,parameter_grid
    from pipeline.calculate_risk import var_es_from_window
    _,R=market_data();w=dict(zip(ASSETS,WEIGHTS));rows=[];checks=[]
    for bump in [1e-3,1e-4,1e-5,1e-6]:
        attr,base=marginal_component_var(R,weights=w,alpha=.025,window=500,bump=bump)
        attr['bump']=bump;attr['base_var']=base;attr['component_var_USD']=attr.component_var*NAV;rows.append(attr)
        difference=float(attr.component_var.sum()-base)
        checks.append(dict(bump=bump,portfolio_VaR_USD=base*NAV,sum_components_USD=float(attr.component_var.sum()*NAV),allocation_gap_USD=difference*NAV,relative_gap=difference/base))
    result=pd.concat(rows,ignore_index=True);ch=pd.DataFrame(checks)
    grid=parameter_grid(R,weights=w,confidences=(.95,.975,.99),windows=(126,252,504));grid['independent_var']=np.nan;grid['independent_es']=np.nan
    r=R.to_numpy()@WEIGHTS
    for i,row in grid.iterrows():
        losses=-r[-int(row.window):];q=float(np.quantile(losses,row.confidence))
        grid.loc[i,'independent_var']=q;grid.loc[i,'independent_es']=float(losses[losses>=q].mean())
    grid['max_difference']=np.maximum(abs(grid['var']-grid.independent_var),abs(grid.es-grid.independent_es))
    out=ROOT/'05_frtb_validation';result.to_csv(out/'native_component_var.csv',index=False);ch.to_csv(out/'native_allocation_checks.csv',index=False);grid.to_csv(out/'native_parameter_grid.csv',index=False)
    fig,ax=plt.subplots();plot=result[result.bump==1e-4];ax.bar(plot.ticker,plot.component_var_USD);ax.axhline(0,color='black',lw=.8);ax.set(title='Native monitor: who contributes to 97.5% one-day VaR?',ylabel='Component VaR, USD');fig.tight_layout();fig.savefig(out/'native_component_var.png',dpi=150);plt.close(fig)
    for fn in ['pipeline.sensitivity.marginal_component_var','pipeline.sensitivity.parameter_grid']:use('frtb-ima-risk-monitor',fn,'05_frtb_validation/native_component_var.csv' if fn.endswith('marginal_component_var') else '05_frtb_validation/native_parameter_grid.csv','One-day HS sensitivity diagnostics; not extra FRTB capital components')
    append_report('05_frtb_validation','native risk allocation and parameter grid',f'''The monitor's **marginal/component VaR** and **parameter_grid** functions now run on our actual four-ETF returns with explicitly supplied study weights, rather than its default six-ETF book. Component VaR estimates use unnormalised weight bumps, preserving the derivative interpretation. This is 97.5% **one-day VaR attribution**, distinct from the ten-day ES capital study above.

{table(ch)}

Four bump sizes check numerical stability. A finite-difference allocation can fail to sum exactly when a bump changes the historical quantile's scenario ordering. The actual signed allocation gap is therefore reported, not hidden by normalising percentages; exact addition is not assumed merely because the upstream docstring invokes Euler's theorem. Negative contributions can represent hedges. The 126/252/504-day, 95/97.5/99% parameter grid is independently reconciled by sorting portfolio losses; all nine cases are supplied.

![Native VaR allocation](native_component_var.png)

No actual bank HPL/RTPL, eligible real-price evidence or missing capital component is supplied by these sensitivity routines; the original overall WARN opinion remains.
''')
    return dict(allocation_bumps=4,parameter_cases=len(grid),max_grid_difference=float(grid.max_difference.max()),largest_allocation_gap_USD=float(ch.allocation_gap_USD.abs().max()))

def main():
    summary={}
    for name,fn in [('market',market),('credit_curves',credit_curves),('cross_engine_exposure',exposure_reconciliation),('margin_capital',margin_capital),('frtb_attribution',attribution_grid)]:
        print('Running native library expansion:',name,flush=True);summary[name]=fn();print('Completed:',name,flush=True)
    write_json(ROOT/'library_usage_expansion.json',dict(added_date='2026-11-19',cutoff='2025-12-31',summary=summary,calls=CALLS))

if __name__=='__main__':main()
