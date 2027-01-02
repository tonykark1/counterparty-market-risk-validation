import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common import *
import pytest
from project1_market import forecasts
from project3_saccr import reference,trade
from project4_xva import benchmark,wwr
from project5_frtb import lh_es,rfet,es
from pipeline.pla import zone_ks,zone_spearman

def test_future_perturbation_does_not_change_forecast():
    _,R=market_data();r=(R@WEIGHTS).iloc[:535]
    changed=r.copy();changed.iloc[520:]*=4
    a=forecasts(r);b=forecasts(changed)
    mask=a.date<=r.index[520]
    np.testing.assert_allclose(a.loc[mask,['var','es']],b.loc[mask,['var','es']],rtol=0,atol=0)
    assert not np.allclose(a.loc[~mask,'var'],b.loc[~mask,'var'])

def test_saved_oos_forecasts_complete_and_lagged():
    f=pd.read_csv(ROOT/'01_market_risk'/'daily_forecasts.csv',parse_dates=['date','train_end'])
    assert f.groupby(['model','confidence']).size().eq(2265).all()
    assert (f.train_end<f.date).all()
    assert not f.duplicated(['date','model','confidence']).any()

def test_saccr_single_swap_hand_benchmark():
    r=reference([trade()]);sd=(1-np.exp(-.25))/.05
    assert r['ead']==pytest.approx(1.4*.005*1e8*sd)

def test_saccr_exact_offset_has_zero_addon():
    assert reference([trade(),trade(direction=-1)])['ead']==0

def test_saccr_fx_hedging_sets_do_not_offset():
    a=trade('FX',1e6,hedge='EURUSD');b=trade('FX',1e6,direction=-1,hedge='GBPUSD')
    assert reference([a,b])['addon']==pytest.approx(80000)

def test_saccr_collateral_floor_and_margin_rc():
    assert reference([trade()],collateral=1e12)['multiplier']==pytest.approx(.05)
    assert reference([trade()],margined=True,threshold=1e5,mta=5e4,nica=2e4)['rc']==130000

def test_saccr_ir_cross_currency_no_offset():
    assert reference([trade(),trade(direction=-1,hedge='EUR')])['addon']==pytest.approx(2*reference([trade()])['addon'])

def test_saccr_saved_reconciliation():
    f=pd.read_csv(ROOT/'03_saccr'/'reconciliation.csv');assert len(f)>=20
    assert (f.absolute_difference<1e-5).all()

def test_wwr_zero_recovers_competing_default_benchmark():
    t=np.linspace(0,5,21);values=np.tile(np.linspace(10,100,21),(20,1));d=np.ones_like(values)
    a=wwr(values,d,t,.02,.01,0)['bilateral_CVA'];b=benchmark(values.mean(0),np.zeros(21),t,.02,.01)['bilateral_CVA']
    assert a==pytest.approx(b,rel=1e-13)

def test_xva_constant_exposure_exact_default_mass():
    t=np.linspace(0,5,21);e=np.full(21,100.)
    x=benchmark(e,e,t,.02,.01)
    assert x['unilateral_CVA']==pytest.approx(.6*100*(1-np.exp(-.02*5)))
    assert x['bilateral_CVA']==pytest.approx(.6*100*.02/.03*(1-np.exp(-.03*5)))
    assert x['DVA_benefit']==pytest.approx(.6*100*.01/.03*(1-np.exp(-.03*5)))

def test_zero_hazard_has_zero_credit_adjustment():
    x=benchmark(np.ones(3),np.ones(3),np.array([0,1,2]),0,0)
    assert x['unilateral_CVA']==x['bilateral_CVA']==x['DVA_benefit']==0

def test_liquidity_aggregation_single_factor_scales_correctly():
    p=np.linspace(-.1,.1,100)[:,None]
    for horizon in [10,20,40,60,120]:
        v,_=lh_es(p,np.array([1.]),np.array([horizon]))
        assert v==pytest.approx(es(-p[:,0])*np.sqrt(horizon/10))

def test_eligibility_100_route_and_sparse_failure():
    asof=pd.Timestamp('2025-12-31');dates=pd.bdate_range(asof-pd.Timedelta(days=364),asof)
    assert rfet(dates,asof)['frequency_pass']
    assert not rfet(dates[::25],asof)['frequency_pass']

def test_eligibility_24_route_checks_every_90_days():
    asof=pd.Timestamp('2025-12-31');dense=pd.date_range('2025-01-01','2025-12-31',freq='14D')
    assert rfet(dense,asof)['frequency_pass']
    sparse=pd.date_range('2025-01-01',periods=24,freq='D')
    assert not rfet(sparse,asof)['frequency_pass']

def test_pla_zone_boundaries():
    assert zone_spearman(.8)=='green';assert zone_spearman(.7)=='amber';assert zone_spearman(.69999)=='red'
    assert zone_ks(.09)=='amber';assert zone_ks(.12)=='red'

def test_exposure_saved_diagnostics():
    q=pd.read_csv(ROOT/'02_counterparty_exposure'/'validation.csv');assert (q.status=='PASS').all()
    s=pd.read_csv(ROOT/'02_counterparty_exposure'/'summary.csv').set_index('scenario')
    assert s.loc['CSA','epe']<s.loc['Netted','epe']<s.loc['No netting','epe']

def test_data_snapshot_hashes():
    from fetch_data import matches
    import os,warnings
    m=json.loads((ROOT/'data'/'manifest.json').read_text());assert len(m)==10
    for item in m:
        path=RAW/item['file']
        # CI sets ALLOW_MISSING_DATA=1 because FRED often times out from GitHub runners.
        if not path.exists() and os.environ.get('ALLOW_MISSING_DATA')=='1':
            warnings.warn(f"{item['file']}: not downloaded, snapshot check skipped");continue
        if 'series_check' not in item:
            assert matches(item,path),item['file'];continue
        # Yahoo rescales a fund's whole adjusted-close history after each new
        # distribution, so the level sum can drift while returns do not. The
        # date coverage must match exactly; a level difference is only a warning.
        r=json.loads(path.read_text())['chart']['result'][0];c=item['series_check']
        assert len(r['timestamp'])==c['rows'] and r['timestamp'][0]==c['first_timestamp'] and r['timestamp'][-1]==c['last_timestamp'],item['file']
        if not matches(item,path):warnings.warn(f"{item['file']}: adjusted-close level differs from the snapshot (provider re-adjustment)")

def test_workbook_has_formulas_and_cached_reconciliations():
    from openpyxl import load_workbook
    path=ROOT/'03_saccr'/'SA_CCR_calculation.xlsx'
    vals=load_workbook(path,data_only=True);forms=load_workbook(path,data_only=False)
    assert vals['Review']['C29'].value==21
    assert all(vals['Review'][f'F{i}'].value=='PASS' for i in range(6,27))
    assert forms['Cases']['W6'].value.startswith('=')
    for sh in vals:
        for row in sh:
            for cell in row:assert cell.data_type!='e',f'{sh.title}!{cell.coordinate}: {cell.value}'


def test_eepe_under_three_weightings():
    import numpy as np, pandas as pd
    from pathlib import Path
    from project2_exposure import basel_effective_epe, horizon_average
    p = pd.read_csv(Path(__file__).parents[1] / "02_counterparty_exposure" / "netted_profile.csv")
    t, e = p.year.to_numpy(), np.maximum.accumulate(p.ee.to_numpy())
    w = np.zeros(len(t)); w[1:] += np.diff(t) / 2; w[:-1] += np.diff(t) / 2; k = t <= 1 + 1e-12
    assert round(horizon_average(t, e, 1.0)) == 637055
    assert round(basel_effective_epe(t, e)) == 696230
    assert round(float((e[k] * w[k]).sum() / w[k].sum())) == 724071
