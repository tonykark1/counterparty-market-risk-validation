import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common import *
import pytest
from library_expansion import tail_forecasts

def test_new_tail_models_have_same_oos_dates():
    f=pd.read_csv(ROOT/'01_market_risk'/'additional_model_forecasts.csv',parse_dates=['date','train_end'])
    assert len(f)==2265*2*2
    assert set(f.model)=={'FHS','GARCH-EVT'}
    assert not f.duplicated(['date','model','confidence']).any()
    assert (f.train_end<f.date).all()
    good=f.status.eq('OK')
    assert np.isfinite(f.loc[good,['var','es']]).all().all()
    assert (f.loc[good,'es']>=f.loc[good,'var']-1e-12).all()
    assert ((~good).sum()==0) or f.loc[~good,'status'].ne('OK').all()

def test_new_forecasts_resist_future_data_perturbation():
    r=pd.read_csv(ROOT/'data'/'returns.csv',index_col=0,parse_dates=True).iloc[:530]@WEIGHTS
    changed=r.copy();changed.iloc[515:]*=3
    a=tail_forecasts(r);b=tail_forecasts(changed)
    cutoff=a.date<=r.index[515]
    np.testing.assert_allclose(a.loc[cutoff,['var','es']],b.loc[cutoff,['var','es']],equal_nan=True,rtol=0,atol=0)

def test_es_components_add_to_same_simulation_snapshot():
    a=pd.read_csv(ROOT/'01_market_risk'/'t_copula_es_attribution.csv')
    s=pd.read_csv(ROOT/'01_market_risk'/'t_copula_snapshot.csv')
    expected=float(s.loc[s.confidence==.975,'ES_USD'].iloc[0])
    assert a.component_es_USD.sum()==pytest.approx(expected,rel=1e-12)
    assert a.pct_of_portfolio_es.sum()==pytest.approx(1)

def test_bootstrap_intervals_are_finite_and_ordered():
    d=pd.read_csv(ROOT/'01_market_risk'/'bootstrap_intervals.csv')
    assert len(d)==8 and set(d.resampling)=={'iid','block'}
    assert (d.ci_low<=d.ci_high).all()
    assert np.isfinite(d[['point','ci_low','ci_high','std_error']]).all().all()

def test_native_credit_bootstrap_reprices_assumed_inputs():
    h=pd.read_csv(ROOT/'02_counterparty_exposure'/'native_credit_bootstrap.csv')
    assert len(h)==20 and (h.hazard>0).all()
    assert h.error_bp.max()<1e-7
    d=pd.read_csv(ROOT/'02_counterparty_exposure'/'native_credit_cva.csv')
    assert len(d)==4 and (d.CVA>0).all()
    assert d[['unilateral_difference','bilateral_difference','DVA_difference']].to_numpy().max()<1e-7

def test_second_exposure_engine_reconciles():
    d=pd.read_csv(ROOT/'03_saccr'/'cross_engine_exposure_checks.csv')
    assert len(d)==6 and (d.finding=='PASS').all()
    assert d.difference.max()<1e-6

def test_first_year_horizon_is_explicit():
    d=pd.read_csv(ROOT/'03_saccr'/'cross_engine_exposure_summary.csv')
    assert (d.strict_1y_EEPE>=0).all()
    np.testing.assert_allclose(d.alpha_times_strict_EEPE,1.4*d.strict_1y_EEPE)
    np.testing.assert_allclose(d.boundary_difference,d.strict_1y_EEPE-d.inherited_boundary_EEPE,atol=1e-8)
    summary=pd.read_csv(ROOT/'02_counterparty_exposure'/'summary.csv').set_index('scenario')
    # The cross-engine figures use trapezoid weights. The reported EEPE now uses the Basel
    # right-endpoint weights, which are at least as large when effective EE is non-decreasing.
    for _,row in d.iterrows():assert summary.loc[row.scenario,'eepe_1y']>=row.strict_1y_EEPE-1e-6

def test_horizon_average_does_not_borrow_future_interval_weights():
    from project2_exposure import horizon_average
    assert horizon_average([0,.5,1,2],[0,0,2,2],1)==pytest.approx(.5)
    assert horizon_average([0,2],[0,2],1)==pytest.approx(.5)

def test_native_margin_capital_reconcile_to_interval_sums():
    d=pd.read_csv(ROOT/'04_xva'/'native_mva_kva.csv')
    assert len(d)==9 and d.difference.max()<1e-7
    assert (d.library_value>0).all()
    for _,g in d[d.measure=='MVA proxy'].groupby('scenario'):
        np.testing.assert_allclose(g.library_value/g.funding_spread_bp,np.repeat((g.library_value/g.funding_spread_bp).iloc[0],len(g)),rtol=1e-12)

def test_native_parameter_grid_matches_independent_empirical_risk():
    d=pd.read_csv(ROOT/'05_frtb_validation'/'native_parameter_grid.csv')
    assert len(d)==9 and d.max_difference.max()<1e-12

def test_allocation_reports_actual_gap_without_normalising_it_away():
    a=pd.read_csv(ROOT/'05_frtb_validation'/'native_component_var.csv')
    checks=pd.read_csv(ROOT/'05_frtb_validation'/'native_allocation_checks.csv')
    for _,row in checks.iterrows():
        g=a[np.isclose(a.bump,row.bump,rtol=1e-12,atol=0)]
        assert len(g)==4
        assert g.component_var_USD.sum()==pytest.approx(row.sum_components_USD,abs=1e-6)
        assert row.sum_components_USD-row.portfolio_VaR_USD==pytest.approx(row.allocation_gap_USD,abs=1e-7)

def test_usage_manifest_points_to_executed_outputs():
    m=json.loads((ROOT/'library_usage_expansion.json').read_text())
    assert len(set(x['repository'] for x in m['calls']))==5
    assert len(m['calls'])>=17
    for call in m['calls']:assert (ROOT/call['output']).is_file()

def test_each_report_has_one_library_expansion():
    for p in ROOT.glob('0*/REPORT.md'):
        assert p.read_text(encoding='utf8').count('<!-- LIBRARY_EXPANSION -->')==1

def _basel_eepe():
    import ast
    tree=ast.parse((ROOT/'project2_exposure.py').read_text(encoding='utf-8'))
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='basel_eepe')
    scope={'np':np};exec(compile(ast.Module(body=[node],type_ignores=[]),'project2_exposure.py','exec'),scope)
    return scope['basel_eepe']

def test_basel_eepe_uses_right_endpoint_weights():
    basel_eepe=_basel_eepe()
    # Effective EE jumps at the horizon: trapezoid 0.5, left 0.0, Basel right-endpoint 1.0.
    assert basel_eepe([0,.5,1],[0,0,2],1)==pytest.approx(1.0)
    # Values after the horizon (5 at t=2) must not enter the average.
    assert basel_eepe([0,.25,.5,1,2],[0,1,1,1,5],1)==pytest.approx(1.0)
    # Netting set maturing before one year: divide by maturity, not by one year.
    assert basel_eepe([0,.25,.5],[0,2,2],1)==pytest.approx(2.0)

def test_reported_eepe_matches_basel_on_saved_profiles():
    basel_eepe=_basel_eepe()
    summary=pd.read_csv(ROOT/'02_counterparty_exposure'/'summary.csv').set_index('scenario')
    for name,f in [('Netted','netted'),('CSA','csa'),('No netting','no_netting')]:
        d=pd.read_csv(ROOT/'02_counterparty_exposure'/f'{f}_profile.csv')
        eee=np.maximum.accumulate(d.ee.to_numpy())
        assert summary.loc[name,'eepe_1y']==pytest.approx(basel_eepe(d.year.to_numpy(),eee,1.0),rel=1e-12)
    assert summary.loc['Netted','eepe_1y']==pytest.approx(696230.16,abs=0.01)
