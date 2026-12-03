# Regulatory risk — independent SA-CCR reconciliation

Research portfolio project. Historical cutoff: 31 December 2025. Amounts in USD unless stated.

## Results
21/21 portfolios reconcile to baselkit within $0.00001. Twenty deliberately controlled IR/FX portfolios plus the exact eight-swap book from Project 2. These are test portfolios, not observed client positions. EUR notionals are translated using the observed FRED EURUSD spot 1.173600. All nonzero controlled-case marks and CSA terms are test assumptions.

| case   | name                           |           ead |   baselkit_ead |   absolute_difference | status   |
|:-------|:-------------------------------|--------------:|---------------:|----------------------:|:---------|
| C01    | single_IR_unmargined           |    3.0968e+06 |     3.0968e+06 |            3.3155e-07 | PASS     |
| C02    | single_IR_margined             |    4.3711e+05 |     4.3711e+05 |            1.6764e-07 | PASS     |
| C03    | exact_IR_hedge_unmargined      |    7e+05      |     7e+05      |            0          | PASS     |
| C04    | exact_IR_hedge_margined        |    2.8e+05    |     2.8e+05    |            0          | PASS     |
| C05    | cross_bucket_unmargined        |    4.0584e+06 |     4.0584e+06 |            2.2957e-07 | PASS     |
| C06    | cross_bucket_margined          |    1.0804e+06 |     1.0804e+06 |            3.9651e-07 | PASS     |
| C07    | currency_separation_unmargined |    6.1936e+06 |     6.1936e+06 |            3.3714e-07 | PASS     |
| C08    | currency_separation_margined   |    1.8701e+06 |     1.8701e+06 |            7.241e-08  | PASS     |
| C09    | single_FX_unmargined           |    1.3572e+06 |     1.3572e+06 |            0          | PASS     |
| C10    | single_FX_margined             |    2.2055e+05 |     2.2055e+05 |            4.4299e-07 | PASS     |
| C11    | FX_offset_unmargined           |    1.1817e+05 |     1.1817e+05 |            4.1249e-07 | PASS     |
| C12    | FX_offset_margined             |    2.1517e+05 |     2.1517e+05 |            1.2096e-07 | PASS     |
| C13    | FX_pair_separation_unmargined  |    9.3722e+05 |     9.3722e+05 |            1.1642e-10 | PASS     |
| C14    | FX_pair_separation_margined    |    2.0763e+05 |     2.0763e+05 |            3.7791e-07 | PASS     |
| C15    | mixed_IR_FX_unmargined         |    4.454e+06  |     4.454e+06  |            3.3155e-07 | PASS     |
| C16    | mixed_IR_FX_margined           |    1.8727e+06 |     1.8727e+06 |            1.6578e-07 | PASS     |
| C17    | forward_IR_unmargined          |    1.467e+06  |     1.467e+06  |            1.8347e-07 | PASS     |
| C18    | forward_IR_margined            |    2.8997e+05 |     2.8997e+05 |            3.5658e-07 | PASS     |
| C19    | short_IR_unmargined            | 5594.4        |  5594.4        |            4.6738e-07 | PASS     |
| C20    | short_IR_margined              |    2.1042e+05 |     2.1042e+05 |            1.11e-07   | PASS     |
| C21    | same_MC_swap_book              |    5.1536e+06 |     5.1536e+06 |            3.2596e-07 | PASS     |

## Methodology
Linear IR/FX scope, BCBS baseline SA-CCR, alpha 1.4. IR supervisory duration = (exp(-0.05S)-exp(-0.05E))/0.05. Maturity buckets <1y, 1-5y, >5y; correlation 0.7 adjacent and 0.3 outer buckets, 0.5% IR supervisory factor. Currencies form separate hedging sets. FX 4% factor, signed offsets only within the same pair; USD reporting notionals. Aggregate add-on sums across classes. Unmargined maturity factor sqrt(min(max(M,10/250),1)); margined factor 1.5sqrt(MPOR/250). The margin flag and trade-level MPOR are deliberately set together: the upstream API does not enforce that consistency.

RC=max(V-C,0) unmargined; RC=max(V-C,TH+MTA-NICA,0) margined. Multiplier=min(1,0.05+0.95exp((V-C)/(1.9 AddOn))), with 1 when add-on is zero. EAD=1.4(RC+multiplier*AddOn). Collateral is assumed eligible cash with no haircut. Workbook provides editable inputs, trade-level builds, hedging-set aggregation, multiplier and EAD formulas, and reconciliation to the separately computed baselkit values. Python reference uses a correlation matrix, while the library uses its own bucket implementation.

## Comparison to simulated exposure
| measure                           |        usd |
|:----------------------------------|-----------:|
| Uncollateralised full-life MC EPE | 6.9938e+05 |
| SA-CCR EAD for same swap book     | 5.1536e+06 |

These measure different things. MC EPE averages positive exposure over the swaps' remaining life under the chosen stochastic model; SA-CCR EAD applies prescribed supervisory factors, maturity rules, RC and alpha. Neither should be forced to equal the other. This comparison uses the same trades and initial marks; it is not an IMM capital reconciliation.

## Findings and limitations
PASS: exact offsetting positions, cross-bucket hedges, currency separation, FX pairs, short maturities, forward starts, margin MPOR, negative marks, collateral multiplier and independent amount cases are covered. WARN: no options, commodity/equity/credit asset classes, multiple margin agreements, basis/volatility hedging sets, collateral haircuts or legal-netting enforceability assessment. All test maturities meet the 10-business-day minimum; this does not validate the upstream handling of subminimum contract terms. Regulatory reference: [BCBS SA-CCR standard](https://www.bis.org/publ/bcbs279.htm), [consolidated framework](https://www.bis.org/basel_framework/chapter/CRE/52.htm). This is a baseline research implementation, not a jurisdiction-specific capital filing.

<!-- EXTENSION -->

## Extension — margin-period-of-risk stress

The ten margined controlled portfolios are recalculated at **10, 20 and 40 business days** of MPOR, holding marks, collateral, threshold, MTA and NICA fixed. Each uses a common 10-day comparison base, including the case originally configured at 20 days. All 30 results reconcile to baselkit within $0.00001.

| case   |   mpor_days |        ead |   ead_change_vs_10d |   difference |
|:-------|------------:|-----------:|--------------------:|-------------:|
| C02    |          10 | 4.3711e+05 |          0          |   1.6764e-07 |
| C02    |          20 | 6.8227e+05 |          2.4516e+05 |   3.2189e-07 |
| C02    |          40 | 1.1015e+06 |          6.6441e+05 |   4.0769e-07 |
| C04    |          10 | 2.8e+05    |          0          |   0          |
| C04    |          20 | 2.8e+05    |          0          |   0          |
| C04    |          40 | 2.8e+05    |          0          |   0          |
| C06    |          10 | 1.0804e+06 |          0          |   3.9651e-07 |
| C06    |          20 | 1.5996e+06 |          5.192e+05  |   1.1106e-07 |
| C06    |          40 | 2.3525e+06 |          1.2721e+06 |   3.4971e-07 |
| C08    |          10 | 1.8701e+06 |          0          |   7.241e-08  |
| C08    |          20 | 2.6363e+06 |          7.6622e+05 |   3.8696e-07 |
| C08    |          40 | 3.7223e+06 |          1.8522e+06 |   2.7474e-08 |
| C10    |          10 | 2.2055e+05 |          0          |   4.4299e-07 |
| C10    |          20 | 2.2897e+05 |       8424.8        |   4.5946e-07 |
| C10    |          40 | 2.5243e+05 |      31884          |   4.218e-07  |
| C12    |          10 | 2.1517e+05 |          0          |   1.2096e-07 |
| C12    |          20 | 2.189e+05  |       3735.7        |   4.404e-07  |
| C12    |          40 | 2.2928e+05 |      14114          |   3.1502e-07 |
| C14    |          10 | 2.0763e+05 |          0          |   3.7791e-07 |
| C14    |          20 | 3.4558e+05 |          1.3796e+05 |   1.0437e-07 |
| C14    |          40 | 5.4913e+05 |          3.415e+05  |   4.2992e-07 |
| C16    |          10 | 1.4062e+06 |          0          |   9.9419e-08 |
| C16    |          20 | 1.8727e+06 |          4.6649e+05 |   1.6578e-07 |
| C16    |          40 | 2.5324e+06 |          1.1262e+06 |   1.9884e-07 |
| C18    |          10 | 2.8997e+05 |          0          |   3.5658e-07 |
| C18    |          20 | 3.9929e+05 |          1.0932e+05 |   1.5483e-07 |
| C18    |          40 | 6.2432e+05 |          3.3435e+05 |   3.8021e-07 |
| C20    |          10 | 2.1042e+05 |          0          |   1.11e-07   |
| C20    |          20 | 2.1059e+05 |        173.8        |   3.4488e-08 |
| C20    |          40 | 2.1084e+05 |        419.61       |   2.7189e-07 |

Longer closeout periods increase the prescribed maturity factor and can increase PFE/EAD. Replacement cost can dominate, and exact hedges can leave add-ons at zero, so EAD need not scale by the square root of MPOR. These are controlled stresses, not a determination of which MPOR a regulator requires for a specific netting set. The original workbook remains the 21-case base calculator; this additional stress grid is delivered as auditable CSV.

<!-- LIBRARY_EXPANSION -->

## Library expansion — two exposure engines on identical paths

Added 19 November 2026; original historical cutoff retained.

Baselkit now independently processes the **same 20,000-path exposure matrices** used by the counterparty engine, covering EE, PFE, EPE, effective EPE and alpha times EEPE. It is no longer used only for SA-CCR. EE/PFE profiles and full-life time-weighted EPE reconcile without changing the simulated trades.

| scenario   | metric        |   baselkit |   reference |   difference | finding   |
|:-----------|:--------------|-----------:|------------:|-------------:|:----------|
| Netted     | EE profile    | 4.6566e-10 |  0          |   4.6566e-10 | PASS      |
| Netted     | PFE profile   | 1.8626e-09 |  0          |   1.8626e-09 | PASS      |
| Netted     | Full-life EPE | 6.9938e+05 |  6.9938e+05 |   0          | PASS      |
| CSA        | EE profile    | 2.9104e-11 |  0          |   2.9104e-11 | PASS      |
| CSA        | PFE profile   | 2.3283e-10 |  0          |   2.3283e-10 | PASS      |
| CSA        | Full-life EPE | 2.3971e+05 |  2.3971e+05 |   0          | PASS      |

| scenario   |   strict_1y_EEPE |   alpha_times_strict_EEPE |   inherited_boundary_EEPE |   boundary_difference |   full_life_EPE |   peak_PFE |
|:-----------|-----------------:|--------------------------:|--------------------------:|----------------------:|----------------:|-----------:|
| Netted     |       6.3706e+05 |                8.9188e+05 |                7.2407e+05 |                -87016 |      6.9938e+05 | 1.0903e+07 |
| CSA        |       3.7649e+05 |                5.2709e+05 |                3.9025e+05 |                -13756 |      2.3971e+05 | 2.2036e+06 |

The first-year EEPE exercise exposes a **boundary-weight issue**: the original exposure engine computes weights on the full time grid before restricting to <=1y, while the strict first-year version ends the integral exactly at the one-year boundary. This changes the first-year average; both values and their difference are preserved. Our Project 2 primary summary now uses the strict horizon average; the upstream source remains unchanged and its inherited result is retained here for comparison. Horizon conventions must be aligned before comparing results. alpha_times_strict_EEPE is an IMM-style arithmetic illustration (alpha1.4), not an approved IMM regulatory EAD; actual IMM capital entails additional conditions and stress calibration. It is not forced to match SA-CCR.
