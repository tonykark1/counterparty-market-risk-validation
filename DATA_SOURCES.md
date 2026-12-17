# Data provenance, transformations and assumptions

Snapshot cutoff: 31 December 2025. Retrieval metadata and snapshot checks (byte-level SHA-256 for the FRED and Treasury files, and row count, first and last timestamp and adjusted-close sum for the Yahoo files) are in `data/manifest.json`. The committed upstream sample data are not substituted for the downloaded market data used in these runs.

| Input | Provider / link | Transformation | Use and qualification |
|---|---|---|---|
| SPY, TLT, GLD, FXE daily history | [Yahoo Finance](https://finance.yahoo.com/quote/SPY/history/), chart endpoint URLs in manifest | Adjusted close, New York calendar date, complete-case join, simple daily returns | Market risk and FRTB. Real traded ETF observations. Vendor-adjusted history can be revised. No independent price vendor or point-in-time vintage archive. |
| 2023–2025 daily Treasury par curves | [US Treasury interest-rate data](https://home.treasury.gov/resource-center-data-chart-center/interest-rates) | Date sort, no forward fill. Bootstrap 1/2/3/5/7/10/20/30y pillars at 2025-12-31 with semiannual par-instrument equations | Real Treasury yields. Treasury discount/projection is a single-curve proxy for USD swap valuation, not SOFR OIS plus projection curves. |
| Daily 1y Treasury changes | Same Treasury source | Standard deviation × sqrt(252), percentage yields divided by 100 | Physical historical-volatility proxy, not a risk-neutral swaption calibration. Mean reversion 0.10/year assumed. |
| DBAA, DAAA | [FRED Baa](https://fred.stlouisfed.org/series/DBAA), [FRED Aaa](https://fred.stlouisfed.org/series/DAAA), source Moody’s | Latest common observation with 20y Treasury. Subtract Treasury20 yield, divide by 100, 1bp floor | Broad long-maturity corporate bond-yield spread proxies. No CDS quote or named counterparty. Difference includes credit, liquidity, bond selection and maturity effects. Flat hazard = proxy spread/(1-recovery). |
| EURUSD (USD per EUR) | [FRED DEXUSEU](https://fred.stlouisfed.org/series/DEXUSEU), Federal Reserve H.10 | Latest nonmissing observation by cutoff converts assumed EUR notionals to USD | Real exchange rate used in SA-CCR controlled FX portfolios. No observed derivative book. |

Sources retain their respective rights. Yahoo and Moody's/FRED data are not redistributed in this repository: `fetch_data.py` downloads them and checks them against the snapshot recorded in `data/manifest.json`. Yahoo rescales a fund's adjusted-close history after each new distribution, so the Yahoo level check can differ on a later download even though daily returns are unchanged. Check the linked provider terms before publishing datasets or vendor material. Upstream source notices and licenses are retained where provided. `upstream_manifest.json` records provenance, not a new license.

## Assumption inventory

| Assumption | Value / choice | Why it matters |
|---|---|---|
| ETF weights / NAV | 40/30/20/10%, $10m, daily rebalanced | Defines the study's risk, not any real account. |
| HS window | 500 observations, 250/750 sensitivity | Tail sample and responsiveness tradeoff. |
| EWMA lambda | 0.94, zero mean | Fixed before evaluation. |
| GJR-GARCH-t | Refit every 20 days, daily filtering, fallbacks recorded | Estimation and model risk retained, not silently suppressed. |
| IRS positions | Eight upstream sample swaps, $1.085bn gross | Assumed trade portfolio, no client holdings. |
| Hull–White | One factor, a=0.10/year, historical sigma | Initial curve fit does not establish option calibration. |
| CSA | Symmetric $1m threshold, $100k MTA, 10/252-year MPOR | Residual exposure sensitive to closeout and margin rules. |
| Default / recovery | Flat bond-spread proxy hazards, 40% recovery | A modelling bridge, not market CDS-implied default curves. |
| Funding | 50bp, sensitivity 0/50/100bp | Standalone positive-exposure funding cost, not complete fair value. |
| WWR | Beta 0/0.5/1 on standardised signed exposure | Uncalibrated scenarios. Report resulting survival changes. |
| SA-CCR | BCBS baseline linear IR/FX, alpha1.4, 250 days/year, eligible cash assumed | Controlled regulatory calculation, not all legal/jurisdiction requirements. |
| FRTB LHs | SPY/TLT/FXE10 days, GLD20 days | Illustrative factor mapping. Actual sensitivity classifications required. |
| FRTB P&L | Additive frozen-dollar ten-day shocks, overlapping observations | Approximate P&L and lower effective tail sample. |
| PLA | OOS SPY/TLT regression proxy | Genuine independently produced bank HPL/RTPL unavailable. |
| Eligible real prices | Unverified for all observed factors | Frequent closes cannot alone certify regulatory modellability. |

## Source code and standards

The five starting repositories are linked in README and their exact commits recorded in `upstream_manifest.json`. Upstream calculations are reused through Python imports. The original code is preserved. New code is in the project entry points, `common.py`, the dashboard builder and the integration tests. The SA-CCR formula workbook is committed prebuilt. The script that generated it is not part of this repository.

Regulatory research references: [BCBS 2014 SA-CCR](https://www.bis.org/publ/bcbs279.htm), [2019 market-risk standard](https://www.bis.org/bcbs/publ/d457.htm), [consolidated framework CRE52](https://www.bis.org/basel_framework/chapter/CRE/52.htm), [MAR33](https://www.bis.org/basel_framework/chapter/MAR/33.htm). These references support methodology context. No jurisdiction-specific regulatory effective-date or approval opinion is offered.
