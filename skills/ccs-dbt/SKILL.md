---
name: ccs-dbt
description: dbt standard - staging, intermediate and marts layers, sources, materializations, incremental models, tests, contracts. Use for dbt projects.
---

# dbt Standard

dbt turns SQL transformations into a tested, documented, version-controlled software project. These rules follow dbt Labs' best practice guides. Also load `ccs-data-modeling` (grain, facts, dimensions, SCDs), `ccs-sql`, `ccs-data-engineering` and the warehouse skill (`ccs-bigquery-dataform`, `ccs-snowflake`, `ccs-clickhouse`).

## When to use

- Creating or changing a dbt project, model, test, snapshot, seed, macro or CI job.
- Reviewing dbt pull requests, or migrating SQL scripts and stored procedures into dbt.

## Version and baseline

- Pin the dbt version (`dbt-core==1.12.*` plus the adapter, or the current dbt v2 release) in `requirements.txt` or the container image, and the same in CI and production. Each minor is supported for one year: use 1.12 or v2.0; v1.11 reaches end of life on 2026-12-18 and v1.10 is deprecated (check `docs.getdbt.com/docs/dbt-versions/core`).
- Treat deprecation warnings as failures in CI: `dbt parse --no-partial-parse --warn-error-options '{"error": ["Deprecations"]}'`.
- Pin every package in `packages.yml` (`version:` or git `revision:`) and commit `package-lock.yml`.

## Project structure

```
dbt_project.yml
packages.yml               dbt-utils, dbt-expectations, dbt-date, elementary (pinned versions)
selectors.yml
models/
  staging/
    <source>/
      _<source>__sources.yml
      _<source>__models.yml
      stg_<source>__<entity>.sql
  intermediate/
    <domain>/
      _int_<domain>__models.yml
      int_<entity>__<verb>.sql
  marts/
    <domain>/
      _<domain>__models.yml
      fct_<process>.sql
      dim_<entity>.sql
  utilities/               date spines and helpers
seeds/                     small static reference data only (CSV), with column types configured
snapshots/                 SCD2 snapshots
macros/                    project macros with docs
tests/                     singular tests
analyses/                  ad hoc analyses (compiled, not run)
```

## Layer rules

| Layer | Materialization (default) | Rules |
| --- | --- | --- |
| Sources | n/a | Declared in YAML with `loaded_at_field` and freshness; never `select` from raw tables directly in models |
| Staging `stg_` | view (or table for heavy sources) | One model per source table; rename to standard names, cast types, light cleaning, deduplicate; no joins (except to unnest), no aggregations; only layer that uses `source()` |
| Intermediate `int_` | ephemeral or view | Purpose-built transformations (joins, pivots, re-graining); not exposed to end users |
| Marts `fct_`, `dim_` | table or incremental | Business-defined entities and processes; wide, documented, tested, contracted; exposed to BI and consumers |

- Reference models only with `{{ ref() }}` and sources with `{{ source() }}`; never hardcode database or schema names.
- Dependencies flow staging to intermediate to marts; no cross-domain references to another domain's intermediate models without a documented reason.

## Model style

- One CTE per referenced model at the top (`with orders as (select * from {{ ref('stg_shop__orders') }})`), then logical CTEs, then `final`, then `select * from final`.
- Explicit column lists in logical CTEs and final output.
- Standard column naming in staging: primary keys `<entity>_id`, booleans `is_`/`has_`, timestamps `<event>_at` in UTC, dates `<event>_date`, money in minor units or explicit currency columns.
- Keep Jinja minimal; logic belongs in SQL. Macros only for repeated patterns, documented with arguments. SQLFluff with the dbt templater in CI.

```sql
with orders as (select * from {{ ref('stg_shop__orders') }}),
payments as (select * from {{ ref('stg_payments__payments') }}),
final as (select orders.order_id, sum(payments.amount_minor) as paid_amount_minor
          from orders left join payments on orders.order_id = payments.order_id group by 1)
select * from final
```

The full layered example (aggregation CTE, explicit columns, left join) is in `references/model-example.md`.

## Incremental models

```sql
{{
  config(
    materialized = 'incremental',
    unique_key = 'order_id',
    incremental_strategy = 'merge',
    on_schema_change = 'append_new_columns',
    partition_by = {'field': 'ordered_at', 'data_type': 'timestamp', 'granularity': 'day'},
    cluster_by = ['customer_id']
  )
}}

select ...
from {{ ref('stg_shop__orders') }}
{% if is_incremental() %}
where updated_at >= (select timestamp_sub(max(updated_at), interval 3 day) from {{ this }})
{% endif %}
```

- Always define `unique_key` with `merge`/`delete+insert`. Strategy per adapter: BigQuery `merge` or `insert_overwrite` (cheaper partition replacement), Snowflake `merge` or `delete+insert`, Databricks `merge` or `replace_where`, ClickHouse `delete+insert` or `append` with ReplacingMergeTree, Postgres/Redshift `delete+insert`/`merge`. Use `microbatch` (dbt 1.9+) for large time-series models.
- Include a lookback window for late data (the example above uses BigQuery syntax) and keep predicates prunable.
- Set `on_schema_change` deliberately (`fail` for contracted models).
- Test `dbt build --full-refresh -s model` on a schedule or before major releases.

## Snapshots

- Use snapshots for SCD Type 2 history of mutable source tables; `timestamp` strategy when a reliable `updated_at` exists, otherwise `check` with explicit `check_cols`.
- Define new snapshots in YAML (dbt 1.9+) and set `hard_deletes: invalidate` so deleted source rows close their validity range:

```yaml
snapshots:
  - name: snp_customers
    relation: ref('stg_app__customers')
    config: { schema: snapshots, unique_key: customer_id, strategy: check, check_cols: [segment, country_code], hard_deletes: invalidate }
```

- Snapshot raw sources (or light staging), not marts. Snapshots cannot be rebuilt from sources, so give the schema its own restricted role, back it up, and never `--full-refresh` it.

## Tests

Minimum per model:
- Primary key: `unique` and `not_null` (or `dbt_utils.unique_combination_of_columns` for composite grains).
- Foreign keys: `relationships` to dimensions.
- Enums: `accepted_values`.
- Business rules: `dbt_utils.expression_is_true`, `dbt_expectations` tests (ranges, row counts, recency).
- Sources: freshness thresholds (`warn_after`, `error_after`) and key tests.
- **Unit tests** (dbt 1.8+) for complex SQL logic (case statements, window functions, date logic) with mocked inputs and expected outputs. Run them in dev and CI only: `dbt build --exclude-resource-type unit_test` in production.
- Severity: `error` for keys and contracts; `warn` with thresholds (`warn_if`, `error_if`) for data quality signals.
- Store failures (`--store-failures`) for triage; use elementary or the dbt platform for test history.

```yaml
models:
  - name: fct_orders
    description: "One row per order."
    config: { contract: { enforced: true }, meta: { owner: team-data-commerce, tier: 1 } }
    columns:                       # an enforced contract lists every returned column
      - name: order_id
        data_type: string          # adapter-specific: int64 on BigQuery, number on Snowflake
        constraints: [{ type: not_null }]
        data_tests: [unique, not_null]
      - name: status
        data_type: string
        data_tests: [{ accepted_values: { arguments: { values: ['PLACED', 'PAID', 'CANCELLED'] } } }]

unit_tests:
  - name: test_paid_amount_ignores_failed_payments
    model: fct_orders
    given:
      - { input: "ref('stg_shop__orders')", rows: [{ order_id: "o1", customer_id: "c1", status: "PAID", updated_at: "2026-12-01" }] }
      - { input: "ref('stg_payments__payments')", rows: [{ order_id: "o1", status: "FAILED", amount_minor: 1000 }] }
    expect: { rows: [{ order_id: "o1", paid_amount_minor: 0 }] }
```

The complete version (relationships test, every column, two-input unit test) is in `references/contract-and-tests.md`.

## Contracts, versions and access

- Enforce **model contracts** on public marts (column names, data types, constraints). An enforced contract must declare every column the model returns, with adapter-specific `data_type` names. Constraints are ignored on views (dbt warns), so contracted marts are `table` or `incremental`.
- Since dbt 1.10, pass generic test arguments under `arguments:` (required in dbt Fusion).
- Use **model versions** for breaking changes to contracted models, with a deprecation date on old versions.
- Set `access: public | protected | private` and groups for multi-team projects; use dbt Mesh (cross-project refs) for large organisations.

## Documentation and exposures

- Every model and column documented in YAML; use doc blocks for shared definitions.
- Owners and tiers in `meta`; exposures for dashboards, ML models and applications that depend on marts, so impact analysis covers downstream consumers.
- Publish docs (`dbt docs generate` or the dbt platform catalog) and push metadata to the data catalog (see `ccs-metadata-management`).

## Environments and CI/CD

- Targets: `dev` (per-developer schema, for example `dbt_<user>`), `ci` (ephemeral schema per PR), `prod`.
- Credentials from secret environment variables (`{{ env_var('DBT_ENV_SECRET_SNOWFLAKE_PRIVATE_KEY') }}`; the `DBT_ENV_SECRET_` prefix makes dbt scrub values from logs), using key-pair or OAuth rather than passwords; never committed in `profiles.yml`.
- **Slim CI** on every PR: `dbt build --select state:modified+ --defer --state <prod-manifest>` so only changed models and their children build, deferring unchanged parents to production. Add `--empty --exclude-resource-type snapshot` to validate compilation and contracts with zero-row builds in the ephemeral CI schema only (it also empties seeds and views, and an empty snapshot run with `hard_deletes: invalidate` closes every current row), and `dbt clone` to seed the CI schema from production.
- Production runs via dbt platform jobs or an orchestrator (Airflow with Cosmos, Dagster, Prefect) using `dbt build` (runs, tests, snapshots, seeds in DAG order) with selectors per schedule.
- Run `dbt source freshness` before downstream models; fail the job when a source is past `error_after`.
- Developer and CI credentials never write to production schemas.
- Lint with SQLFluff and `dbt-project-evaluator` to enforce structure rules.

## Performance

- Materialize heavy, reused logic as tables; keep views light; use incremental models for large facts, partitioned and clustered per warehouse.
- Avoid deeply chained ephemeral models (they inline into huge queries).
- Monitor run times (`run_results.json`, elementary) and optimise the slowest models first; set `threads` to warehouse capacity.

## Semantic layer

- Define metrics once (MetricFlow semantic models and metrics) on top of marts, so BI tools and applications share definitions; document metric owners.

## Review checklist

- [ ] Model in the right layer and folder with correct prefix; only `ref()`/`source()` references.
- [ ] Import CTEs, logical CTEs, final select; explicit columns; SQLFluff clean.
- [ ] Primary key, relationship and accepted value tests; unit tests for complex logic; source freshness.
- [ ] Incremental config with unique key, lookback and working full refresh.
- [ ] Contracts on public marts; docs and owners in YAML; exposures for consumers.
- [ ] dbt and packages pinned; deprecations fail CI; snapshots set `hard_deletes` and never run with `--empty`; unit tests excluded in production.
- [ ] Slim CI passes; no credentials in the repo.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Selecting from the raw table directly is quicker." | It bypasses sources, freshness and lineage. Declare the source and build a staging model. |
| "Tests can come later." | Untested marts ship wrong numbers silently. Keys and relationships take two minutes to add. |
| "Full refresh never needs to work." | Then you cannot recover from logic bugs. Test it periodically. |
| "Jinja makes it DRY." | Over-templated SQL is unreadable. Prefer plain SQL; macro only true repetition. |
