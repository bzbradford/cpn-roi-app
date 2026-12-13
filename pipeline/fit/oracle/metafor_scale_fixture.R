# metafor location-scale fits of tests/fixtures/fit/meta_scale_data.csv: the oracle for the heterogeneity
# function of pipeline/fit/meta.py (D21; R is a test oracle only, D14).
#   Rscript --vanilla pipeline/fit/oracle/metafor_scale_fixture.R   # → tests/fixtures/fit/metafor_scale.json
# The data (seeded synthetic rows: y, known sampling variance vi, a covariate x, z = log(1 + S)) were drawn
# with a heterogeneity SD that grows with z. metafor's `scale = ~ z` models log τ² = α₀ + α₁ z, so meta.py's
# slope b on z is α₁ / 2 and its field SD at S = 0 is exp(α₀ / 2).
suppressPackageStartupMessages({ library(metafor); library(jsonlite) })
d <- read.csv("tests/fixtures/fit/meta_scale_data.csv")
one <- function(m) list(
  beta = as.vector(m$beta), vb = unname(as.matrix(vcov(m)$beta)), alpha = as.vector(m$alpha),
  m2ll = -2 * as.numeric(logLik(m))
)
out <- list(
  reml = one(rma(y, vi, mods = ~ x, scale = ~ z, data = d, method = "REML")),
  ml = one(rma(y, vi, mods = ~ x, scale = ~ z, data = d, method = "ML")),
  metafor = as.character(packageVersion("metafor"))
)
write_json(out, "tests/fixtures/fit/metafor_scale.json", digits = NA, auto_unbox = TRUE, pretty = TRUE)
