# Recompute the VaR backtest results in 01_market_risk/validation.csv with rugarch::VaRTest.
# Run from the repository root: Rscript crosscheck/var_tests_rugarch.R
# Needs only the committed 01_market_risk/daily_forecasts.csv and the rugarch package.
suppressPackageStartupMessages(library(rugarch))
f <- read.csv("01_market_risk/daily_forecasts.csv")
ours <- read.csv("01_market_risk/validation.csv")
rows <- lapply(split(f, list(f$model, f$confidence), drop = TRUE), function(g) {
  alpha <- 1 - g$confidence[1]
  # VaR is stored as a positive loss; rugarch expects the return quantile.
  t <- VaRTest(alpha, actual = g$realized_return, VaR = -g$var, conf.level = 0.95)
  o <- ours[ours$model == g$model[1] & abs(ours$confidence - g$confidence[1]) < 1e-9, ]
  data.frame(model = g$model[1], confidence = g$confidence[1],
             exceptions_repo = o$exceptions, exceptions_rugarch = t$actual.exceed,
             kupiec_p_repo = o$kupiec_p, kupiec_p_rugarch = t$uc.LRp,
             cc_p_repo = o$conditional_coverage_p, cc_p_rugarch = t$cc.LRp)
})
out <- do.call(rbind, rows)
out$max_abs_p_diff <- pmax(abs(out$kupiec_p_repo - out$kupiec_p_rugarch),
                           abs(out$cc_p_repo - out$cc_p_rugarch))
out$verdict_agrees <- (pmin(out$kupiec_p_repo, out$cc_p_repo) < 0.05) ==
                      (pmin(out$kupiec_p_rugarch, out$cc_p_rugarch) < 0.05)
rownames(out) <- NULL
write.csv(out, "crosscheck/var_tests_rugarch.csv", row.names = FALSE)
print(out, digits = 4)
