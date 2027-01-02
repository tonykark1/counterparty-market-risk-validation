# Counterparty and market risk validation

[![tests](https://github.com/tonykark1/counterparty-market-risk-validation/actions/workflows/tests.yml/badge.svg)](https://github.com/tonykark1/counterparty-market-risk-validation/actions/workflows/tests.yml) [![coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/tonykark1/counterparty-market-risk-validation/badges/coverage.json)](https://github.com/tonykark1/counterparty-market-risk-validation/actions/workflows/tests.yml)

Open `index.html` locally for the five interactive reports. The dashboard runs offline. For a fresh build, follow [Reproduce](#reproduce). The test suite requires the upstream engines and market inputs fetched during setup.

## Model card

| | |
|---|---|
| Purpose | Independent validation of five open-source risk engines: market VaR/ES, counterparty exposure (EPE/EEPE/PFE), SA-CCR, CVA/xVA and FRTB IMA. |
| Intended use | A worked example of model-validation practice: benchmarks, backtests, reconciliations and findings with evidence. |
| Not for | Regulatory capital, limits or a signed validation opinion. The portfolio and swap book are hypothetical. |
| Data | Yahoo Finance adjusted prices for SPY, TLT, GLD and FXE, US Treasury par curves, FRED EURUSD, and Moody's Aaa/Baa via FRED. Downloaded at run time, not redistributed. |
| Key assumptions | A $10m ETF portfolio, 500-day rolling windows, Hull-White rates with historical Treasury volatility, flat credit-proxy hazards, assumed CSA terms. |
| Known weaknesses | No implied swaption volatility or CDS quotes. No bank HPL/RTPL for PLA. Every VaR model fails a coverage test (findings F2, F3). |
| Headline metrics | Netted first-year EEPE $637k (corrected from $724k). GJR-GARCH-t has 40 exceptions at 99% against 22.65 expected. SA-CCR EAD $5.15m. FRTB 10-day ES $339k, opinion WARN. See [Main results](#main-results). |
| Cross-check | All six VaR backtest verdicts and p-values match R's `rugarch::VaRTest` to 3.3e-14. See [Independent cross-check](#independent-cross-check). |

## Check the one-year exposure

The committed exposure profile is enough to reproduce the headline counterparty number, with no download. Run this from the repository root with numpy and pandas installed:

```python
import numpy as np, pandas as pd

p = pd.read_csv("02_counterparty_exposure/netted_profile.csv")
t = p["year"].to_numpy()
eee = np.maximum.accumulate(p["ee"].to_numpy())  # effective expected exposure

# Effective EPE over the first year: the trapezoid ends exactly at t = 1
keep = t < 1.0
x = np.r_[t[keep], 1.0]
y = np.r_[eee[keep], np.interp(1.0, t, eee)]
print(f"Netted one-year EEPE: ${np.trapezoid(y, x) / (x[-1] - x[0]):,.0f}")
```

```text
Netted one-year EEPE: $637,055
```

Keeping the upstream engine's full-grid weights after cutting the grid at one year gives $724,071 instead (finding F1 below). The Basel weights of CRE53.13, each value times the interval before it, give $696,230. The engine is therefore 4% too high against the Basel weights and 14% too high against the trapezoid. The gap between the two is large because the profile doubles exactly at one year.

Historical data end on 31 December 2025. The study extends [five open-source risk engines](https://github.com/tonykark1/counterparty-market-risk-validation/blob/3de6daa77f24204f98579433ddc408c623981301/upstream_manifest.json).

![Headline chart](Headline.png)

[Vector chart](Headline.pdf) · [Original evidence](https://github.com/tonykark1/counterparty-market-risk-validation/blob/3de6daa77f24204f98579433ddc408c623981301/02_counterparty_exposure/netted_profile.csv) · [Method](https://github.com/tonykark1/counterparty-market-risk-validation/blob/3de6daa77f24204f98579433ddc408c623981301/project2_exposure.py)

Claude and Codex assisted throughout this study. Full author verification is pending.

## Main results

| Study | Headline | Report |
|---|---|---|
| Market risk | HS, EWMA and GJR-GARCH-t over 2,265 out-of-sample days: every model fails at least one full-period coverage test (Kupiec or Christoffersen conditional coverage, 5% level). HS has a plausible 99% exception count, but its exceptions cluster. FHS and GARCH-EVT pass at 97.5% but fail conditional coverage at 99%. | [01_market_risk](01_market_risk/REPORT.md) |
| Counterparty exposure | Hull–White, 20,000 paths. Netted EPE $699k, CSA EPE $240k, no-netting EPE $7.96m. Initial marks reconcile to closed form. Bond martingale error 0.057 bp. A first-year EEPE boundary-weighting issue in the upstream engine was found, and the netted first-year EEPE is reported with the horizon ending exactly at one year ($637k, against $724k with the inherited weights). | [02_counterparty_exposure](02_counterparty_exposure/REPORT.md) |
| SA-CCR | All 21 independent calculations reconcile within $0.00001, and so do the Excel formulas. SA-CCR EAD $5.15m against Monte Carlo EPE $699k on the same swap book, with the definitional difference explained. | [03_saccr](03_saccr/REPORT.md) |
| CVA / xVA | Uncollateralised unilateral CVA $84.7k, CSA $28.8k. Bilateral CVA/DVA can show a net benefit on this book. The report explains why that is a sign convention, not a trading edge. | [04_xva](04_xva/REPORT.md) |
| FRTB IMA | 10-day ES $339k, liquidity-adjusted $356k, stress-scaled $766k. Overall opinion WARN, because executable-price evidence and genuine bank HPL/RTPL are unavailable. | [05_frtb_validation](05_frtb_validation/REPORT.md) |

Each study also has one added challenge: volatility-regime coverage, rate-model sensitivity with paired Monte Carlo error, 10/20/40-day MPOR stresses, funding break-even spreads, and a 21-point injected-pricing-error grid for the PLA zones.

![GJR-GARCH-t 99% VaR against realised daily loss, 2017-2025](01_market_risk/backtest.png)

Out-of-sample 99% VaR from the GJR-GARCH-t model against the realised daily loss of the $10m ETF portfolio. Each forecast uses only the preceding 500 returns. The model records 40 exceptions against 22.65 expected, and they bunch in stress episodes (three each in February 2018, February 2020, March 2020 and April 2025), which is what the independence and conditional-coverage tests reject.

## Validation findings

Scope: a validation exercise on a hypothetical $10m ETF portfolio and a synthetic swap book, using public market data and five open-source engines. It is not an institutional model-validation opinion. Remaining limitations are listed in each study's report and in [Data and assumptions](#data-and-assumptions).

| ID | Area | Finding | Severity | Status | Evidence |
|---|---|---|---|---|---|
| F1 | Counterparty exposure | The upstream engine kept full-grid trapezoid weights after truncating the profile at one year, overstating netted first-year EEPE ($724k against $637k with the trapezoid and $696k with the Basel weights). | High | Fixed in this study's wrapper. The upstream engine is unchanged. | `test_first_year_horizon_is_explicit`, `test_horizon_average_does_not_borrow_future_interval_weights` |
| F2 | Market risk | Every VaR model fails at least one full-period coverage test. GJR-GARCH-t has 40 exceptions at 99% against 22.65 expected, clustered in stress episodes. | High | Open, accepted. Reported as the validation outcome. | [01_market_risk/REPORT.md](01_market_risk/REPORT.md), `01_market_risk/validation.csv` |
| F3 | FRTB IMA | No executable prices or bank HPL/RTPL are available, so P&L attribution cannot be confirmed. | Medium | Open, accepted. Overall opinion WARN. | [05_frtb_validation/REPORT.md](05_frtb_validation/REPORT.md), `test_pla_zone_boundaries` |
| F4 | Data | Yahoo rescales a fund's whole adjusted-close history after each distribution, so snapshot level checks fail on fresh downloads. | Medium | Mitigated. A level mismatch warns, while row counts and dates are checked exactly. | `test_data_snapshot_hashes` |
| F5 | xVA | Bilateral CVA/DVA can show a net benefit on this book. This is the sign convention, not a trading edge. | Low | Mitigated. Explained in the report. | [04_xva/REPORT.md](04_xva/REPORT.md) |
| F6 | Reproducibility | An artifact hash file listed untracked files and 22 stale hashes. | Low | Fixed. The file was removed. | `NEWS.md` |
| F7 | Market risk | The Kupiec and Christoffersen conditional-coverage tests behind F2 were recomputed independently with R's `rugarch::VaRTest` from the committed daily forecasts. | Info | Verified. Exception counts are identical, p-values agree to 3.3e-14, and all six PASS/FAIL verdicts match. | `crosscheck/var_tests_rugarch.csv` |

## Independent cross-check

The market-risk backtest verdicts were recomputed with a second, widely used implementation. `crosscheck/var_tests_rugarch.R` reads the committed `01_market_risk/daily_forecasts.csv` and runs R's `rugarch::VaRTest` for each model and confidence level:

```sh
Rscript crosscheck/var_tests_rugarch.R      # needs the rugarch package, no download
```

| Model | Confidence | Exceptions (both) | Kupiec p, this repo | Kupiec p, `rugarch` | Conditional coverage p, this repo | Conditional coverage p, `rugarch` |
|---|---:|---:|---:|---:|---:|---:|
| EWMA | 97.5% | 71 | 0.06255 | 0.06255 | 0.04412 | 0.04412 |
| GJR-t | 97.5% | 74 | 0.02544 | 0.02544 | 0.01054 | 0.01054 |
| HS | 97.5% | 68 | 0.1376 | 0.1376 | 0.005769 | 0.005769 |
| EWMA | 99% | 43 | 0.0001319 | 0.0001319 | 2.192e-05 | 2.192e-05 |
| GJR-t | 99% | 40 | 0.0009451 | 0.0009451 | 8.330e-05 | 8.330e-05 |
| HS | 99% | 24 | 0.7777 | 0.7777 | 0.0003554 | 0.0003554 |

The largest p-value difference is 3.3e-14, and every model still fails at least one test at the 5% level. The check covers the backtest statistics, not the VaR forecasts themselves.

## Reproduce

Python 3.12 and git are required.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run_all.py
.venv\Scripts\python -m pytest -q tests
```

`run_all.py` first runs `fetch_upstream.py`, which clones the five upstream engines into `vendor/` at the commits pinned in `upstream_manifest.json`, and then `fetch_data.py`, which downloads the market data that cannot be redistributed and checks it against the snapshot recorded in `data/manifest.json` (SHA-256 for the Treasury and FRED files, row count, first and last date and the sum of adjusted closes for the Yahoo files). It then rebuilds all five studies, the reports and the dashboard. The tests need the same downloads, so run `run_all.py` (or the two fetch scripts) before `pytest`.

Providers revise history. Yahoo in particular rescales the whole adjusted-close history of a fund after each new distribution, so TLT and FXE will usually no longer match the snapshot sum. A uniform rescaling leaves daily returns, and therefore the results, essentially unchanged. The fetch step reports such a difference, and the snapshot test treats it as a warning rather than a failure.

Random seed 20251112, with 20,000 antithetic paths. After the downloads, the full rebuild takes about a minute on a laptop, and the exposure study is the heaviest step. `02_counterparty_exposure/exposure_paths.npz` (21 MB) is regenerated by the run rather than committed.

`03_saccr/SA_CCR_calculation.xlsx` is a prebuilt formula workbook. Python regenerates its inputs in `workbook_inputs.json`, and the tests check its formulas and cached values.

## Upstream engines

| Engine | Author | Licence |
|---|---|---|
| [market-risk-engine](https://github.com/US30/market-risk-engine) | US30 | none published, so fetched, not redistributed |
| [counterparty-exposure-engine](https://github.com/siddhantsingh-1/counterparty-exposure-engine) | siddhantsingh-1 | none published, so fetched, not redistributed |
| [baselkit](https://github.com/ankitjha67/baselkit) | ankitjha67 | Apache-2.0 |
| [xva-calculator](https://github.com/L-A-Furjes/xva-calculator) | L-A-Furjes | MIT |
| [frtb-ima-risk-monitor](https://github.com/marksguo/frtb-ima-risk-monitor) | marksguo | MIT |

The integrations, independent benchmarks, extensions, dashboard and tests in this repository are new code. [`library_usage_expansion.json`](library_usage_expansion.json) maps every upstream routine called to the output it produces.

## Data and assumptions

The observed data are Yahoo Finance adjusted ETF prices (SPY, TLT, GLD, FXE), US Treasury par yield curves, the FRED EURUSD rate and Moody's Aaa/Baa corporate yields via FRED.

The following are assumptions: ETF weights, swap trades and CSA terms, mean reversion, recovery, funding, flat credit-proxy hazards and wrong-way-risk beta. Treasury volatility is historical, not implied swaption volatility. Corporate-yield spreads are not CDS quotes. See [DATA_SOURCES.md](DATA_SOURCES.md) for every source, transformation and assumption.

The reports describe numerical validation against independently coded benchmarks. They are not signed institutional model-validation opinions, and the remaining limitations and remediation actions are kept in each report.

## Licence

Code in this repository is MIT-licensed ([LICENSE](LICENSE)). Treasury and H.10 data are US public domain and are committed. Yahoo Finance and Moody's data remain under their providers' terms, so they are downloaded at run time and not redistributed.
