# Counterparty risk - Hull-White exposure

Research portfolio project. Historical cutoff: 31 December 2025. Amounts in USD unless stated.

Eight assumed USD swaps, $1.085bn gross notional, inherited from the starting portfolio. The book is illustrative. All Treasury curve observations are real. Curve date 2025-12-31. Upstream curve bootstrap, exact joint state/integral simulation, swap valuation, CSA, netting and diagnostic routines are reused through HistoricalExposureEngine.

## Results
| scenario   |        epe |    eepe_1y |   peak_pfe |     max_ee |
|:-----------|-----------:|-----------:|-----------:|-----------:|
| Netted     | 6.9938e+05 | 6.9623e+05 | 1.0903e+07 | 2.7744e+06 |
| CSA        | 2.3971e+05 | 3.9734e+05 | 2.2036e+06 | 6.187e+05  |
| No netting | 7.9598e+06 | 1.1767e+07 | 4.9238e+07 | 1.7517e+07 |

**Change, 10 December 2026.** EEPE previously used trapezoid weights. It now uses the Basel weights (`basel_eepe` in project2_exposure.py). Effective EE jumps at the one-year payment date, so the netted EEPE rises from 637,055 to 696,230 (+9.3%), CSA from 376,491 to 397,337 (+5.5%) and no-netting from 11,321,457 to 11,766,899 (+3.9%). The summary was recomputed from the saved profiles with apply_basel_eepe.py. The Baselkit cross-engine table in 03_saccr still reports trapezoid-weighted figures, as a reconciliation of the old rule.

## Validation
| check                                      |      value |   limit | status   |
|:-------------------------------------------|-----------:|--------:|:---------|
| Initial marks vs closed form (bp notional) | 2.7756e-13 |     0.1 | PASS     |
| Martingale mean absolute error (bp)        | 0.057107   |     5   | PASS     |
| Netting EPE exceeds standalone sum         | 0          |     0   | PASS     |

Independent analytic initial trade marks are reconciled to simulated t=0 marks. Discounted bond martingale results are supplied for every tested pair. These are implementation checks, not independent vendor price validation. Inspect errors relative to Monte Carlo standard errors as well as the 5bp average threshold. Individual pairs can have larger noise.

## Methodology and assumptions
Treasury par yields are bootstrapped to discount factors, not treated as zero rates. Single-curve Treasury discount/projection is a proxy. Actual USD swaps require OIS and appropriate projection/market conventions. Hull-White sigma = 0.008928 rate units/sqrt(year), from 2023-2025 daily 1y Treasury changes. Mean reversion 0.10/year is assumed. This is **historical-proxy calibration**, not a fit to risk-neutral swaption prices. No illustrative swaption grid enters this run. Recovery 40%. Corporate spread proxies used only for attached XVA calculations.

Netting occurs before CSA. Symmetric $1m threshold, $100k MTA, 10-business-day MPOR; 20,000 antithetic paths, seed 20251112. Horizon grid includes payments, resets and MPOR lookbacks. PFE confidence 97.5%. EPE is the trapezoidal time average over full life. EEPE is a running-maximum average over year one, with the Basel CRE53.13 weights Δt_k = t_k − t_(k−1) applied to effective EE at t_k (right-endpoint sum). CSA scenarios sweep thresholds and MPOR using common paths. Replacement-cost exposures exclude settlement cash flows inside the closeout window.

## Monte Carlo convergence
|   n_paths |   horizon |   pfe_mean |   single_run_pfe_sd |   eight_run_mean_se |   relative_error_pct |
|----------:|----------:|-----------:|--------------------:|--------------------:|---------------------:|
|      1000 |         5 | 9.2257e+06 |          4.6806e+05 |          1.6548e+05 |              5.0734  |
|      5000 |         5 | 9.2111e+06 |          1.3858e+05 |      48994          |              1.5045  |
|     20000 |         5 | 9.2684e+06 |      87692          |      31004          |              0.94614 |

Eight independent seeds per size. single_run_pfe_sd estimates dispersion of one run. Eight_run_mean_se = SD/sqrt(8) is precision of the mean across runs. The upstream description conflated them. Labels here are corrected. A finite study need not decline monotonically. Increase independent batches before making a convergence-rate claim.

## Limitations and remediation
One factor cannot represent independent curve twists. Historical sigma and assumed mean reversion do not identify a market price of risk. No real trade book, OIS curve or licensed option surface was supplied. Validate with independent pricing, actual CSA terms and a market swaption surface before using for transaction decisions. 252 business days is a modelling year convention. Regulatory SA-CCR uses 250 in Project 3.

![Exposure](exposure.png)

<!-- EXTENSION -->

## Extension - challenge mean reversion and rate volatility

Five scenarios use **5,000 antithetic paths each**, all with seed 20251112 and the same curve, trades and CSA. This base is a separate lower-path sensitivity run. The original 20,000-path headline is preserved. Mean reversion is varied from 0.03 to 0.30/year. Historical sigma is scaled by 0.75 and 1.25. These are assumed model challenges, not observed market quotes.

| scenario               |   paths |   mean_reversion |   sigma_scale |   netted_epe |    csa_epe |   peak_pfe |   epe_mc_se |   epe_change_vs_base |   paired_change_se |
|:-----------------------|--------:|-----------------:|--------------:|-------------:|-----------:|-----------:|------------:|---------------------:|-------------------:|
| Base                   |    5000 |             0.1  |          1    |   7.0609e+05 | 2.3991e+05 | 1.1113e+07 |      9325.4 |           0          |                0   |
| Slow mean reversion    |    5000 |             0.03 |          1    |   1.0226e+06 | 2.7997e+05 | 1.1866e+07 |     17199   |           3.1649e+05 |             8232.4 |
| Fast mean reversion    |    5000 |             0.3  |          1    |   3.4329e+05 | 1.4657e+05 | 8.0083e+06 |      2970.8 |          -3.6279e+05 |             6998.1 |
| Lower rate volatility  |    5000 |             0.1  |          0.75 |   4.7021e+05 | 1.9101e+05 | 8.6725e+06 |      6073.5 |          -2.3588e+05 |             3333.7 |
| Higher rate volatility |    5000 |             0.1  |          1.25 |   9.5977e+05 | 2.7986e+05 | 1.3575e+07 |     12590   |           2.5368e+05 |             3309.8 |

EPE uncertainty averages pathwise positive exposure with the same time weights as the engine. Antithetic pairs are sampling units. Paired change SE uses common random draws against the 5,000-path base. The estimate +/-1.96 SE is an approximate Monte Carlo interval conditional on the model assumptions. It excludes calibration and market-data uncertainty. PFE uncertainty remains separately assessed by the original convergence study.

![Rate sensitivity](rate_model_sensitivity.png)

<!-- LIBRARY_EXPANSION -->

## Library expansion - native hazard bootstrap and credit term structures

Added 19 November 2026. Original historical cutoff retained.

The engine's **par-CDS hazard bootstrap and CVA integrator** are now used directly. Two 1/3/5/10/15-year term structures per entity are constructed: flat spreads, and assumed 0.8/0.9/1.0/1.1/1.2 multiples of each observed bond-yield spread proxy. They are **synthetic CDS inputs**, not observed or executable CDS quotes. This isolates credit-term-structure effects while preserving the real Treasury curve and simulated exposures.

| shape         | scenario   |           CVA |   bilateral_CVA |            DVA |     BCVA |   unilateral_difference |   bilateral_difference |   DVA_difference |
|:--------------|:-----------|--------------:|----------------:|---------------:|---------:|------------------------:|-----------------------:|-----------------:|
| Flat spread   | Netted     | 87675         |           83817 |     1.2404e+05 | -40228   |              1.4552e-11 |             0          |        0         |
| Flat spread   | CSA        | 29638         |           28286 | 33112          |  -4825.7 |              0          |             3.638e-12  |        0         |
| Upward spread | Netted     |     1.007e+05 |           95593 |     1.4542e+05 | -49826   |              1.4552e-11 |             2.9104e-11 |        0         |
| Upward spread | CSA        | 33858         |           32009 | 38520          |  -6511.1 |              7.276e-12  |             0          |        7.276e-12 |

All 20 input quotes are repriced with a separately coded quarterly-premium/monthly-protection calculation. Maximum error 3.56e-12bp. Native unilateral/bilateral CVA and DVA are checked against independently expressed midpoint sums. Agreement verifies implementation of the same discretisation, not market calibration. Midpoint integration differs from Project 4's right-endpoint convention, and bilateral midpoint survival is an approximation, so no exact equality with that project's original totals is asserted. CSVs preserve the assumed quotes, fitted hazards and all reconciliation differences.
