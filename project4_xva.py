from common import *
import math
sys.path.insert(0,str(ROOT/'vendor'/'xva-calculator'))
from xva_core.xva.cva import CVACalculator
from xva_core.xva.dva import DVACalculator
from xva_core.xva.fva import FVACalculator

def benchmark(epe,ene,t,hc,ho,rc=.4,ro=.4,funding=.005):
    """Scalar independent implementation, exact competing default masses."""
    uc=bc=dva=fva=0.
    for i in range(1,len(t)):
        dt=t[i]-t[i-1]
        cp=math.exp(-hc*t[i-1])-math.exp(-hc*t[i])
        joint=math.exp(-(hc+ho)*t[i-1])-math.exp(-(hc+ho)*t[i])
        uc+=(1-rc)*epe[i]*cp
        bc+=(1-rc)*epe[i]*joint*hc/(hc+ho) if hc+ho else 0
        dva+=(1-ro)*ene[i]*joint*ho/(hc+ho) if hc+ho else 0
        fva+=funding*epe[i]*dt
    return dict(unilateral_CVA=uc,bilateral_CVA=bc,DVA_benefit=dva,BCVA_net_cost=bc-dva,FVA_cost=fva)

def wwr(values,discount,t,hc,ho,beta,recovery=.4):
    surv=np.ones(values.shape[0]);cost=np.zeros(values.shape[0])
    for i in range(1,len(t)):
        dt=t[i]-t[i-1];v=values[:,i];sd=v.std()
        z=(v-v.mean())/sd if sd>0 else np.zeros(len(v))
        intensity=np.exp(beta*np.clip(z,-4,4));intensity*=hc/intensity.mean()
        total=intensity+ho
        mass=surv*(-np.expm1(-total*dt))*intensity/total
        cost+=(1-recovery)*discount[:,i]*np.maximum(v,0)*mass
        surv*=np.exp(-total*dt)
    # Antithetic pairs occupy first and second halves in upstream simulation.
    n=len(cost)//2;pair=(cost[:n]+cost[n:])/2
    return dict(beta=beta,bilateral_CVA=float(cost.mean()),mc_se=float(pair.std(ddof=1)/np.sqrt(n)),terminal_joint_survival=float(surv.mean()))

def main():
    out=directory('04_xva');meta=json.loads((ROOT/'02_counterparty_exposure'/'inputs.json').read_text())
    data=np.load(ROOT/'02_counterparty_exposure'/'exposure_paths.npz');t=data['times'];D=data['discount']
    s=meta['credit_spread_proxy'];own=meta['own_spread_proxy'];hc=s/.6;ho=own/.6
    results=[];recon=[];sens=[]
    for name,key in [('Uncollateralised','uncollateralised'),('CSA','collateralised')]:
        V=data[key];dep=(D*np.maximum(V,0)).mean(axis=0);den=(D*np.maximum(-V,0)).mean(axis=0)
        x=benchmark(dep,den,t,hc,ho)
        lib_cva=CVACalculator(lgd=.6,hazard_rate=hc).calculate(dep,np.ones_like(t),t)
        lib_dva=DVACalculator(lgd=.6,hazard_rate=ho).calculate(den,np.ones_like(t),t)
        lib_fva=FVACalculator(funding_spread=.005).calculate(dep,np.ones_like(t),t)
        uni_dva=benchmark(den,dep,t,ho,hc)['unilateral_CVA']
        results.append(dict(scenario=name,**x,unilateral_DVA=uni_dva))
        for measure,a,b in [('Unilateral CVA',x['unilateral_CVA'],lib_cva),('Unilateral DVA',uni_dva,lib_dva),('FVA',x['FVA_cost'],lib_fva)]:
            recon.append(dict(scenario=name,measure=measure,independent=a,upstream=b,difference=abs(a-b),status='PASS' if abs(a-b)<1e-7 else 'FAIL'))
        for recovery in [.2,.4,.6]:
            for spread_scale in [.5,1,2]:
                q=benchmark(dep,den,t,s*spread_scale/(1-recovery),ho,rc=recovery)
                sens.append(dict(scenario=name,recovery=recovery,credit_spread_scale=spread_scale,**q))
        for fund in [0,.005,.01]:
            sens.append(dict(scenario=name,recovery=.4,credit_spread_scale=1,funding_spread=fund,**benchmark(dep,den,t,hc,ho,funding=fund)))
        # Trapezoid exposure quadrature vs right endpoints, same exact default masses.
        trap=benchmark((dep+np.roll(dep,1))/2,(den+np.roll(den,1))/2,t,hc,ho)
        recon.append(dict(scenario=name,measure='CVA trapezoid vs endpoint (discretisation)',independent=trap['unilateral_CVA'],upstream=x['unilateral_CVA'],difference=abs(trap['unilateral_CVA']-x['unilateral_CVA']),status='WARN'))
    r=pd.DataFrame(results);r.to_csv(out/'xva_attribution.csv',index=False)
    re=pd.DataFrame(recon);re.to_csv(out/'benchmark_reconciliation.csv',index=False)
    pd.DataFrame(sens).to_csv(out/'sensitivities.csv',index=False)
    ww=[]
    for name,key in [('Uncollateralised','uncollateralised'),('CSA','collateralised')]:
        for beta in [0,.5,1]:ww.append(dict(scenario=name,**wwr(data[key],D,t,hc,ho,beta)))
    ww=pd.DataFrame(ww);ww.to_csv(out/'wrong_way_scenarios.csv',index=False)
    fig,ax=plt.subplots()
    r.set_index('scenario')[['unilateral_CVA','bilateral_CVA','DVA_benefit','FVA_cost']].plot.bar(ax=ax,rot=0)
    ax.set(title='XVA attribution - costs and DVA benefit shown positive',ylabel='USD');fig.tight_layout();fig.savefig(out/'attribution.png',dpi=150);plt.close(fig)
    report(out,'Derivatives valuation - CVA, DVA and funding',f'''## Results
{table(r)}

20,000 simulated paths from Project 2, same swaps and CSA. Curve and credit-proxy date {meta['curve_date']}. Counterparty spread proxy {s*10000:.1f}bp; own {own*10000:.1f}bp. Constant hazards spread/(1-recovery); recovery 40%. Moody Baa/Aaa yields minus 20y Treasury are observed **bond-spread proxies**, not single-name CDS or risk-neutral default curves. Mean reversion and historical sigma remain modelling assumptions. Funding spread 50bp is assumed.

## Benchmark reconciliation and time-grid challenge
{table(re)}

The upstream xva-calculator CVA/DVA/FVA classes are used with already pathwise-discounted exposure means and unit discount factors. This preserves E[D E+] rather than multiplying E[D] by E[E+], which generally drops rate/exposure dependence. An independently coded scalar interval loop reconciles the library's endpoint convention. Bilateral CVA and DVA condition on first default: for independent constant hazards, mass_i = (S_joint(t_prev)-S_joint(t_i))*lambda_party/(lambda_c+lambda_o). Positive BCVA is a cost; DVA is shown as a positive benefit. Funding is a standalone unsecured positive-exposure cost illustration, not a complete arbitrage-free additive valuation.

The trapezoid comparison changes exposure quadrature, not default masses. A nonzero difference is retained as WARN; endpoint agreement alone does not validate time discretisation. Market calibration and independent vendor marks remain unavailable.

## Wrong-way risk challenge
{table(ww)}

Assumed path intensity lambda_i = lambda_base * exp(beta*z_i)/cross-sectional mean(exp(beta*z_i)), with z the standardised signed exposure clipped at +/-4. Beta=0 recovers independent first-to-default CVA. Beta>0 raises default intensity in high-exposure states. Pathwise survival evolves with intensities and therefore its unconditional curve can change despite instantaneous mean normalisation. This is a transparent sensitivity, **not calibrated WWR**; terminal joint survival is reported so the change is visible. Monte Carlo SE treats antithetic pairs as independent sampling units. No WWR result should be interpreted as a real counterparty price.

## Findings and remediation
PASS: unilateral CVA/DVA and funding reconcile against the upstream formulas. WARN: broad credit buckets, flat hazard, constant recovery, historical rate volatility and assumed funding; single-curve Treasury valuation; coarse reporting-grid integration. WWR scenarios are assumptions. Obtain OIS/projection curves, market swaption prices, executable single-name CDS and funding curves; refine exposure dates and reconcile to an external engine. MVA/KVA are omitted because no initial-margin or capital funding policy was supplied.

![Attribution](attribution.png)
''')
    assert (re.loc[~re.measure.str.contains('discretisation'),'status']=='PASS').all()
    print('Project 4 complete',flush=True)

if __name__=='__main__':main()
