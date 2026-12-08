# Market risk - daily forecasts and validation

Research portfolio project. Historical cutoff: 31 December 2025. Amounts in USD unless stated.

Portfolio: $10m, daily rebalanced SPY 40%, TLT 30%, GLD 20%, FXE 10%. These are assumed positions in real traded ETFs. Yahoo adjusted closes, complete-case alignment. Data quality in ../data/quality.json. Retrospectively downloaded adjusted history is not a point-in-time vendor archive.

## Results
| model   |   confidence |   days |   exceptions |   kupiec_p |   independence_p |   conditional_coverage_p |     FZ0 | finding   |
|:--------|-------------:|-------:|-------------:|-----------:|-----------------:|-------------------------:|--------:|:----------|
| EWMA    |        0.975 |   2265 |           71 | 0.062554   |       0.095853   |               0.044123   | -4.2167 | FAIL      |
| EWMA    |        0.99  |   2265 |           43 | 0.00013188 |       0.0089073  |               2.1922e-05 | -3.912  | FAIL      |
| GJR-t   |        0.975 |   2265 |           74 | 0.025435   |       0.042625   |               0.010545   | -4.2238 | FAIL      |
| GJR-t   |        0.99  |   2265 |           40 | 0.00094509 |       0.0050711  |               8.3302e-05 | -3.973  | FAIL      |
| HS      |        0.975 |   2265 |           68 | 0.13761    |       0.004412   |               0.0057692  | -4.0485 | FAIL      |
| HS      |        0.99  |   2265 |           24 | 0.77767    |       7.0218e-05 |               0.00035537 | -3.6941 | FAIL      |

Each day uses only the preceding 500 returns. GJR-GARCH-t parameters refit every 20 observations. The conditional variance updates daily. Upstream fallback specifications are recorded in every forecast. EWMA lambda 0.94 and weights were fixed for this study. The 99% VaR and 97.5% ES are both supplied. FZ0 uses a matching VaR/ES confidence pair. Lower scores are better. PASS means no rejection by coverage tests at 5%, not proof of correctness. Small tail counts limit test power. Multiple comparisons are unadjusted. No model is selected as a champion after seeing these results.

## Last scored daily report
| model   |   confidence |        VaR_USD |     ES_USD |
|:--------|-------------:|---------------:|-----------:|
| HS      |        0.99  |     1.4024e+05 | 1.9401e+05 |
| EWMA    |        0.99  |     1.0614e+05 | 1.216e+05  |
| GJR-t   |        0.99  |     1.3451e+05 | 1.6983e+05 |
| HS      |        0.975 |     1.1114e+05 | 1.5472e+05 |
| EWMA    |        0.975 | 89423          | 1.0666e+05 |
| GJR-t   |        0.975 |     1.0506e+05 | 1.3843e+05 |

The next-business-day file is unscored and uses all data through the cutoff. The generic business-day label excludes weekends only. Exchange holidays require a trading calendar. Re-run the script with an updated snapshot to generate daily reports. No unattended task has been scheduled.

## Stress tests
| scenario                 | first      | last       |     pnl_usd |   days |
|:-------------------------|:-----------|:-----------|------------:|-------:|
| COVID                    | 2020-02-19 | 2020-03-23 | -1.0966e+06 |     24 |
| 2022 rate shock          | 2022-01-03 | 2022-10-14 | -2.2559e+06 |    198 |
| Hypothetical joint shock |            |            | -1.55e+06   |      1 |

Historical stresses compound daily rebalanced portfolio returns. Hypothetical shock is a one-step linear scenario, not a forecast. Window sensitivity covers 250/500/750 observations.

## Validation and limitations
Training timestamps are asserted strictly earlier than forecast timestamps. Finite estimates and at least 500 out-of-sample days are required. See automated tests for future-data perturbation. Market data are a single-provider snapshot. Adjusted prices can be revised. ETF returns include implementation and distribution effects and are proxies for risk factors. No options/full revaluation, transaction costs, liquidity impact or independent vendor reconciliation. ES scoring is comparative. No universal ES-test critical value is claimed. Remediation: obtain point-in-time vendor data and test a locked model on an untouched later period.

![Backtest](backtest.png)

<!-- EXTENSION -->

## Extension - where the forecasts fail

A volatility regime is assigned **before each forecast outcome**: preceding 20-day return volatility divided by the expanding median of earlier such volatilities (minimum 252 observations). High >=1.50. Low <=0.75. Otherwise normal. Boundaries were fixed for this challenge. Future-data perturbation is tested. This is a diagnostic segmentation, not a newly selected trading model.

| model   |   confidence | regime            |   days |   exceptions |   exception_rate |   nominal_rate |   exact_binomial_p |     FZ0 |
|:--------|-------------:|:------------------|-------:|-------------:|-----------------:|---------------:|-------------------:|--------:|
| EWMA    |         0.99 | High volatility   |    603 |           11 |        0.018242  |           0.01 |          0.059581  | -3.5765 |
| EWMA    |         0.99 | Low volatility    |    204 |            5 |        0.02451   |           0.01 |          0.05541   | -4.2466 |
| EWMA    |         0.99 | Normal volatility |   1458 |           27 |        0.018519  |           0.01 |          0.0032871 | -4.004  |
| GJR-t   |         0.99 | High volatility   |    603 |           11 |        0.018242  |           0.01 |          0.059581  | -3.7855 |
| GJR-t   |         0.99 | Low volatility    |    204 |            3 |        0.014706  |           0.01 |          0.4629    | -4.3378 |
| GJR-t   |         0.99 | Normal volatility |   1458 |           26 |        0.017833  |           0.01 |          0.0053022 | -3.9994 |
| HS      |         0.99 | High volatility   |    603 |           14 |        0.023217  |           0.01 |          0.0036017 | -2.6761 |
| HS      |         0.99 | Low volatility    |    204 |            1 |        0.004902  |           0.01 |          0.7281    | -4.2875 |
| HS      |         0.99 | Normal volatility |   1458 |            9 |        0.0061728 |           0.01 |          0.18518   | -4.0322 |

The CSV also supplies matching 97.5% VaR/ES FZ0 scores. Exact binomial p-values are descriptive coverage screens: serial dependence, unequal regime lengths and multiple comparisons limit inference. Independence tests are deliberately not applied to concatenated nonconsecutive regime days. No model is reselected on these results.

![Regime coverage](regime_diagnostics.png)

<!-- LIBRARY_EXPANSION -->

## Library expansion - two more forecast models, dependence and uncertainty

Added 19 November 2026. Original historical cutoff retained.

The library now supplies **Filtered Historical Simulation and GARCH-EVT**, each tested over the same 2,265 strictly out-of-sample days as the original models. A 90% POT threshold is assumed. Only about 50 residual tail observations enter each 500-day fit. Any failed/nonfinite fit is retained as unavailable, never silently replaced or counted as a success. Scores on valid rows are conditional summaries if coverage is incomplete. GARCH refit/filter timing matches the original experiment. No champion is selected by hindsight.

| model     |   confidence |   forecast_days |   valid_days |   unavailable_days |   exceptions |   kupiec_p |   conditional_coverage_p |     FZ0 | finding   |
|:----------|-------------:|----------------:|-------------:|-------------------:|-------------:|-----------:|-------------------------:|--------:|:----------|
| EWMA      |        0.975 |            2265 |         2265 |                  0 |           71 | 0.062554   |               0.044123   | -4.2167 | FAIL      |
| EWMA      |        0.99  |            2265 |         2265 |                  0 |           43 | 0.00013188 |               2.1922e-05 | -3.912  | FAIL      |
| FHS       |        0.975 |            2265 |         2265 |                  0 |           59 | 0.75087    |               0.067209   | -4.2484 | PASS      |
| FHS       |        0.99  |            2265 |         2265 |                  0 |           32 | 0.063026   |               0.00066431 | -4.0166 | FAIL      |
| GARCH-EVT |        0.975 |            2265 |         2265 |                  0 |           58 | 0.85375    |               0.061047   | -4.2552 | PASS      |
| GARCH-EVT |        0.99  |            2265 |         2265 |                  0 |           28 | 0.27588    |               0.00072049 | -4.0212 | FAIL      |
| GJR-t     |        0.975 |            2265 |         2265 |                  0 |           74 | 0.025435   |               0.010545   | -4.2238 | FAIL      |
| GJR-t     |        0.99  |            2265 |         2265 |                  0 |           40 | 0.00094509 |               8.3302e-05 | -3.973  | FAIL      |
| HS        |        0.975 |            2265 |         2265 |                  0 |           68 | 0.13761    |               0.0057692  | -4.0485 | FAIL      |
| HS        |        0.99  |            2265 |         2265 |                  0 |           24 | 0.77767    |               0.00035537 | -3.6941 | FAIL      |

The library's t-copula is also fitted to the last 500 four-asset returns, then used for 50,000 joint scenarios. Student-t marginals and Kendall-based dependence are estimated natively. This is a **cutoff-date snapshot**, not 2,265 OOS copula forecasts. Parameters are in the output table. Seed 20251112. Monte Carlo and estimation uncertainty remain material.

|   confidence |    VaR_USD |     ES_USD |   scenarios |   copula_df |
|-------------:|-----------:|-----------:|------------:|------------:|
|        0.975 | 1.0807e+05 | 1.6724e+05 |       50000 |           5 |
|        0.99  | 1.5276e+05 | 2.2883e+05 |       50000 |           5 |

Native ES allocation conditions all assets on the same simulated portfolio tail. Contributions can be negative when an asset hedges that tail and must sum to portfolio ES. A separate native bootstrap uses 1,000 replications per iid/block scheme, 10-day blocks and 90% percentile intervals for historical/normal risk on the last 500 returns. These are conditional historical estimation intervals, not guaranteed bounds on future losses.

![Native ES allocation](native_tail_attribution.png)
