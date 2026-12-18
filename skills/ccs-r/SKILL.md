---
name: ccs-r
description: R standard - renv, tidyverse style, lintr, functions, reproducible analysis, testthat. Use when writing or reviewing R.
---

# R Standard

Reproducible, readable, tested R. The tidyverse style guide (enforced by styler and lintr) is the foundation; analysis code is held to the same review standard as application code when its results inform decisions.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Current R release (4.6.2 as of 2026-12) or the organisation's pinned version; recorded in `renv.lock` |
| Environments | `renv` per project; `renv.lock` committed; `renv::restore()` in CI (GitHub Actions: `r-lib/actions/setup-renv@<full-commit-sha> # v2` installs renv, caches and restores); `renv.lock` scanned with OSV-Scanner |
| Projects | RStudio/Positron projects or `here::here()` for paths; never `setwd()` |
| Format | `styler` (tidyverse style) |
| Lint | `lintr` with a committed `.lintr` (create with `lintr::use_lintr()`); zero lints in CI (`lintr::lint_package()` for packages) |
| Tests | `testthat` 3rd edition (`Config/testthat/edition: 3` in `DESCRIPTION`, set by `usethis::use_testthat(3)`); coverage with `covr::package_coverage()` in CI, changed code meeting the `ccs-test-driven-development` target |
| Docs | `roxygen2` for functions; Quarto for reports |
| Packages | `usethis`, `devtools`; `rcmdcheck::rcmdcheck(args = "--no-manual", error_on = "warning")` in CI: 0 errors, 0 warnings, and every remaining NOTE explained in `cran-comments.md` or the PR |

## Naming and style

- `snake_case` for objects and functions; verbs for functions (`clean_sales()`), nouns for data (`daily_sales`).
- Avoid names that mask base functions (`c`, `t`, `mean`, `data`, `df` for a data frame is acceptable locally but prefer descriptive names).
- `<-` for assignment; spaces around operators; 80-character lines; the native pipe `|>` (the tidyverse style guide recommends it over `%>%` since R 4.3.0; keep `%>%` only in files that already use it).
- Explicit `package::function()` in package code and for rarely used functions in scripts; `library()` calls at the top of scripts, never `require()` inside functions.
- Use `TRUE`/`FALSE`, never `T`/`F`; double quotes for strings.

## Functions

- Write functions for any logic used more than twice or worth testing; keep them pure where possible (input in, output out, no global state changes).
- Validate inputs early with clear messages (`stopifnot()` for internal checks; `rlang::abort()`/`cli::cli_abort()` with classed errors for user-facing functions; `checkmate` or `vctrs` for type checks).
- Return early; avoid deeply nested `if` blocks; vectorize instead of looping where clear.
- Do not modify global options or the working directory inside functions; if unavoidable, restore with `on.exit()` or `withr::local_*`.
- Handle errors with `tryCatch()`/`withCallingHandlers()` around external calls (files, databases, APIs), logging context; do not suppress warnings blindly (`suppressWarnings` only with a comment).

```r
#' Summarise revenue by month
#'
#' @param orders A data frame with columns `order_date` (Date) and `amount_minor` (integer).
#' @return A tibble with `month` and `revenue_minor`.
#' @export
summarise_monthly_revenue <- function(orders) {
  stopifnot(is.data.frame(orders), all(c("order_date", "amount_minor") %in% names(orders)))
  if (any(orders$amount_minor < 0, na.rm = TRUE)) {
    cli::cli_abort("{.arg orders} contains negative amounts.", class = "invalid_orders")
  }
  orders |>
    dplyr::mutate(month = lubridate::floor_date(order_date, "month")) |>
    dplyr::summarise(revenue_minor = sum(amount_minor, na.rm = TRUE), .by = month) |>
    dplyr::arrange(month)
}
```

## Data handling

- Tidyverse (dplyr, tidyr, readr, purrr) for readability; `data.table` or `arrow`/`duckdb`/`duckplyr` for large data where performance matters. Do not mix styles within a pipeline.
- Read data with explicit column types (`readr::read_csv(col_types = ...)`); validate schemas and assumptions (`pointblank`, `validate`, `assertr`).
- Handle missing values explicitly (`na.rm`, `is.na`); understand `NA` propagation; never compare with `== NA`.
- Dates and times with `lubridate` and explicit time zones.
- Factors deliberately (`forcats`), not by accident.
- Never commit raw personal data; keep data out of git (use storage, DVC, or pins) and document sources.

## Reproducibility

- Pin packages with renv; record R version.
- Set seeds for random processes (`set.seed()`) and document them.
- Reports in Quarto/R Markdown that run end to end from raw inputs (`quarto render` in CI); no manual steps or hidden state from the console.
- Parameterize reports instead of copying them.
- Use `targets` for multi-step analysis pipelines with caching and dependency tracking.

## Package development

- Create with `usethis::create_package()`; functions in `R/`, tests in `tests/testthat/`, documentation via roxygen2.
- Declare dependencies in `DESCRIPTION` (`Imports` vs `Suggests`); no `library()` in package code.
- `R CMD check` in CI on multiple OSes (GitHub Actions r-lib/actions or equivalent).
- Semantic versioning and `NEWS.md`.

## Shiny

- Structure with modules (`moduleServer`) and separate business logic into plain functions or a package (golem or rhino frameworks for larger apps).
- Validate all inputs server-side (`req()`, `validate(need(...))`); treat inputs as untrusted.
- Never build SQL with `paste()`; use `DBI::dbBind`/parameterized queries or dbplyr.
- Authentication and authorization in front of the app (Posit Connect, reverse proxy with OIDC) or within it; scope data by user.
- Escape HTML output (`htmltools` escapes by default; avoid `HTML()` with user input).
- Test with `shinytest2` and `testServer()`.

## Databases

- `DBI` with backend drivers (RPostgres, bigrquery, odbc); connection credentials from environment or keyring, never in scripts; `dbplyr` to push computation to the database; close connections (`on.exit(DBI::dbDisconnect(con))`).

## Testing

- `testthat` tests per function with `test_that("describes behaviour", { ... })`; snapshot tests (`expect_snapshot`) for printed output; fixtures in `tests/testthat/fixtures` with synthetic data.
- Test edge cases: empty data frames, `NA`, single rows, wrong types.
- Mock with `testthat::local_mocked_bindings()`; `with_mock()`, `local_mock()`, `context()`, `expect_is()` and `setup()`/`teardown()` are deprecated in the 3rd edition (use `expect_s3_class()` or `expect_type()`, and test fixtures).

## Performance

- Profile with `profvis` and `bench::mark`.
- Vectorize; preallocate; avoid growing objects in loops; use `data.table`, `arrow`, `duckdb`, or `collapse` for big data; parallelize with `future`/`furrr` where appropriate.

## Moving to production

- Wrap analysis logic into a package with tests; expose via scheduled jobs, `plumber` APIs, or Shiny with proper deployment; containerize with `rocker` images and renv restore; monitor like any service. Log with the `logger` package and `logger::log_layout(logger::layout_json())` so jobs and plumber APIs emit JSON lines (`ccs-logging`); never log credentials or personal data.

## Review checklist

- [ ] styler and lintr clean; renv lockfile updated; no `setwd()` or absolute paths.
- [ ] Functions validated, documented with roxygen2, and tested with testthat.
- [ ] Data read with explicit types and validated; missing values handled deliberately.
- [ ] Seeds set; report renders end to end in CI.
- [ ] No credentials or personal data in code or repository; parameterized SQL.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It is just an analysis script." | Decisions are made on its output. Make it reproducible and reviewed. |
| "`setwd()` works on my machine." | It breaks everywhere else. Use projects and `here()`. |
| "I will rerun the cells in order." | Hidden console state makes results irreproducible. Render from scratch in CI. |
