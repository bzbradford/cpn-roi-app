# Snapshot the legacy ROI app's parameters and record its outputs as parity fixtures.
#
#   Rscript --vanilla pipeline/legacy/extract_legacy.R [--snapshot-only] [legacy_root]
#
# legacy_root defaults to tmp/cpn-roi-tools (the gitignored copy of github.com/bzbradford/cpn-roi-tools
# plus the original analysis repos). Run from the repo root. Needs only base R, jsonlite and MASS.
# --snapshot-only skips the fixtures (the slow part, ~15 min).
#
# Writes:
#   pipeline/legacy/snapshot/   the app's program CSVs, its alfalfa covariance matrices and the original
#                               alfalfa analysis's, as JSON
#   tests/fixtures/legacy/      the app's calc_benefit / calc_benefit_alfalfa outputs over an input grid
#
# The legacy functions are evaluated from their own source files, not copied, with three shims so the app's
# Shiny/tidyverse stack isn't needed:
#   - tibble(): a list built column by column (later columns read earlier ones, as tibble() does)
#   - mvtnorm::rmvnorm: MASS::mvrnorm (same distribution, different random stream)
#   - be_sims raised from 10,000 to 400,000 draws, so Monte Carlo noise (SE <= 0.0008) can't hide real
#     differences when the fixtures are compared with exact probabilities

suppressPackageStartupMessages({
  library(jsonlite)
  library(MASS)
})

args <- commandArgs(trailingOnly = TRUE)
snapshot_only <- "--snapshot-only" %in% args
args <- setdiff(args, "--snapshot-only")
legacy_root <- if (length(args) >= 1) args[[1]] else "tmp/cpn-roi-tools"
app_dir <- file.path(legacy_root, "app")

# The original alfalfa analysis app, wherever it sits under legacy_root
analysis_alfalfa <- list.files(
  legacy_root, pattern = "^net_benefit_functions\\.R$", recursive = TRUE, full.names = TRUE
)
analysis_alfalfa <- analysis_alfalfa[grepl("meta-analysis-alfalfa", analysis_alfalfa, fixed = TRUE)]
if (length(analysis_alfalfa) != 1) stop("expected one meta-analysis-alfalfa net_benefit_functions.R, found ", length(analysis_alfalfa))
snapshot_dir <- "pipeline/legacy/snapshot"
fixture_dir <- "tests/fixtures/legacy"
dir.create(snapshot_dir, recursive = TRUE, showWarnings = FALSE)
dir.create(fixture_dir, recursive = TRUE, showWarnings = FALSE)

# Evaluate only the named top-level assignments from an R file, after optional text substitutions.
eval_assignments <- function(path, names, env, subs = list()) {
  src <- readLines(path, warn = FALSE)
  text <- paste(src, collapse = "\n")
  for (s in subs) {
    if (!grepl(s[[1]], text, fixed = TRUE)) stop("substitution target not found in ", path, ": ", s[[1]])
    text <- gsub(s[[1]], s[[2]], text, fixed = TRUE)
  }
  exprs <- parse(text = text, keep.source = FALSE)
  found <- character(0)
  for (e in exprs) {
    if (is.call(e) && as.character(e[[1]]) %in% c("<-", "=") && is.name(e[[2]])) {
      nm <- as.character(e[[2]])
      if (nm %in% names) {
        eval(e, env)
        found <- c(found, nm)
      }
    }
  }
  missing <- setdiff(names, found)
  if (length(missing)) stop("not found in ", path, ": ", paste(missing, collapse = ", "))
  invisible(env)
}

# Source info ----------------------------------------------------------------------------------------

app_commit <- tryCatch(
  system2("git", c("-C", app_dir, "rev-parse", "HEAD"), stdout = TRUE),
  error = function(e) NA_character_
)

# Snapshot: program CSVs and covariance matrices -----------------------------------------------------

for (f in c("corn-programs.csv", "soybean-programs.csv", "alfalfa-programs.csv")) {
  file.copy(file.path(app_dir, "data", f), file.path(snapshot_dir, f), overwrite = TRUE)
}

cov_env <- new.env()
sys.source(file.path(app_dir, "data/alfalfa_cov_matrix.R"), envir = cov_env)
analysis_env <- new.env()
eval_assignments(analysis_alfalfa, "cov_matrix_list", analysis_env)

write_json(
  list(
    order = c("intercept", "duration_effect", "defol_effect", "rfq_effect"),
    app = lapply(cov_env$alfalfa_cov_matrix, function(m) unname(split(m, row(m)))),
    analysis = lapply(analysis_env$cov_matrix_list, function(m) unname(split(m, row(m))))
  ),
  file.path(snapshot_dir, "alfalfa-covariance.json"),
  digits = NA, auto_unbox = TRUE, pretty = TRUE
)

writeLines(
  c(
    "Snapshot of the legacy ROI app's parameters, written by extract_legacy.R. Do not edit.",
    paste0("app: github.com/bzbradford/cpn-roi-tools @ ", app_commit),
    "alfalfa-covariance.json: 'app' from app/data/alfalfa_cov_matrix.R,",
    "  'analysis' from meta-analysis-alfalfa-main/app/net_benefit_functions.R (cov_matrix_list)",
    paste0("written: ", format(Sys.time(), "%Y-%m-%d"))
  ),
  file.path(snapshot_dir, "SOURCE.txt")
)

if (snapshot_only) quit(save = "no")

# Legacy calculation functions -----------------------------------------------------------------------

calc_env <- new.env()
calc_env$tibble <- function(...) {
  exprs <- as.list(substitute(list(...)))[-1]
  env <- new.env(parent = parent.frame())
  for (n in names(exprs)) assign(n, eval(exprs[[n]], env), envir = env)
  mget(names(exprs), envir = env)
}
calc_env$rmvnorm_shim <- function(n, mean, sigma) MASS::mvrnorm(n, mu = mean, Sigma = sigma)
calc_env$alfalfa_cov_matrix <- cov_env$alfalfa_cov_matrix

big_sims <- list("be_sims <- 10000", "be_sims <- 400000")
eval_assignments(file.path(app_dir, "src/module_crop.R"), "calc_benefit", calc_env, list(big_sims))
eval_assignments(
  file.path(app_dir, "src/module_alfalfa.R"), "calc_benefit_alfalfa", calc_env,
  list(big_sims, list("mvtnorm::rmvnorm", "rmvnorm_shim"))
)

# Fixtures -------------------------------------------------------------------------------------------
# Product cost is each program's unrounded default_cost (the app's cost inputs round it to $2.50, L18).

set.seed(20261208)

run_grid <- function(programs, grid, fn) {
  rows <- list()
  for (i in seq_len(nrow(programs))) {
    p <- as.list(programs[i, ])
    for (j in seq_len(nrow(grid))) {
      g <- as.list(grid[j, ])
      cost <- p$default_cost + g$appl_cost * p$n_appl
      out <- fn(g, cost, p)
      rows[[length(rows) + 1]] <- c(list(program_id = p$program_id), g, list(total_cost = cost), out)
    }
  }
  do.call(rbind, lapply(rows, as.data.frame))
}

crop_fn <- function(g, cost, p) {
  calc_env$calc_benefit(
    inputs = list(yield = g$yield, price = g$price, disease_severity = g$disease_severity),
    cost = cost, params = p
  )
}

alfalfa_fn <- function(g, cost, p) {
  calc_env$calc_benefit_alfalfa(
    inputs = list(
      hay_yield = g$hay_yield, hay_price = g$hay_price, rfq = g$rfq,
      defoliation = g$defoliation, duration_dummy = g$duration_40
    ),
    cost = cost, params = p
  )
}

read_programs <- function(f) {
  df <- read.csv(file.path(app_dir, "data", f), stringsAsFactors = FALSE)
  df[df$enabled, ]
}

grids <- list(
  corn = expand.grid(
    yield = c(120, 180, 240), price = c(4, 5, 6.5),
    disease_severity = c(0, 0.01, 0.05, 0.15), appl_cost = c(0, 10)
  ),
  soybean = expand.grid(
    yield = c(30, 50, 70), price = c(10, 12, 15),
    disease_severity = c(0, 0.15, 0.30, 0.50), appl_cost = c(0, 10)
  ),
  alfalfa = expand.grid(
    hay_yield = c(0.5, 1, 1.5), hay_price = c(120, 180, 250), rfq = c(120, 150, 200),
    duration_40 = c(0, 1), defoliation = c(0, 5, 20, 40), appl_cost = c(0, 10)
  )
)

for (crop in names(grids)) {
  t0 <- Sys.time()
  fn <- if (crop == "alfalfa") alfalfa_fn else crop_fn
  out <- run_grid(read_programs(paste0(crop, "-programs.csv")), grids[[crop]], fn)
  path <- file.path(fixture_dir, paste0(crop, ".csv"))
  write.csv(out, path, row.names = FALSE)
  message(sprintf("%s: %d rows -> %s (%.0fs)", crop, nrow(out), path, as.numeric(Sys.time() - t0, units = "secs")))
}
