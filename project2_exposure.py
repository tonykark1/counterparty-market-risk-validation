from common import *
from types import SimpleNamespace
from dataclasses import asdict
sys.path.insert(0,str(ROOT/'vendor'/'counterparty-exposure-engine'))
from src.engine import ExposureEngine
from src.curve import bootstrap_curve
from src.hullwhite import HullWhite
from src.simulate import simulate_paths
from src.portfolio import load_portfolio
from src.csa import CsaTerms
from src.cva import CreditCurve

class HistoricalExposureEngine(ExposureEngine):
    """Reuse upstream valuation/CSA/diagnostics with an explicitly historical sigma.

    No implied swaption surface is loaded or claimed. Mean reversion is an
    assumption; Treasury volatility is a physical-measure proxy for Q sigma.
    """
    def __init__(self,curve,sigma,spread,own_spread,n_paths=20000,a=.1,seed=SEED):
        self.curve=curve;self.csa=CsaTerms(threshold_counterparty=1e6,threshold_own=1e6,mta=1e5,mpor=10/252)
        self.n_paths=n_paths;self.seed=seed;self.quantile=.975;self.antithetic=True;self.recovery=.4
        self.mpor_scenarios_days=(0.,5.,10.,20.,40.)
        self.portfolio=load_portfolio(ROOT/'vendor'/'counterparty-exposure-engine'/'portfolios'/'sample.yaml').resolve(curve)
        self.model=HullWhite(a=a,vol_breaks=np.array([30.]),sigmas=np.array([sigma]),curve=curve)
        self.calibration=SimpleNamespace(model=self.model,rmse_vol_bp=float('nan'))
        self.counterparty_credit=CreditCurve(name='Baa spread proxy',pillars=np.array([30.]),hazards=np.array([spread/.6]),recovery=.4)
        self.own_credit=CreditCurve(name='Aaa spread proxy',pillars=np.array([30.]),hazards=np.array([own_spread/.6]),recovery=.4)
        self._build_grids()
        self.paths=simulate_paths(self.model,self.sim_times,n_paths,seed=seed,antithetic=True)
        self._value_portfolio();self.base_result=self._evaluate(self.csa)

def inputs():
    ts=treasury();last=ts.iloc[-1]
    quotes={float(t):float(last[f'{t} Yr'])/100 for t in [1,2,3,5,7,10,20,30]}
    curve=bootstrap_curve(quotes,as_of=str(ts.index[-1].date()))
    changes=ts['1 Yr'].diff().dropna()/100
    sigma=float(changes.std(ddof=1)*np.sqrt(252))
    joined=pd.concat([fred('DBAA').rename('Baa'),fred('DAAA').rename('Aaa'),ts['20 Yr'].rename('Treasury20')],axis=1).dropna()
    c=joined.iloc[-1];spread=max((c.Baa-c.Treasury20)/100,.0001);own=max((c.Aaa-c.Treasury20)/100,.0001)
    return curve,sigma,spread,own,dict(curve_date=curve.as_of,credit_date=str(joined.index[-1].date()),sigma=sigma,mean_reversion=.1,credit_spread_proxy=spread,own_spread_proxy=own,rate_observations=len(changes)+1,rate_window_start=str(ts.index[0].date()),source_yields=c.to_dict(),recovery=.4,credit_proxy='Moody seasoned Baa/Aaa yields minus 20y Treasury, floored at 1bp; not CDS',volatility_proxy='annualised daily 1y Treasury yield changes, 2023-2025; not implied volatility')

def horizon_average(times,values,horizon):
    """Trapezoidal average ending exactly at the requested horizon.

    Do not retain full-grid boundary weights after truncating a profile.
    """
    times=np.asarray(times,dtype=float);values=np.asarray(values,dtype=float)
    if len(times)==0 or horizon<=times[0]:return float(values[0]) if len(times) else float('nan')
    end=min(float(horizon),float(times[-1]));mask=times<end
    x=np.r_[times[mask],end];y=np.r_[values[mask],np.interp(end,times,values)]
    return float(np.trapezoid(y,x)/(end-times[0]))

def basel_eepe(times,effective_ee,horizon=1.0):
    """One-year effective EPE with the Basel CRE53.13 weights.

    Each effective EE value at t_k is weighted by dt_k = t_k - t_(k-1), the interval
    ending at t_k (a right-endpoint sum), and the sum is divided by min(horizon, maturity).
    The trapezoid rule used before 10 December 2026 gave each interval the mean of its
    two end values. On this book that was 9.3% lower because effective EE jumps at the
    one-year payment date.
    """
    times=np.asarray(times,dtype=float);values=np.asarray(effective_ee,dtype=float)
    if len(times)==0:return float('nan')
    end=min(float(horizon),float(times[-1]))
    if end<=times[0]:return float(values[0])
    mask=times<=end+1e-12
    x=times[mask];y=values[mask]
    if x[-1]<end-1e-12:x=np.r_[x,end];y=np.r_[y,np.interp(end,times,values)]
    return float(np.sum(np.diff(x)*y[1:])/(end-x[0]))

def main():
    out=directory('02_counterparty_exposure');curve,sigma,s,own,meta=inputs();write_json(out/'inputs.json',meta)
    print('Building 20,000-path Hull-White engine',flush=True)
    engine=HistoricalExposureEngine(curve,sigma,s,own)
    b=engine.base_result;t=engine.exposure_times
    profiles={'Netted':b.uncollateralised,'CSA':b.collateralised,'No netting':b.uncollateralised_no_netting}
    rows=[]
    for name,p in profiles.items():
        rows.append(dict(scenario=name,epe=p.epe(),eepe_1y=basel_eepe(t,p.effective_ee,1.0),peak_pfe=p.peak_pfe,max_ee=p.max_ee))
        pd.DataFrame(dict(year=t,ee=p.ee,ene=p.ene,pfe=p.pfe,discounted_ee=p.discounted_ee,discounted_ene=p.discounted_ene,ee_se=p.ee_standard_error,pfe_se=p.pfe_standard_error)).to_csv(out/(name.lower().replace(' ','_')+'_profile.csv'),index=False)
    summary=pd.DataFrame(rows);summary.to_csv(out/'summary.csv',index=False)
    mart=engine.martingale_diagnostics();mtm=engine.mtm_check()
    write_json(out/'martingale.json',{k:v for k,v in mart.items() if k!='detail'})
    pd.DataFrame(mart['detail']).to_csv(out/'martingale_detail.csv',index=False)
    pd.DataFrame(mtm['detail']).to_csv(out/'initial_valuation_reconciliation.csv',index=False)
    scenarios=[]
    for threshold in [0,1e6,5e6]:
        for mpor in [0,5,10,20,40]:
            p,_=engine.rerun_csa(threshold=threshold,mpor_days=mpor,mta=0 if threshold==0 else 1e5)
            scenarios.append(dict(threshold=threshold,mpor_business_days=mpor,epe=p.epe(),peak_pfe=p.peak_pfe))
    scen=pd.DataFrame(scenarios);scen.to_csv(out/'csa_scenarios.csv',index=False)
    conv=pd.DataFrame(engine.convergence_study([1000,5000,20000],horizon=5,n_batches=8))
    # Upstream 'pfe_standard_error' is SE of the eight-run mean, not one run.
    conv=conv.rename(columns={'pfe_std':'single_run_pfe_sd','pfe_standard_error':'eight_run_mean_se'})
    conv.to_csv(out/'mc_convergence.csv',index=False)
    vals=engine._terminate(engine._netted_closeout(engine.csa))
    rawvals=engine._terminate(engine._netted_closeout(engine.csa.without_collateral()))
    np.savez_compressed(out/'exposure_paths.npz',times=t,collateralised=vals,uncollateralised=rawvals,discount=engine.paths.discount[:,engine.report_index])
    trades=[]
    for tr,mark in zip(engine.portfolio.trades,mtm['detail']):
        trades.append(dict(id=tr.trade_id,notional=tr.notional,start=tr.start,end=tr.maturity,direction=1 if tr.direction=='payer' else -1,currency='USD',mtm=mark['analytic'],fixed_rate=tr.fixed_rate))
    write_json(out/'portfolio.json',trades)
    checks=[dict(check='Initial marks vs closed form (bp notional)',value=mtm['max_error_bp_notional'],limit=.1,status='PASS' if mtm['max_error_bp_notional']<.1 else 'FAIL'),dict(check='Martingale mean absolute error (bp)',value=mart['mean_abs_error_bp'],limit=5,status='PASS' if mart['mean_abs_error_bp']<5 else 'FAIL'),dict(check='Netting EPE exceeds standalone sum',value=int(b.uncollateralised.epe()>b.uncollateralised_no_netting.epe()),limit=0,status='PASS' if b.uncollateralised.epe()<=b.uncollateralised_no_netting.epe() else 'FAIL')]
    ch=pd.DataFrame(checks);ch.to_csv(out/'validation.csv',index=False)
    chart(out/'exposure.png','Netting and collateral - exposure profiles',t,{name:p.ee for name,p in profiles.items()},'Expected exposure, USD')
    report(out,'Counterparty risk - Hull-White exposure',f'''Eight assumed USD swaps, $1.085bn gross notional, inherited from the starting portfolio. The book is illustrative; all Treasury curve observations are real. Curve date {meta['curve_date']}. Upstream curve bootstrap, exact joint state/integral simulation, swap valuation, CSA, netting and diagnostic routines are reused through HistoricalExposureEngine.

## Results
{table(summary)}

## Validation
{table(ch)}

Independent analytic initial trade marks are reconciled to simulated t=0 marks. Discounted bond martingale results are supplied for every tested pair. These are implementation checks, not independent vendor price validation. Inspect errors relative to Monte Carlo standard errors as well as the 5bp average threshold; individual pairs can have larger noise.

## Methodology and assumptions
Treasury par yields are bootstrapped to discount factors, not treated as zero rates. Single-curve Treasury discount/projection is a proxy; actual USD swaps require OIS and appropriate projection/market conventions. Hull-White sigma = {sigma:.6f} rate units/sqrt(year), from 2023-2025 daily 1y Treasury changes. Mean reversion 0.10/year is assumed. This is **historical-proxy calibration**, not a fit to risk-neutral swaption prices. No illustrative swaption grid enters this run. Recovery 40%; corporate spread proxies used only for attached XVA calculations.

Netting occurs before CSA. Symmetric $1m threshold, $100k MTA, 10-business-day MPOR; 20,000 antithetic paths, seed {SEED}. Horizon grid includes payments, resets and MPOR lookbacks. PFE confidence 97.5%. EPE is the trapezoidal time average over full life; EEPE is a running-maximum average over year one. CSA scenarios sweep thresholds and MPOR using common paths. Replacement-cost exposures exclude settlement cash flows inside the closeout window.

## Monte Carlo convergence
{table(conv)}

Eight independent seeds per size. single_run_pfe_sd estimates dispersion of one run; eight_run_mean_se = SD/sqrt(8) is precision of the mean across runs. The upstream description conflated them; labels here are corrected. A finite study need not decline monotonically. Increase independent batches before making a convergence-rate claim.

## Limitations and remediation
One factor cannot represent independent curve twists. Historical sigma and assumed mean reversion do not identify a market price of risk. No real trade book, OIS curve or licensed option surface was supplied. Validate with independent pricing, actual CSA terms and a market swaption surface before using for transaction decisions. 252 business days is a modelling year convention; regulatory SA-CCR uses 250 in Project 3.

![Exposure](exposure.png)
''')
    print('Project 2 complete',flush=True)

if __name__=='__main__':main()
