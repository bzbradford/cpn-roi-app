# clubSandwich CR2 cluster-robust variances and Satterthwaite df on metafor fits of
# tests/fixtures/fit/meta_data.csv: the oracle for pipeline/fit/explore/robust.py (R is a test oracle only, D14).
#   OPENBLAS_NUM_THREADS=1 Rscript --vanilla pipeline/fit/oracle/clubsandwich_fixture.R   # → tests/fixtures/fit/clubsandwich.json
# (~90 s single-threaded; with a multithreaded BLAS the site fit, whose site variance is at 0, ran for minutes.)
# Needs clubSandwich in a user library (install.packages("clubSandwich")). V0 is built as in metafor_fixture.R.
# clubSandwich wants the clusters to nest every random effect, so the fits here have intercepts only (no
# program effects, which cross the trials): by trial, and by a synthetic "site" of trials (trial number mod 8,
# few clusters as corn's years) with the trial nested in it (the data have no site effect: its variance is ~0,
# so that case tests the clustering, not a fitted site component). The Python side rebuilds the marginal V from the
# exported variance components, so the comparison doesn't hang on the two optimisers agreeing.
suppressPackageStartupMessages({ library(metafor); library(clubSandwich); library(jsonlite) })
d <- read.csv("tests/fixtures/fit/meta_data.csv")
d$unit <- paste(d$trial_id, d$experiment, sep = "|")
d$id <- seq_len(nrow(d))
d$site <- paste0("S", as.integer(sub("T", "", d$trial_id)) %% 8)
a <- sqrt(d$yield_mse / d$yield_check_n) * d$yield_treated / d$yield_check^2
own <- d$yield_mse / (d$yield_check^2 * d$yield_treated_n)
V <- outer(a, a) * outer(d$unit, d$unit, "==") + diag(own)
ctl <- list(optimizer = "bobyqa", rhoend = 1e-12, maxfun = 1e5)
contrast <- matrix(c(1, 0.05, 0.5), nrow = 1)  # a prediction x·β (intercept, x, d40)

one <- function(m, cluster) {
  out <- list(
    beta = as.list(setNames(as.vector(coef(m)), names(coef(m)))),
    vb = unname(as.matrix(vcov(m))),
    sigma2 = as.list(setNames(m$sigma2, m$s.names)),
    clusters = length(unique(cluster))
  )
  for (type in c("CR0", "CR1", "CR2")) {
    v <- vcovCR(m, cluster = cluster, type = type)
    out[[type]] <- unname(as.matrix(v))
  }
  ct <- coef_test(m, vcov = "CR2", cluster = cluster, test = "Satterthwaite")
  out$CR2_se <- ct$SE
  out$CR2_df <- ct$df_Satt
  lc <- linear_contrast(m, vcov = "CR2", cluster = cluster, contrasts = contrast, test = "Satterthwaite")
  out$contrast <- as.vector(contrast)
  out$contrast_se <- lc$SE
  out$contrast_df <- lc$df
  out
}

trial <- rma.mv(y, V, mods = ~ x + d40, random = list(~ 1 | trial_id, ~ 1 | id),
                data = d, method = "REML", control = ctl)
site <- rma.mv(y, V, mods = ~ x + d40, random = list(~ 1 | site, ~ 1 | trial_id, ~ 1 | id),
               data = d, method = "REML", control = ctl)
out <- list(trial = one(trial, d$trial_id), site = one(site, d$site))
out$sites <- d$site
write_json(out, "tests/fixtures/fit/clubsandwich.json", digits = NA, auto_unbox = TRUE, pretty = TRUE)
print(coef_test(trial, vcov = "CR2", cluster = d$trial_id))
print(coef_test(site, vcov = "CR2", cluster = d$site))
