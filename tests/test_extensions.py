import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common import *
import pytest
from extensions import volatility_regimes,funding_break_even,pla_deterioration

def test_regimes_use_only_prior_information():
    rng=np.random.default_rng(3);r=pd.Series(rng.normal(0,.01,700),index=pd.bdate_range('2020-01-01',periods=700))
    a=volatility_regimes(r);changed=r.copy();changed.iloc[500:]*=10;b=volatility_regimes(changed)
    pd.testing.assert_frame_equal(a.iloc[:501],b.iloc[:501])
    assert not np.allclose(a.ratio.iloc[510:],b.ratio.iloc[510:])

def test_regime_counts_reconcile_to_original_forecasts():
    x=pd.read_csv(ROOT/'01_market_risk'/'regime_diagnostics.csv')
    old=pd.read_csv(ROOT/'01_market_risk'/'validation.csv')
    summed=x.groupby(['model','confidence'])[['days','exceptions']].sum().sort_index()
    pd.testing.assert_frame_equal(summed,old.set_index(['model','confidence'])[['days','exceptions']].sort_index(),check_dtype=False)

def test_exposure_sensitivity_base_and_common_path_uncertainty():
    x=pd.read_csv(ROOT/'02_counterparty_exposure'/'rate_model_sensitivity.csv').set_index('scenario')
    assert len(x)==5 and x.paths.eq(5000).all()
    assert x.loc['Base','epe_change_vs_base']==x.loc['Base','paired_change_se']==0
    assert (x.epe_mc_se>0).all() and (x.csa_epe<=x.netted_epe).all()
    assert x.loc['Higher rate volatility','netted_epe']>x.loc['Base','netted_epe']>x.loc['Lower rate volatility','netted_epe']

def test_mpor_stress_reconciliation_and_ordering():
    x=pd.read_csv(ROOT/'03_saccr'/'mpor_stress.csv');assert len(x)==30
    assert x.difference.max()<1e-5
    for _,g in x.groupby('case'):
        assert list(g.mpor_days)==[10,20,40]
        assert (np.diff(g.ead)>=-1e-7).all()

def test_funding_roots_and_unavailable_case():
    assert funding_break_even(-100,10000)==pytest.approx(.01)
    assert funding_break_even(100,10000)==pytest.approx(-.01)
    assert funding_break_even(-100,0) is None

def test_saved_break_even_really_zeroes_cost():
    x=pd.read_csv(ROOT/'04_xva'/'funding_break_even.csv')
    residual=x.BCVA_net_cost+x.funding_exposure_annuity*x.break_even_funding_bp/10000
    assert np.abs(residual).max()<1e-8
    curve=pd.read_csv(ROOT/'04_xva'/'funding_cost_curve.csv')
    for _,g in curve.groupby('scenario'):assert (np.diff(g.combined_cost_diagnostic)>0).all()

def test_pla_zero_shock_matches_original_diagnosis():
    out=ROOT/'05_frtb_validation'
    x=pd.read_csv(out/'pla_deterioration.csv');base=pd.read_csv(out/'pla_diagnostics.csv').set_index('scenario').loc['OOS two-factor proxy']
    assert x.iloc[0].zone==base.zone
    assert x.iloc[0].spearman==pytest.approx(base.spearman)
    assert x.iloc[0].KS==pytest.approx(base.KS)
    assert (x.zone=='red').any()
    noise=pd.read_csv(out/'pla_injected_noise.csv').noise_USD_at_scale_1
    h=pd.read_csv(out/'pla_proxy_series.csv').iloc[-250:].HPL_proxy
    assert noise.mean()==pytest.approx(0,abs=1e-8)
    assert noise.std(ddof=1)==pytest.approx(h.std(ddof=1))

def test_extensions_appear_once_in_each_report():
    for name in ['01_market_risk','02_counterparty_exposure','03_saccr','04_xva','05_frtb_validation']:
        text=(ROOT/name/'REPORT.md').read_text(encoding='utf8')
        assert text.count('<!-- EXTENSION -->')==1
