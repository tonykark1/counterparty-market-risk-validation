# News

## Unreleased

- CI caches the downloaded market data and runs `fetch_data.py --allow-missing`, so a FRED timeout on a GitHub runner skips only the two Moody's snapshot checks instead of failing the run. Local runs still require every file.

## v0.1.0 (2026-12-15)

First tagged release of the five-study validation suite: market risk, counterparty exposure, SA-CCR, CVA/xVA and FRTB IMA.

- The README opens with a model card, and the VaR backtest statistics are cross-checked against `rugarch::VaRTest` (`crosscheck/`).
- Netted first-year EEPE is computed with the averaging horizon ending exactly at one year ($637,055), instead of with the upstream engine's full-grid weights ($724,071).
- The market-data snapshot test treats Yahoo's adjusted-close rescaling as a warning and still checks row counts and dates exactly.
- `DATA_SOURCES.md` describes the snapshot checks as they are run, and the stale artifact hash file was removed.
- The README has a quick start that runs on the committed exposure profile, a validation findings table, and CI with a test-coverage badge.
