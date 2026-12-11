---
name: ccs-bigquery-dataform
description: Google BigQuery and Dataform standard - dataset and project layout, partitioning and clustering, cost control (bytes scanned, dry runs, reservations, editions), query best practices, MERGE and incremental patterns, scripting and stored procedures, BigQuery ML and remote functions, security (IAM, authorized views, row-level and column-level security with policy tags, CMEK, VPC-SC), Dataform repository structure, SQLX configs, incremental tables, assertions, unit tests, workflow configurations, environments and release management. Use when writing or reviewing BigQuery SQL, designing BigQuery tables or datasets, building or reviewing Dataform pipelines, or optimizing BigQuery cost and performance.
---

# BigQuery and Dataform Standard

BigQuery is fast and serverless, which makes it easy to scan terabytes by accident. Design tables for pruning, write queries that scan only what they need, and manage transformations in Dataform with tests. Also load `ccs-sql` and `ccs-data-engineering`. Deeper patterns are in `references/bigquery-patterns.md`.

## Project and dataset layout

- Separate GCP projects per environment (`acme-data-dev`, `acme-data-staging`, `acme-data-prod`); optionally separate projects for ingestion, transformation and consumption to isolate billing and IAM.
- Datasets by layer and domain: `raw_<source>`, `stg_<source>`, `int_<domain>`, `mart_<domain>`, plus `assertions` and `sandbox_<user>` (with default table expiration).
- Dataset location chosen once per data residency requirement (for example `asia-south1`, `EU`); all joined datasets in the same location.
- Default table expiration on sandbox and temporary datasets; labels on datasets and tables (`owner`, `domain`, `env`, `classification`).

## Table design

- **Partition** large tables (roughly over 1 GB or growing): by a `DATE`/`TIMESTAMP` column used in filters (time-unit column partitioning), by ingestion time for raw append-only data, or integer range where appropriate. Daily partitions by default; monthly for low-volume long histories.
- **Require partition filters** on large partitioned tables (`require_partition_filter = true`) to prevent full scans.
- **Cluster** on up to four columns frequently used in filters and joins, ordered by filter frequency and cardinality (for example `tenant_id`, `customer_id`, `status`).
- **Partition expiration** to enforce retention on raw and event data.
- Use proper types: `NUMERIC`/`BIGNUMERIC` for money (or `INT64` minor units), `TIMESTAMP` for instants (UTC), `DATE` for calendar dates, `JSON` type for semi-structured payloads you must keep, `STRUCT`/`ARRAY` (nested and repeated fields) to avoid expensive joins for one-to-many data that is read together.
- Column descriptions and policy tags on every production table (see metadata as code in Dataform below).

## Query best practices (cost and performance)

- **Select only needed columns**: BigQuery bills by columns scanned. Never `SELECT *` on large tables; use `SELECT * EXCEPT(...)` only in staging models over narrow tables.
- **Filter on the partition column** with constant or parameter expressions (not functions of the column) so pruning works. Filter on clustering columns too.
- `LIMIT` does not reduce bytes scanned on non-clustered tables; use table preview or filters for exploration.
- **Dry run** queries (`bq query --dry_run`, API `dryRun: true`, or the console estimate) before running large ad hoc queries and backfills.
- Use `QUALIFY` for window filtering; `APPROX_COUNT_DISTINCT` and HLL functions when exactness is not required.
- Avoid `ORDER BY` without `LIMIT` on large results; avoid cross joins and skewed join keys; filter before joining; join large tables to small ones (put the largest table first is no longer required, but reduce inputs early).
- Avoid repeatedly transforming the same data in views queried often; materialize with tables, incremental models or materialized views.
- Use query parameters (`@start_date`) from applications; never string-format values into SQL.
- Watch `INFORMATION_SCHEMA.JOBS` for expensive queries by user and label; label jobs from pipelines (`job labels: pipeline=..., model=...`).

## Cost governance

- Choose pricing deliberately: on-demand (per TiB scanned) for spiky, small workloads; Editions with reservations and autoscaling slots for steady or large workloads. Assign reservations per environment or workload.
- Set custom quotas (per-user and per-project daily bytes) and budget alerts.
- `maximum_bytes_billed` on scheduled and application queries.
- Physical vs logical storage billing per dataset chosen by compression ratio; long-term storage happens automatically after 90 days unmodified, so avoid needless rewrites of old partitions.

## DML and incremental patterns

- Prefer partition-replacing writes or `MERGE` on business keys for idempotency (see `ccs-data-engineering`).
- Limit `MERGE` target scans with a partition predicate in the `ON` clause.
- Avoid high-frequency single-row DML; batch, or use the Storage Write API for streaming ingestion (exactly-once with committed streams).
- Use `CREATE OR REPLACE TABLE ... AS` for full refreshes of small tables; table snapshots and time travel (default 7 days, configurable) for recovery.

## Security

- IAM at dataset level (or table level when needed), granted to groups and service accounts, never to individual users for production.
- Separate roles: `bigquery.dataViewer` for consumers, `dataEditor` for pipelines on their own datasets, `jobUser` in the project running queries.
- **Column-level security** with Data Catalog / Dataplex policy tags on personal and confidential columns; dynamic data masking rules for analysts.
- **Row-level security** with row access policies for tenant or region isolation.
- **Authorized views / authorized datasets** to share subsets without granting access to underlying tables.
- CMEK for restricted data where required; VPC Service Controls perimeters for sensitive projects to prevent exfiltration.
- Audit logs (data access) enabled and exported for restricted datasets.
- Never use personal credentials in pipelines; use service accounts with workload identity.

## Dataform standards

### Repository layout

```
workflow_settings.yaml        defaultProject, defaultDataset, defaultLocation, vars, dataformCoreVersion
definitions/
  sources/<source>.sqlx       declarations of raw tables
  staging/<source>/stg_<source>__<entity>.sqlx
  intermediate/<domain>/int_<entity>__<verb>.sqlx
  marts/<domain>/fct_<process>.sqlx, dim_<entity>.sqlx
  assertions/                 custom assertions
  tests/                      unit tests
includes/                     JavaScript constants and helper functions (pure, documented)
```

### SQLX conventions

```sqlx
config {
  type: "incremental",
  schema: "mart_commerce",
  description: "One row per order. Revenue in INR minor units.",
  uniqueKey: ["order_id"],
  bigquery: {
    partitionBy: "DATE(order_ts)",
    clusterBy: ["customer_id", "status"],
    requirePartitionFilter: true,
    updatePartitionFilter: "order_ts >= timestamp_sub(current_timestamp(), interval 35 day)",
    partitionExpirationDays: 2555,
    labels: { owner: "team-data-commerce", tier: "1" }
  },
  assertions: {
    uniqueKey: ["order_id"],
    nonNull: ["order_id", "customer_id", "order_ts"],
    rowConditions: ["total_amount_minor >= 0"]
  },
  columns: {
    order_id: "Business key of the order.",
    customer_email: { description: "Customer email at order time.", bigqueryPolicyTags: ["projects/acme/locations/asia-south1/taxonomies/123/policyTags/456"] }
  },
  tags: ["commerce", "hourly"]
}

pre_operations {
  declare lookback_ts default (
    ${when(incremental(),
      `select coalesce(timestamp_sub(max(updated_at), interval 3 day), timestamp("2000-01-01"))
       from ${self()}
       where order_ts >= timestamp_sub(current_timestamp(), interval 35 day)`,
      `select timestamp("2000-01-01")`)}
  );
}

select
  order_id,
  customer_id,
  customer_email,
  status,
  total_amount_minor,
  order_ts,
  updated_at
from ${ref("stg_shop__orders")}
where updated_at >= lookback_ts
qualify row_number() over (partition by order_id order by updated_at desc) = 1
```

Rules:
- With `requirePartitionFilter`, every read of `${self()}` and the generated merge (`updatePartitionFilter`) must carry a partition predicate. Changes to rows older than that window (35 days here) need a separate, reviewed backfill path.
- Base the incremental lookback on the change timestamp (`updated_at`), not the event timestamp, so late status changes are picked up.
- Always use `${ref()}` (never hardcoded project.dataset.table names) so dependencies, environments and lineage work.
- Every table has `description`, column descriptions, assertions on keys, and labels.
- Incremental models: `uniqueKey` for merges, a lookback window for late data, partition filters in the incremental predicate, and a tested full-refresh path.
- Use `type: "view"` for light logic over small data; `table` or `incremental` for heavy or frequently queried models; materialized views only for supported aggregations.
- Keep JavaScript in `includes/` small, pure and documented; prefer SQL over clever JS generation.
- Assertions as `dependencies` for downstream models where bad data must block (`dependOnDependencyAssertions`).
- Unit tests (`type: "test"`) for complex transformation logic with fixture inputs.

### Environments and releases

- Development workspaces write to developer-suffixed schemas (`schemaSuffix`) in the dev project.
- Release configurations per environment compile from a git branch or tag with environment `vars`, project and schema suffix overrides.
- Workflow configurations schedule tagged subsets (`hourly`, `daily`) with a dedicated service account; failures alert the owning team.
- Pull requests run `dataform compile` and SQLFluff in CI; optionally a dry-run execution against dev.
- Production deployments from the main branch only; no direct edits in production workspaces.

## Review checklist

- [ ] Large tables partitioned (with partition filter required) and clustered on filter columns.
- [ ] Queries select explicit columns and prune partitions; dry run checked for big jobs.
- [ ] Incremental logic idempotent with lookback and `uniqueKey`.
- [ ] `${ref()}` everywhere; descriptions, column docs, labels, assertions present.
- [ ] Policy tags and row access policies on restricted data; IAM via groups and service accounts.
- [ ] Cost controls: `maximum_bytes_billed`, labels, quotas, budget alerts.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "`LIMIT 10` keeps the query cheap." | Bytes scanned are the same. Filter partitions and select columns. |
| "We do not need partitions, BigQuery is fast." | Fast and expensive. Unpartitioned scans multiply cost with every query. |
| "Hardcoding the table name is quicker than ref()." | It breaks environments, lineage and dependency ordering. Use `ref()`. |
| "Assertions slow the pipeline." | Bad data reaching finance dashboards is slower. Keep assertions on keys and critical rules. |
