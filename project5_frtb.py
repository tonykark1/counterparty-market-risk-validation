from common import *
from scipy import stats
sys.path.insert(0,str(ROOT/'vendor'/'frtb-ima-risk-monitor'))
from pipeline.calculate_risk import var_es_from_window
from pipeline.pla import spearman_corr,ks_stat,zone_spearman,zone_ks,overall_zone

LH=np.array([10,10,20,10])  # Illustrative ETF-factor mapping, gold given 20 days.

def es(losses,cl=.975):
    q=np.quantile(losses,cl);return float(np.mean(losses[losses>=q]))

def lh_es(pnl,weights=WEIGHTS,horizons=LH):
    """Nested liquidity buckets; pnl already consists of 10-day shocks."""
    base=es(-(pnl@weights));terms=[base*base];prev=10;rows=[dict(horizon=10,subset_es=base,variance_term=base*base)]
    for horizon in [20,40,60,120]:
        mask=horizons>=horizon
        e=es(-(pnl[:,mask]@weights[mask])) if mask.any() else 0.
        term=e*e*(horizon-prev)/10;terms.append(term);rows.append(dict(horizon=horizon,subset_es=e,variance_term=term));prev=horizon
    return float(np.sqrt(sum(terms))),rows

def rfet(dates,asof):
    """Frequency screen only. Price eligibility is a separate evidence gate."""
    days=pd.date_range(asof-pd.Timedelta(days=364),asof,freq='D')
    idx=pd.DatetimeIndex(dates).normalize().unique()
    counts=pd.Series(1,index=idx).reindex(days,fill_value=0)
    n=int(counts.sum());minimum_90=int(counts.rolling(90,min_periods=90).sum().dropna().min())
    eligible_frequency=(n>=100) or (n>=24 and minimum_90>=4)
    return dict(observations=n,min_observations_90d=minimum_90,frequency_pass=eligible_frequency)

def main():
    out=directory('05_frtb_validation');prices,R=market_data();r=R@WEIGHTS
    pnl10=R.rolling(10).sum().dropna() # frozen initial dollar sensitivities, additive approximation
    current=pnl10.iloc[-250:];full,terms=lh_es(current.to_numpy())
    reduced=WEIGHTS.copy();reduced[2:]=0
    red_current,_=lh_es(current.to_numpy(),reduced)
    stress=[]
    for i in range(250,len(pnl10)+1):
        win=pnl10.iloc[i-250:i];v,_=lh_es(win.to_numpy(),reduced)
        stress.append(dict(start=win.index[0],end=win.index[-1],reduced_ES=v))
    st=pd.DataFrame(stress);worst=st.loc[st.reduced_ES.idxmax()]
    ratio=max(1,float(worst.reduced_ES/red_current));stress_scaled=full*ratio
    pd.DataFrame(terms).to_csv(out/'liquidity_horizon_terms.csv',index=False)
    st.to_csv(out/'stress_window_search.csv',index=False)
    # Direct cross-check of upstream daily HS kernel.
    up_v,up_e=var_es_from_window(r.iloc[-500:].to_numpy(),alpha=.025)
    kernel_error=abs(up_e-es(-r.iloc[-500:].to_numpy()))
    # RTPL proxy: genuinely prior-window coefficients for each daily forecast.
    x=R[['SPY','TLT']].to_numpy();y=r.to_numpy();pred=[]
    for i in range(252,len(R)):
        design=np.column_stack([np.ones(252),x[i-252:i]])
        beta=np.linalg.lstsq(design,y[i-252:i],rcond=None)[0]
        pred.append(dict(date=R.index[i],train_end=R.index[i-1],HPL_proxy=y[i]*NAV,RTPL_proxy=float(np.r_[1,x[i]]@beta)*NAV))
    pla=pd.DataFrame(pred);pla.to_csv(out/'pla_proxy_series.csv',index=False)
    a=pla.iloc[-250:];h=pd.Series(a.HPL_proxy);rt=pd.Series(a.RTPL_proxy)
    rho=spearman_corr(h,rt);ks=ks_stat(h,rt);zone=overall_zone(zone_spearman(rho),zone_ks(ks))
    # Positive control and omitted-factor challenge use the same held-out dates.
    diagnostics=[]
    for name,rtpl in [('Full-factor identity control',h),('OOS two-factor proxy',rt),('Deliberate omitted-factor failure',pd.Series(R.loc[a.date,'TLT'].to_numpy()*NAV*.3))]:
        rh=spearman_corr(h,rtpl);k=ks_stat(h,rtpl)
        diagnostics.append(dict(scenario=name,spearman=rh,KS=k,zone=overall_zone(zone_spearman(rh),zone_ks(k))))
    pl=pd.DataFrame(diagnostics);pl.to_csv(out/'pla_diagnostics.csv',index=False)
    freq=[];asof=prices.index[-1]
    for asset in ASSETS:
        dates=prices.index[prices[asset].notna()];freq.append(dict(factor=asset,**rfet(dates,asof),price_eligibility='UNVERIFIED',finding='WARN'))
    sparse=prices.index[-250:][::25]
    freq.append(dict(factor='Controlled sparse factor (injected)',**rfet(sparse,asof),price_eligibility='TEST INPUT',finding='FAIL'))
    fr=pd.DataFrame(freq);fr.to_csv(out/'risk_factor_eligibility.csv',index=False)
    f=pd.read_csv(ROOT/'01_market_risk'/'daily_forecasts.csv',parse_dates=['date']);hs=f[(f.model=='HS')&(f.confidence==.99)].iloc[-250:]
    count=int((hs.realized_return < -hs['var']).sum());zonebt='green' if count<=4 else 'amber' if count<=9 else 'red'
    finds=pd.DataFrame([
        dict(id='V01',status='PASS' if kernel_error<1e-12 else 'FAIL',finding='Upstream HS ES matches independent loss-tail calculation',evidence=f'absolute difference {kernel_error:.3g}',remediation='Retain kernel reconciliation'),
        dict(id='V02',status='PASS',finding='Nested liquidity-horizon aggregation implemented',evidence=f'10-day ES {terms[0]["subset_es"]*NAV:,.0f}; LH ES {full*NAV:,.0f}',remediation='Replace ETF mapping with actual risk-factor sensitivity mapping'),
        dict(id='V03',status='PASS' if red_current/full>=.75 else 'FAIL',finding='Reduced-factor ES coverage screen',evidence=f'current reduced/full {red_current/full:.3%}',remediation='Expand reduced factors if below 75%; monitor over time'),
        dict(id='V04',status='WARN',finding='PLA uses OOS ETF P&L proxies',evidence=f'proxy zone {zone}, rho {rho:.4f}, KS {ks:.4f}',remediation='Obtain independent front-office HPL and risk-engine RTPL'),
        dict(id='V05',status='WARN',finding='Real-price eligibility evidence unavailable',evidence='Daily closes pass frequency screens; executable/traded status unverified',remediation='Obtain transaction/committed quote evidence and factor mapping'),
        dict(id='V06',status='FAIL',finding='Injected sparse risk factor fails frequency screen',evidence=f'{fr.iloc[-1].observations} observations in trailing year',remediation='Treat as NMRF; source eligible observations or quantify stress charge'),
        dict(id='V07',status='PASS' if count<=4 else 'WARN' if count<=9 else 'FAIL',finding='Latest 250-day 99% HS VaR diagnostic',evidence=f'{count} exceptions, {zonebt}',remediation='Review exceptions and full-history clustering in Project 1'),
        dict(id='V08',status='WARN',finding='Full regulatory IMA capital and approval not established',evidence='No NMRF stress capital, default risk charge, desk aggregation or regulator approval',remediation='Implement missing capital components and jurisdiction-specific rules')])
    finds.to_csv(out/'findings.csv',index=False)
    write_json(out/'metrics.json',dict(current_ES10_USD=terms[0]['subset_es']*NAV,LH_ES_USD=full*NAV,reduced_current_ES_USD=red_current*NAV,stress_ES_USD=float(worst.reduced_ES)*NAV,stress_start=str(worst.start.date()),stress_end=str(worst.end.date()),stress_scaling_ratio=ratio,stress_scaled_ES_USD=stress_scaled*NAV,HS_VaR99_exceptions_250=count,PLA_proxy_zone=zone,liquidity_horizons=dict(zip(ASSETS,LH.tolist()))))
    chart(out/'pla.png','P&L attribution proxy: final 250 days',a.date,{'HPL proxy':a.HPL_proxy,'OOS RTPL proxy':a.RTPL_proxy},'Daily P&L, USD')
    report(out,'FRTB — model validation and challenge',f'''## Opinion
**WARN — research testing environment; IMA eligibility and regulatory compliance are not established.** Numerical checks can pass while data-evidence and full-capital requirements remain unresolved. An injected sparse-factor case deliberately fails. It is not a claim that an observed ETF failed eligibility.

## Findings
{table(finds)}

## Expected Shortfall, liquidity horizons and stress
Daily frozen-dollar P&L approximation on the same $10m ETF portfolio; ten-day shocks are sums of ten observed daily simple returns. This retains overlapping shocks and is an additive sensitivity approximation, not exact buy-and-hold full revaluation. ES 97.5% uses the worst empirical tail in the last 250 ten-day shocks. Overlap reduces effective sample size. LHs: SPY/TLT/FXE 10 days, GLD 20 days, **illustrative mapping of ETF proxies**; no formal regulatory risk-factor classification claimed.

Nested buckets implement ES_LH = sqrt(ES_10(full)^2 + sum_j ES_10(factors with LH>=LH_j)^2 * (LH_j-LH_(j-1))/10). This preserves dependence within each restricted factor set; it replaces the starting monitor's weighted sum of standalone scaled ES. Unused 40/60/120-day terms are zero. Ten-day shocks are observed directly; no extra sqrt(10) is applied.

Current LH ES ${full*NAV:,.0f}. Reduced SPY/TLT ES ${red_current*NAV:,.0f}, {red_current/full:.1%} of full. Worst reduced 250-shock window ends {worst.end.date()} (starts {worst.start.date()}); reduced stressed ES ${float(worst.reduced_ES)*NAV:,.0f}. Full-current × max(1, reduced-stress/reduced-current) = **${stress_scaled*NAV:,.0f}**. Floor at one is an explicit prudential study choice. Search uses history through the fixed cutoff, not future data; this is a current-date stress study, not a historical stress forecast. The 75% screen is measured at the current date only, not certified over an entire regulatory assessment period.

## P&L attribution diagnostics
{table(pl)}

Actual bank HPL/RTPL is unavailable. HPL proxy is weighted ETF daily return. RTPL proxy retains only SPY/TLT and uses OLS coefficients fitted on the preceding 252 days, with train_end saved for audit. These are scenarios for detecting omitted factors; they do not establish desk eligibility. Zone functions reuse the upstream implementation (Spearman green >=0.8/amber >=0.7; KS green <0.09/amber <0.12), with equality boundaries preserved and tested.

## Risk-factor eligibility
{table(fr)}

Frequency screen implements >=100 observations in the preceding 12 months OR >=24 with at least four in every 90-calendar-day period. Counts use at most one observation per date. Real-price evidence is a separate mandatory gate: Yahoo closes do not by themselves demonstrate eligible transactions or committed quotes. Every observed factor therefore remains WARN even when frequent. The injected sparse case checks the failure path.

## Scope and remediation
The original monitor's simplified stress blend and liquidity aggregation are challenged rather than carried over as regulatory formulas. Upstream HS ES and PLA zone helpers are reused; database and narrative automation are not required. No full IMA capital is reported: NMRF stress charge, DRC, supervisory multipliers, desk correlations, actual HPL/RTPL and eligible-price evidence are missing. The broad scope is deliberately a **simplified independent validation project**, matching the requested testing environment. Reference: [BCBS 2019 market-risk standard](https://www.bis.org/bcbs/publ/d457.htm), [consolidated market risk framework](https://www.bis.org/basel_framework/chapter/MAR/33.htm). Revalidate against the applicable rule version and jurisdiction before extending beyond research.

![PLA diagnostics](pla.png)
''')
    print('Project 5 complete',flush=True)

if __name__=='__main__':main()
