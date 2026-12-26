"""Regression checks for the shared rolling forecast and coverage routines."""
import numpy as np
import pandas as pd

from common import ROOT


def test_rolling_gjr_refits_and_isolates_runs(monkeypatch):
    import project1_market as market
    seen = []

    def forecast(win, model, dist, params, used_spec):
        seen.append((win.index[0], win.index[-1], model, dist, params, used_spec))
        return None, win.index[-1], "fallback"

    monkeypatch.setattr(market.vol, "forecast", forecast)
    for _ in range(2):
        seen.clear()
        for i, win, _, used in market.rolling_gjr(pd.Series(range(49)), window=7):
            assert seen[-1] == (i-7, i-1, "GJR-GARCH", "t",
                                None if (i-7) % 20 == 0 else i-2,
                                None if (i-7) % 20 == 0 else "fallback")
            assert used == "fallback"
        assert len(seen) == 42


def test_coverage_scores_on_saved_forecasts():
    from project1_market import coverage_scores
    folder = ROOT / "01_market_risk"
    forecasts_df = pd.read_csv(folder / "daily_forecasts.csv")
    saved = pd.read_csv(folder / "validation.csv").set_index(["model", "confidence"])
    for key, group in forecasts_df.groupby(["model", "confidence"]):
        hit, ku, cc, loss = coverage_scores(group, key[1])
        row = saved.loc[key]
        assert hit.sum() == row.exceptions
        np.testing.assert_allclose([ku, cc, loss],
                                   [row.kupiec_p, row.conditional_coverage_p, row.FZ0],
                                   rtol=1e-12, atol=1e-14)
