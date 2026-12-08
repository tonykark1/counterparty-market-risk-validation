# FRTB - model validation and challenge

Research portfolio project. Historical cutoff: 31 December 2025. Amounts in USD unless stated.

## Opinion
**WARN - research testing environment; IMA eligibility and regulatory compliance are not established.** Numerical checks can pass while data-evidence and full-capital requirements remain unresolved. An injected sparse-factor case deliberately fails. It is not a claim that an observed ETF failed eligibility.

## Findings
| id   | status   | finding                                                  | evidence                                                                            | remediation                                                           |
|:-----|:---------|:---------------------------------------------------------|:------------------------------------------------------------------------------------|:----------------------------------------------------------------------|
| V01  | PASS     | Upstream HS ES matches independent loss-tail calculation | absolute difference 0                                                               | Retain kernel reconciliation                                          |
| V02  | PASS     | Nested liquidity-horizon aggregation implemented         | 10-day ES 339,193; LH ES 356,250                                                    | Replace ETF mapping with actual risk-factor sensitivity mapping       |
| V03  | PASS     | Reduced-factor ES coverage screen                        | current reduced/full 108.834%                                                       | Expand reduced factors if below 75%; monitor over time                |
| V04  | WARN     | PLA uses OOS ETF P&L proxies                             | proxy zone green, rho 0.8520, KS 0.0640                                             | Obtain independent front-office HPL and risk-engine RTPL              |
| V05  | WARN     | Real-price eligibility evidence unavailable              | Daily closes pass frequency screens; executable/traded status unverified            | Obtain transaction/committed quote evidence and factor mapping        |
| V06  | FAIL     | Injected sparse risk factor fails frequency screen       | 10 observations in trailing year                                                    | Treat as NMRF; source eligible observations or quantify stress charge |
| V07  | PASS     | Latest 250-day 99% HS VaR diagnostic                     | 4 exceptions, green                                                                 | Review exceptions and full-history clustering in Project 1            |
| V08  | WARN     | Full regulatory IMA capital and approval not established | No NMRF stress capital, default risk charge, desk aggregation or regulator approval | Implement missing capital components and jurisdiction-specific rules  |

## Expected Shortfall, liquidity horizons and stress
Daily frozen-dollar P&L approximation on the same $10m ETF portfolio; ten-day shocks are sums of ten observed daily simple returns. This retains overlapping shocks and is an additive sensitivity approximation, not exact buy-and-hold full revaluation. ES 97.5% uses the worst empirical tail in the last 250 ten-day shocks. Overlap reduces effective sample size. LHs: SPY/TLT/FXE 10 days, GLD 20 days, **illustrative mapping of ETF proxies**; no formal regulatory risk-factor classification claimed.

Nested buckets implement ES_LH = sqrt(ES_10(full)^2 + sum_j ES_10(factors with LH>=LH_j)^2 * (LH_j-LH_(j-1))/10). This preserves dependence within each restricted factor set; it replaces the starting monitor's weighted sum of standalone scaled ES. Unused 40/60/120-day terms are zero. Ten-day shocks are observed directly; no extra sqrt(10) is applied.

Current LH ES $356,250. Reduced SPY/TLT ES $387,723, 108.8% of full. Worst reduced 250-shock window ends 2020-03-23 (starts 2019-03-27); reduced stressed ES $833,338. Full-current × max(1, reduced-stress/reduced-current) = **$765,693**. Floor at one is an explicit prudential study choice. Search uses history through the fixed cutoff, not future data; this is a current-date stress study, not a historical stress forecast. The 75% screen is measured at the current date only, not certified over an entire regulatory assessment period.

## P&L attribution diagnostics
| scenario                          |   spearman |    KS | zone   |
|:----------------------------------|-----------:|------:|:-------|
| Full-factor identity control      |    1       | 0     | green  |
| OOS two-factor proxy              |    0.85195 | 0.064 | green  |
| Deliberate omitted-factor failure |    0.51977 | 0.244 | red    |

Actual bank HPL/RTPL is unavailable. HPL proxy is weighted ETF daily return. RTPL proxy retains only SPY/TLT and uses OLS coefficients fitted on the preceding 252 days, with train_end saved for audit. These are scenarios for detecting omitted factors; they do not establish desk eligibility. Zone functions reuse the upstream implementation (Spearman green >=0.8/amber >=0.7; KS green <0.09/amber <0.12), with equality boundaries preserved and tested.

## Risk-factor eligibility
| factor                              |   observations |   min_observations_90d | frequency_pass   | price_eligibility   | finding   |
|:------------------------------------|---------------:|-----------------------:|:-----------------|:--------------------|:----------|
| SPY                                 |            250 |                     60 | True             | UNVERIFIED          | WARN      |
| TLT                                 |            250 |                     60 | True             | UNVERIFIED          | WARN      |
| GLD                                 |            250 |                     60 | True             | UNVERIFIED          | WARN      |
| FXE                                 |            250 |                     60 | True             | UNVERIFIED          | WARN      |
| Controlled sparse factor (injected) |             10 |                      2 | False            | TEST INPUT          | FAIL      |

Frequency screen implements >=100 observations in the preceding 12 months OR >=24 with at least four in every 90-calendar-day period. Counts use at most one observation per date. Real-price evidence is a separate mandatory gate: Yahoo closes do not by themselves demonstrate eligible transactions or committed quotes. Every observed factor therefore remains WARN even when frequent. The injected sparse case checks the failure path.

## Scope and remediation
The original monitor's simplified stress blend and liquidity aggregation are challenged rather than carried over as regulatory formulas. Upstream HS ES and PLA zone helpers are reused; database and narrative automation are not required. No full IMA capital is reported: NMRF stress charge, DRC, supervisory multipliers, desk correlations, actual HPL/RTPL and eligible-price evidence are missing. The broad scope is deliberately a **simplified independent validation project**, matching the requested testing environment. Reference: [BCBS 2019 market-risk standard](https://www.bis.org/bcbs/publ/d457.htm), [consolidated market risk framework](https://www.bis.org/basel_framework/chapter/MAR/33.htm). Revalidate against the applicable rule version and jurisdiction before extending beyond research.

![PLA diagnostics](pla.png)

<!-- EXTENSION -->

## Extension - how much pricing error changes the PLA zone

Starting from the final 250 out-of-sample HPL/RTPL proxy pairs, add a fixed independent Gaussian pricing-error vector to RTPL. Its sample mean is zero and sample standard deviation equals HPL standard deviation at scale 1. The grid spans scale 0 to 2 in 0.1 steps, seed 20251112. The first sampled red zone occurs at scale **0.5**. This is the first grid crossing, not an exact or universal threshold; zone changes need not be monotonic for another noise realisation.

|   error_scale |   spearman |    KS | zone   |
|--------------:|-----------:|------:|:-------|
|           0   |    0.85195 | 0.064 | green  |
|           0.1 |    0.84098 | 0.064 | green  |
|           0.2 |    0.81278 | 0.052 | green  |
|           0.3 |    0.77693 | 0.048 | amber  |
|           0.4 |    0.73676 | 0.056 | amber  |
|           0.5 |    0.69482 | 0.056 | red    |
|           0.6 |    0.65544 | 0.076 | red    |
|           0.7 |    0.62007 | 0.092 | red    |
|           0.8 |    0.58187 | 0.096 | red    |
|           0.9 |    0.54898 | 0.112 | red    |
|           1   |    0.52088 | 0.116 | red    |
|           1.1 |    0.4949  | 0.136 | red    |
|           1.2 |    0.47283 | 0.148 | red    |
|           1.3 |    0.45191 | 0.156 | red    |
|           1.4 |    0.43217 | 0.16  | red    |
|           1.5 |    0.41539 | 0.172 | red    |
|           1.6 |    0.40014 | 0.184 | red    |
|           1.7 |    0.38564 | 0.204 | red    |
|           1.8 |    0.37014 | 0.216 | red    |
|           1.9 |    0.35784 | 0.224 | red    |
|           2   |    0.34664 | 0.236 | red    |

Scale zero reproduces the existing proxy diagnosis. These are deliberately injected errors on real-data-derived P&L proxies; no observed desk failure or regulatory eligibility is established. The shock vector is supplied for audit. Noise is not fitted to actual pricing errors, and one realisation does not quantify threshold uncertainty.

![PLA deterioration](pla_deterioration.png)

<!-- LIBRARY_EXPANSION -->

## Library expansion - native risk allocation and parameter grid

Added 19 November 2026; original historical cutoff retained.

The monitor's **marginal/component VaR** and **parameter_grid** functions now run on our actual four-ETF returns with explicitly supplied study weights, rather than its default six-ETF book. Component VaR estimates use unnormalised weight bumps, preserving the derivative interpretation. This is 97.5% **one-day VaR attribution**, distinct from the ten-day ES capital study above.

|   bump |   portfolio_VaR_USD |   sum_components_USD |   allocation_gap_USD |   relative_gap |
|-------:|--------------------:|---------------------:|---------------------:|---------------:|
| 0.001  |          1.1114e+05 |           1.1114e+05 |          -6.0889e-09 |    -5.4787e-14 |
| 0.0001 |          1.1114e+05 |           1.1114e+05 |          -1.3272e-07 |    -1.1942e-12 |
| 1e-05  |          1.1114e+05 |           1.1114e+05 |          -4.4497e-07 |    -4.0038e-12 |
| 1e-06  |          1.1114e+05 |           1.1114e+05 |          -5.6491e-06 |    -5.083e-11  |

Four bump sizes check numerical stability. A finite-difference allocation can fail to sum exactly when a bump changes the historical quantile's scenario ordering. The actual signed allocation gap is therefore reported, not hidden by normalising percentages; exact addition is not assumed merely because the upstream docstring invokes Euler's theorem. Negative contributions can represent hedges. The 126/252/504-day, 95/97.5/99% parameter grid is independently reconciled by sorting portfolio losses; all nine cases are supplied.

![Native VaR allocation](native_component_var.png)

No actual bank HPL/RTPL, eligible real-price evidence or missing capital component is supplied by these sensitivity routines; the original overall WARN opinion remains.
