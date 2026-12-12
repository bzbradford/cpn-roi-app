# lme4 fits of tests/fixtures/fit/lmm_data.csv: the oracle for pipeline/fit/lmm.py (R is a test oracle only, D14).
#   Rscript --vanilla pipeline/fit/oracle/lme4_fixture.R   # → tests/fixtures/fit/lme4.json
suppressPackageStartupMessages({ library(lme4); library(jsonlite) })
d <- read.csv("tests/fixtures/fit/lmm_data.csv")
ctl <- lmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 1e5))
one <- function(m) {
  f <- formula(m)
  vc <- as.data.frame(VarCorr(m))
  re <- as.data.frame(ranef(m, condVar = TRUE))
  list(
    formula = deparse(f), reml = unname(REMLcrit(m)), sigma2 = sigma(m)^2,
    fixef = as.list(fixef(m)), vcov = unname(as.matrix(vcov(m))),
    varcorr = vc[, c("grp", "var1", "var2", "vcov")],
    singular = isSingular(m),
    ranef = re[, c("grpvar", "term", "grp", "condval", "condsd")]
  )
}
out <- list(
  unstructured = one(lmer(y ~ x + (1 + x | program) + (1 | trial), data = d, control = ctl)),
  diagonal = one(lmer(y ~ x + d40 + (1 + x || program) + (1 | trial), data = d, control = ctl)),
  weighted = one(lmer(y ~ x + (1 + x | program) + (1 | trial), data = d, weights = w, control = ctl))
)
write_json(out, "tests/fixtures/fit/lme4.json", digits = NA, auto_unbox = TRUE, pretty = TRUE)
