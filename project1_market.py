from common import *
from scipy import stats
sys.path.insert(0,str(ROOT/'vendor'/'market-risk-engine'))
from riskengine import volatility as vol
from riskengine.var_models import historical,garch_t
from riskengine.backtest import kupiec_pof,christoffersen_independence,christoffersen_cc,fz0_loss

def rolling_gjr(r, window):
    """Lagged training windows. Each run owns its state and refits every 20 origins."""
    params = used = None
    for i in range(window, len(r)):
        win = r.iloc[i-window:i]
        if (i - window) % 20 == 0:
            params = used = None
        fc, params, used = vol.forecast(win, 'GJR-GARCH', 't', params=params, used_spec=used)
        yield i, win, fc, used


def coverage_scores(g, cl):
    """Score only the rows admitted by the caller's missing forecast policy."""
    returns = g.realized_return.to_numpy()
    var = g['var'].to_numpy()
    hit = returns < -var
    ku = kupiec_pof(hit, 1-cl).pvalue
    cc = christoffersen_cc(hit, 1-cl).pvalue
    loss = fz0_loss(returns, var, g.es.to_numpy(), 1-cl)
    return hit, ku, cc, loss


def forecasts(r,window=500):
    rows = []
    for i, win, fc, used in rolling_gjr(r, window):
        # Zero-mean EWMA, initialised inside each rolling window, lambda fixed ex ante.
        h=float(np.mean(win.iloc[:30]**2))
        for x in win.iloc[30:]:h=.94*h+.06*x*x
        for cl in [.99,.975]:
            alpha=1-cl;z=stats.norm.ppf(cl)
            estimates={'HS':historical(win.to_numpy(),alpha),'GJR-t':garch_t(fc,alpha)}
            for model in ['HS','EWMA','GJR-t']:
                if model=='EWMA':v,e=np.sqrt(h)*z,np.sqrt(h)*stats.norm.pdf(z)/alpha
                else:v,e=estimates[model].var,estimates[model].es
                rows.append(dict(date=r.index[i],train_start=win.index[0],train_end=win.index[-1],model=model,confidence=cl,var=v,es=e,realized_return=r.iloc[i],garch_spec=used if model=='GJR-t' else ''))
    return pd.DataFrame(rows)

def main():
    out=directory('01_market_risk');_,R=market_data();r=R@WEIGHTS
    f=forecasts(r);f.to_csv(out/'daily_forecasts.csv',index=False)
    summary=[]
    for (model,cl),g in f.groupby(['model','confidence']):
        hit, ku, cc, loss = coverage_scores(g, cl)
        ind = christoffersen_independence(hit)
        summary.append(dict(model=model,confidence=cl,days=len(g),exceptions=int(hit.sum()),kupiec_p=ku,independence_p=ind.pvalue,conditional_coverage_p=cc,FZ0=loss,finding='FAIL' if min(ku,cc)<.05 else 'PASS'))
    s=pd.DataFrame(summary);s.to_csv(out/'validation.csv',index=False)
    latest=f[f.date==f.date.max()].copy();latest['VaR_USD']=latest['var']*NAV;latest['ES_USD']=latest.es*NAV
    latest.to_csv(out/'last_scored_daily_report.csv',index=False)
    # A genuine next-day forecast, distinct from the last scored forecast.
    extended=pd.concat([r,pd.Series([0.],index=[r.index[-1]+pd.offsets.BDay()])])
    nextf=forecasts(extended.iloc[-501:]);nextf=nextf.drop(columns=['realized_return']);nextf.to_csv(out/'next_business_day_forecast.csv',index=False)
    stresses=[]
    for name,start,end in [('COVID','2020-02-19','2020-03-23'),('2022 rate shock','2022-01-03','2022-10-14')]:
        rr=r.loc[start:end];stresses.append(dict(scenario=name,first=str(rr.index[0].date()),last=str(rr.index[-1].date()),pnl_usd=NAV*((1+rr).prod()-1),days=len(rr)))
    shocks=np.array([-.30,-.15,.10,-.10]);stresses.append(dict(scenario='Hypothetical joint shock',first='',last='',pnl_usd=NAV*(shocks@WEIGHTS),days=1))
    st=pd.DataFrame(stresses);st.to_csv(out/'stress.csv',index=False)
    sens=[]
    for window in [250,500,750]:
        for cl in [.99,.975]:
            est=historical(r.iloc[-window:].to_numpy(),1-cl);sens.append(dict(window=window,confidence=cl,var=est.var,es=est.es))
    pd.DataFrame(sens).to_csv(out/'window_sensitivity.csv',index=False)
    p=f[(f.confidence==.99)&(f.model=='GJR-t')]
    chart(out/'backtest.png','GJR-t: strictly out-of-sample 99% VaR',p.date,{'Daily loss':-p.realized_return*NAV,'VaR':p['var']*NAV},'USD')
    assert p.shape[0]>=500 and (pd.to_datetime(f.train_end)<pd.to_datetime(f.date)).all()
    assert np.isfinite(f[['var','es']]).all().all()
    report(out,'Market risk - daily forecasts and validation',f'''Portfolio: $10m, daily rebalanced SPY 40%, TLT 30%, GLD 20%, FXE 10%. These are assumed positions in real traded ETFs. Yahoo adjusted closes, complete-case alignment; data quality in ../data/quality.json. Retrospectively downloaded adjusted history is not a point-in-time vendor archive.

## Results
{table(s)}

Each day uses only the preceding 500 returns. GJR-GARCH-t parameters refit every 20 observations; the conditional variance updates daily. Upstream fallback specifications are recorded in every forecast. EWMA lambda 0.94 and weights were fixed for this study. The 99% VaR and 97.5% ES are both supplied; FZ0 uses a matching VaR/ES confidence pair. Lower scores are better. PASS means no rejection by coverage tests at 5%, not proof of correctness. Small tail counts limit test power; multiple comparisons are unadjusted. No model is selected as a champion after seeing these results.

## Last scored daily report
{table(latest[['model','confidence','VaR_USD','ES_USD']])}

The next-business-day file is unscored and uses all data through the cutoff. The generic business-day label excludes weekends only; exchange holidays require a trading calendar. Re-run the script with an updated snapshot to generate daily reports; no unattended task has been scheduled.

## Stress tests
{table(st)}

Historical stresses compound daily rebalanced portfolio returns. Hypothetical shock is a one-step linear scenario, not a forecast. Window sensitivity covers 250/500/750 observations.

## Validation and limitations
Training timestamps are asserted strictly earlier than forecast timestamps; finite estimates and at least 500 out-of-sample days are required. See automated tests for future-data perturbation. Market data are a single-provider snapshot; adjusted prices can be revised. ETF returns include implementation and distribution effects and are proxies for risk factors. No options/full revaluation, transaction costs, liquidity impact or independent vendor reconciliation. ES scoring is comparative; no universal ES-test critical value is claimed. Remediation: obtain point-in-time vendor data and test a locked model on an untouched later period.

![Backtest](backtest.png)
''')
    print('Project 1 complete',len(p),'OOS days',flush=True)

if __name__=='__main__':main()
