# Counterparty and market risk validation

Open `index.html` locally for the five interactive reports. The dashboard runs offline. For a fresh build, follow [Reproduce](#reproduce). The test suite requires the upstream engines and market inputs fetched during setup.

## Check the one-year exposure

Read `year` and `ee` from [the netted profile](02_counterparty_exposure/netted_profile.csv). Form the running maximum of `ee`, keep observations through year one and integrate over the retained grid. The reference result is $637,055. Computing weights on the full grid before filtering gives $724,071.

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
