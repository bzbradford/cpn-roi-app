# metafor fits of tests/fixtures/fit/meta_data.csv: the oracle for pipeline/fit/meta.py (R is a test oracle only, D14).
#   Rscript --vanilla pipeline/fit/oracle/metafor_fixture.R   # → tests/fixtures/fit/metafor.json
# V0 is built here from its formula (independently of pipeline/fit/prepare.py): the benefit T / C − 1 has
# Var = MSE / (C² n_T) + a² and rows of one unit (trial × experiment) share the check, Cov = a_i a_j,
# a = √(MSE / n_C) · T / C².
suppressPackageStartupMessages({ library(metafor); library(jsonlite) })
d <- read.csv("tests/fixtures/fit/meta_data.csv")
d$unit <- paste(d$trial_id, d$experiment, sep = "|")
d$id <- seq_len(nrow(d))
a <- sqrt(d$yield_mse / d$yield_check_n) * d$yield_treated / d$yield_check^2
own <- d$yield_mse / (d$yield_check^2 * d$yield_treated_n)
V <- outer(a, a) * outer(d$unit, d$unit, "==") + diag(own)
ctl <- list(optimizer = "bobyqa", rhoend = 1e-12, maxfun = 1e5)  # the default stops ~1e-4 short in the GEN fits
one <- function(m) {
  X <- model.matrix(m)
  list(
    reml_ll = as.numeric(logLik(m)), logdet_XtX = as.numeric(determinant(crossprod(X))$modulus),
    beta = as.list(setNames(as.vector(coef(m)), names(coef(m)))), vb = unname(as.matrix(vcov(m))),
    sigma2 = as.list(setNames(m$sigma2, m$s.names)), tau2 = m$tau2, rho = m$rho, gamma2 = m$gamma2
  )
}
fits <- list(
  # program random intercept and slope on x, diagonal G (rho fixed at 0); trial and row intercepts
  diagonal = rma.mv(y, V, mods = ~ x + d40, random = list(~ x | program, ~ 1 | trial_id, ~ 1 | id),
                    struct = "GEN", rho = 0, data = d, method = "REML", control = ctl),
  # the same, unstructured G
  unstructured = rma.mv(y, V, mods = ~ x, random = list(~ x | program, ~ 1 | trial_id, ~ 1 | id),
                        struct = "GEN", data = d, method = "REML", control = ctl),
  # program random intercept only, no row heterogeneity
  intercepts = rma.mv(y, V, mods = ~ x, random = list(~ 1 | program, ~ 1 | trial_id),
                      data = d, method = "REML", control = ctl),
  # a trial random slope on x beside the trial intercept (independent: phi fixed at 0), as meta.py's `slopes`
  trial_slope = rma.mv(y, V, mods = ~ x, random = list(~ x | program, ~ x | trial_id, ~ 1 | id),
                       struct = c("GEN", "GEN"), rho = 0, phi = 0, data = d, method = "REML", control = ctl),
  # a trial-unit intercept the data don't have (at the boundary, 0) beside the others
  boundary = rma.mv(y, V, mods = ~ x, random = list(~ 1 | program, ~ 1 | trial_id, ~ 1 | unit, ~ 1 | id),
                    data = d, method = "REML", control = ctl)
)
out <- lapply(fits, one)
out$V_check <- list(diag_sum = sum(diag(V)), total_sum = sum(V))
write_json(out, "tests/fixtures/fit/metafor.json", digits = NA, auto_unbox = TRUE, pretty = TRUE)
for (f in fits) print(f)
