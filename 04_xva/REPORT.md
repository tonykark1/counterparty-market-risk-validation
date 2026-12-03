# Derivatives valuation — CVA, DVA and funding

Research portfolio project. Historical cutoff: 31 December 2025. Amounts in USD unless stated.

## Results
| scenario         |   unilateral_CVA |   bilateral_CVA |    DVA_benefit |   BCVA_net_cost |   FVA_cost |   unilateral_DVA |
|:-----------------|-----------------:|----------------:|---------------:|----------------:|-----------:|-----------------:|
| Uncollateralised |            84718 |           81054 |     1.2406e+05 |        -43003   |      41777 |       1.3984e+05 |
| CSA              |            28807 |           27512 | 32979          |         -5467.5 |      14266 |   37110          |

20,000 simulated paths from Project 2, same swaps and CSA. Curve and credit-proxy date 2025-12-31. Counterparty spread proxy 111.0bp; own 56.0bp. Constant hazards spread/(1-recovery); recovery 40%. Moody Baa/Aaa yields minus 20y Treasury are observed **bond-spread proxies**, not single-name CDS or risk-neutral default curves. Mean reversion and historical sigma remain modelling assumptions. Funding spread 50bp is assumed.

## Benchmark reconciliation and time-grid challenge
| scenario         | measure                                    |    independent |       upstream |    difference | status   |
|:-----------------|:-------------------------------------------|---------------:|---------------:|--------------:|:---------|
| Uncollateralised | Unilateral CVA                             | 84718          | 84718          |    1.4552e-11 | PASS     |
| Uncollateralised | Unilateral DVA                             |     1.3984e+05 |     1.3984e+05 |    0          | PASS     |
| Uncollateralised | FVA                                        | 41777          | 41777          |    7.276e-12  | PASS     |
| Uncollateralised | CVA trapezoid vs endpoint (discretisation) | 88097          | 84718          | 3378.4        | WARN     |
| CSA              | Unilateral CVA                             | 28807          | 28807          |    3.638e-12  | PASS     |
| CSA              | Unilateral DVA                             | 37110          | 37110          |    7.276e-12  | PASS     |
| CSA              | FVA                                        | 14266          | 14266          |    0          | PASS     |
| CSA              | CVA trapezoid vs endpoint (discretisation) | 29782          | 28807          |  974.82       | WARN     |

The upstream xva-calculator CVA/DVA/FVA classes are used with already pathwise-discounted exposure means and unit discount factors. This preserves E[D E+] rather than multiplying E[D] by E[E+], which generally drops rate/exposure dependence. An independently coded scalar interval loop reconciles the library's endpoint convention. Bilateral CVA and DVA condition on first default: for independent constant hazards, mass_i = (S_joint(t_prev)-S_joint(t_i))*lambda_party/(lambda_c+lambda_o). Positive BCVA is a cost; DVA is shown as a positive benefit. Funding is a standalone unsecured positive-exposure cost illustration, not a complete arbitrage-free additive valuation.

The trapezoid comparison changes exposure quadrature, not default masses. A nonzero difference is retained as WARN; endpoint agreement alone does not validate time discretisation. Market calibration and independent vendor marks remain unavailable.

## Wrong-way risk challenge
| scenario         |   beta |   bilateral_CVA |    mc_se |   terminal_joint_survival |
|:-----------------|-------:|----------------:|---------:|--------------------------:|
| Uncollateralised |    0   |  81054          |  514.62  |                   0.65869 |
| Uncollateralised |    0.5 |      1.5063e+05 | 1500.8   |                   0.66026 |
| Uncollateralised |    1   |      2.3332e+05 | 3009.8   |                   0.66916 |
| CSA              |    0   |  27512          |   99.038 |                   0.65869 |
| CSA              |    0.5 |  52234          |  247.16  |                   0.66021 |
| CSA              |    1   |  81208          |  450.25  |                   0.66642 |

Assumed path intensity lambda_i = lambda_base * exp(beta*z_i)/cross-sectional mean(exp(beta*z_i)), with z the standardised signed exposure clipped at +/-4. Beta=0 recovers independent first-to-default CVA. Beta>0 raises default intensity in high-exposure states. Pathwise survival evolves with intensities and therefore its unconditional curve can change despite instantaneous mean normalisation. This is a transparent sensitivity, **not calibrated WWR**; terminal joint survival is reported so the change is visible. Monte Carlo SE treats antithetic pairs as independent sampling units. No WWR result should be interpreted as a real counterparty price.

## Findings and remediation
PASS: unilateral CVA/DVA and funding reconcile against the upstream formulas. WARN: broad credit buckets, flat hazard, constant recovery, historical rate volatility and assumed funding; single-curve Treasury valuation; coarse reporting-grid integration. WWR scenarios are assumptions. Obtain OIS/projection curves, market swaption prices, executable single-name CDS and funding curves; refine exposure dates and reconcile to an external engine. MVA/KVA are omitted because no initial-margin or capital funding policy was supplied.

![Attribution](attribution.png)

<!-- EXTENSION -->

## Extension — funding break-even analysis

Solve **BCVA net cost + funding spread × discounted positive-exposure annuity = 0** using the same endpoint convention as the validated FVA calculator. Positive BCVA means cost; positive DVA offsets it. The signed root is -BCVA/annuity; a negative root would mean no nonnegative break-even funding spread. Zero annuity makes the root unavailable, rather than zero.

| scenario         |   BCVA_net_cost |   funding_exposure_annuity |   break_even_funding_bp | nonnegative_root   |   residual_at_root |
|:-----------------|----------------:|---------------------------:|------------------------:|:-------------------|-------------------:|
| Uncollateralised |        -43003   |                 8.3554e+06 |                  51.467 | True               |                  0 |
| CSA              |         -5467.5 |                 2.8533e+06 |                  19.162 | True               |                  0 |

The CSV curve spans assumed funding spreads from 0 to 200bp. This combined-cost diagnostic is an arithmetic challenge of the existing illustrative components; it is not a complete fair-value adjustment, funding policy, executable credit spread or transaction recommendation. Actual funding/credit overlap and double counting require a consistent valuation framework.

![Funding break-even](funding_break_even.png)

<!-- LIBRARY_EXPANSION -->

## Library expansion — native initial margin, MVA and KVA calculators

Added 19 November 2026; original historical cutoff retained.

Three further library calculators are now exercised. **InitialMargin** uses its simple method: IM=1.5×EE of the supplied exposure matrix. **MVACalculator** funds that deterministic proxy profile at assumed 25/50/100bp. CSA inputs therefore generate a residual-exposure-based IM proxy, not a contractual determination of posted IM. No SIMM, cleared-margin, actual 10-day P&L-change calibration or eligible-margin treatment is claimed.

**KVACalculator** uses the original same-swap-book SA-CCR EAD at inception, scaled by surviving gross swap notional as trades mature; this is an assumed EAD runoff profile, not future recalculated SA-CCR. Capital ratio8% and hurdle8/10/12% are explicit assumptions; the ratio is simply applied to EAD, without a separately derived counterparty risk weight or full capital stack. Expected discount factors fund the deterministic assumed profiles. These proxy costs are reported separately rather than added to a supposed all-in fair value.

| scenario              | measure   |   funding_spread_bp |   cost_of_capital |   library_value |   independent_value |   difference |
|:----------------------|:----------|--------------------:|------------------:|----------------:|--------------------:|-------------:|
| Netted                | MVA proxy |                  25 |            nan    |  30729          |      30729          |            0 |
| Netted                | MVA proxy |                  50 |            nan    |  61458          |      61458          |            0 |
| Netted                | MVA proxy |                 100 |            nan    |      1.2292e+05 |          1.2292e+05 |            0 |
| CSA                   | MVA proxy |                  25 |            nan    |  10415          |      10415          |            0 |
| CSA                   | MVA proxy |                  50 |            nan    |  20830          |      20830          |            0 |
| CSA                   | MVA proxy |                 100 |            nan    |  41661          |      41661          |            0 |
| Shared assumed runoff | KVA proxy |                 nan |              0.08 |      1.9077e+05 |          1.9077e+05 |            0 |
| Shared assumed runoff | KVA proxy |                 nan |              0.1  |      2.3846e+05 |          2.3846e+05 |            0 |
| Shared assumed runoff | KVA proxy |                 nan |              0.12 |      2.8615e+05 |          2.8615e+05 |            0 |

Every value reconciles to an independently expressed interval sum. The grid starts at t=0 with zero integration width there, follows the prior endpoint convention, and IM/capital runoff inputs are saved by horizon. Implementation checks do not validate the policy assumptions.
