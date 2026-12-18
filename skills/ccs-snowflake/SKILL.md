---
name: ccs-snowflake
description: Snowflake standard - environment layout, RBAC, warehouse sizing and auto-suspend, cost, data loading, performance. Use for Snowflake work.
---

# Snowflake Standard

Snowflake separates storage and compute; cost is driven mostly by warehouse uptime. Design roles and warehouses carefully, write prunable queries, and manage every object as code. Also load `ccs-sql`, `ccs-data-engineering` and `ccs-dbt` where relevant.

## When to use

- Designing Snowflake accounts, databases, roles, warehouses, resource monitors or loading pipelines.
- Writing or reviewing Snowflake SQL, dynamic tables, tasks, masking policies or infrastructure as code.

## Account and object layout

- Separate environments by database (`RAW_PROD`, `ANALYTICS_PROD`, `ANALYTICS_DEV`) or by account for strict isolation (regulated clients). Use Snowflake organizations for multi-account setups.
- Layers as databases or schemas: `RAW` (landing, per source schema), `STAGING`, `INTERMEDIATE`, `MARTS` (per domain schema), plus `SANDBOX` with transient tables and retention policies.
- Naming: uppercase unquoted identifiers (Snowflake folds unquoted names to uppercase); never quoted mixed-case identifiers. `snake_case` words, for example `MARTS.FINANCE.FCT_ORDERS`.
- Transient tables and schemas for staging and scratch data (no Fail-safe cost); permanent tables for marts and raw sources of record.
- Object tags (`OWNER`, `DOMAIN`, `CLASSIFICATION`, `COST_CENTER`) on databases, schemas, warehouses and sensitive columns.

## Access control (RBAC)

- Never use `ACCOUNTADMIN` for daily work or as a default role, and never create objects with it; limit it to two or three break-glass users with MFA and a monitored mailbox. Use `SYSADMIN` for object ownership and `SECURITYADMIN`/`USERADMIN` for grants and users.
- **Access roles** own privileges on objects (`AR_MARTS_FINANCE_READ`, `AR_MARTS_FINANCE_WRITE`); **functional roles** represent jobs (`FR_FINANCE_ANALYST`, `FR_TRANSFORMER`) and are granted access roles. Users and service accounts get functional roles only.
- Use future grants so new objects inherit privileges, and managed access schemas so only the schema owner (or a role with MANAGE GRANTS) can grant on objects.
- Service users are created with `TYPE = SERVICE` and use key-pair authentication, OAuth or programmatic access tokens (workload identity federation where available). Snowflake is blocking passwords for service users and password-only sign-in for humans in 2026 (phased per account), and `LEGACY_SERVICE` is being migrated to `SERVICE`; inventory `TYPE` with `SHOW USERS` now. Migrate any `LEGACY_SERVICE` user to `SERVICE` and unset its password now rather than waiting for enforcement; programmatic access tokens for service users require a network policy. Humans use SSO with MFA.
- Network policies restricting access to known IP ranges or private connectivity (PrivateLink/Private Service Connect).

## Warehouses and cost

- Separate warehouses per workload: `WH_LOAD`, `WH_TRANSFORM`, `WH_BI`, `WH_DATA_SCIENCE`, and per environment. This isolates performance and attributes cost.
- Start small (X-Small/Small) and size up only when the query profile shows spilling or long queueing; scale out with multi-cluster warehouses for concurrency (BI), not size.
- `AUTO_SUSPEND = 60` seconds for load and transform warehouses, `AUTO_RESUME = TRUE`. Every resume bills a 60-second minimum and suspension drops the warehouse cache, so for BI warehouses with queries every few minutes use a longer value (for example 300) and confirm with `WAREHOUSE_METERING_HISTORY`.
- **Resource monitors** with credit quotas and notify/suspend actions on every warehouse and at account level.
- `STATEMENT_TIMEOUT_IN_SECONDS` and `STATEMENT_QUEUED_TIMEOUT_IN_SECONDS` set per warehouse.
- Query tags (`ALTER SESSION SET QUERY_TAG = '{"pipeline":"orders","model":"fct_orders"}'`) from pipelines and dbt for attribution.
- Review `SNOWFLAKE.ACCOUNT_USAGE` (`WAREHOUSE_METERING_HISTORY`, `QUERY_HISTORY`) weekly; watch serverless features (Snowpipe, auto-clustering, search optimization, materialized views) costs.

## Table design and performance

- Snowflake micro-partitions data automatically by load order; good natural ordering (loading by date) gives good pruning.
- Add a **clustering key** only for large tables (multi-terabyte) whose queries filter on columns not aligned with load order, and verify with `SYSTEM$CLUSTERING_INFORMATION`. Auto-clustering costs credits.
- **Search optimization service** for selective point lookups on large tables; **query acceleration** for outlier queries; enable only after measurement.
- Use proper types: `NUMBER(38, s)` for money, `TIMESTAMP_TZ` or `TIMESTAMP_NTZ` in UTC consistently, `VARIANT` for semi-structured data only where the schema is genuinely flexible (flatten frequently used fields into typed columns in staging).

### Query best practices

- Select needed columns (columnar storage); filter on columns that prune micro-partitions; avoid functions on filter columns.
- Use `QUALIFY` for window filters; `MERGE` for upserts; `INSERT OVERWRITE` only for full-table replacement (it truncates the entire table); to replace a date range use `DELETE ... WHERE <range>` plus `INSERT` in one transaction, or `MERGE`.
- Avoid row-by-row operations, cursors in procedures and exploding joins; check the **Query Profile** for "Bytes spilled to remote storage", poor pruning ("Partitions scanned" close to "Partitions total"), and exploding joins.
- Result cache returns identical queries for free within 24 hours if data is unchanged; do not defeat it with volatile functions unnecessarily.
- Use bind variables from applications (connectors support `?`/`:1`/`%s` bindings); never string concatenation.

## Loading data

- Bulk: `COPY INTO` from external stages (S3, GCS, Azure) with storage integrations (no embedded credentials), file formats defined as objects, `ON_ERROR` policy chosen deliberately, and validation (`VALIDATION_MODE`).
- Continuous: Snowpipe (auto-ingest from cloud events) or Snowpipe Streaming / Kafka connector for low latency.
- Files sized 100 to 250 MB compressed for parallel loading.
- Keep raw data immutable with load metadata (`METADATA$FILENAME`, `METADATA$FILE_LAST_MODIFIED`, load timestamp).

## Transformations in Snowflake

- Prefer dbt for SQL transformations (see `ccs-dbt`).
- **Streams and tasks** for CDC-driven incremental processing inside Snowflake: tasks with `WHEN SYSTEM$STREAM_HAS_DATA()`, serverless or dedicated warehouses, task graphs with error notifications.
- **Dynamic tables** for declarative pipelines with a `TARGET_LAG` (minimum 60 seconds; `DOWNSTREAM` on intermediate tables). Set `REFRESH_MODE` explicitly (`ADAPTIVE` is the documented choice for incremental workloads) because `AUTO` resolves from the query at creation; check the resolved mode and refresh cost in `DYNAMIC_TABLE_REFRESH_HISTORY`.
- Snowpark (Python, Java, Scala) for logic awkward in SQL; push computation down rather than pulling data to clients; package dependencies from the Anaconda channel or artifact repository with pinned versions.

## Data protection and governance

- **Dynamic data masking** policies on personal and confidential columns, conditioned on roles; apply through **tag-based masking** so classification drives protection.
- **Row access policies** for tenant or region isolation.
- **Object tagging** and classification (`SYSTEM$CLASSIFY` / automatic classification) for sensitive data discovery.
- **Access history** for auditing who read which columns.
- Time Travel retention set per table class (1 day default; up to 90 days on Enterprise for critical tables); Fail-safe for permanent tables.
- **Zero-copy cloning** for creating dev/test environments, but clones of production containing personal data must be masked or restricted under the same policies.
- Tri-Secret Secure / customer-managed keys for restricted data where contracts require.
- Secure views and secure UDFs for sharing logic without exposing definitions; Secure Data Sharing for external consumers instead of exporting files.

## Infrastructure as code

- Manage warehouses, roles, grants, databases, schemas, integrations and policies with Terraform (Snowflake provider) or Snowflake's declarative tools (`CREATE OR ALTER`, Snowflake CLI, DCM Projects with `PLAN` before `DEPLOY`; some DCM object types are still preview, so check the docs); manage schema migrations with schemachange or dbt. Review the plan or diff in the pull request.
- No manual DDL in production; changes via pull requests and pipelines.

## Review checklist

- [ ] Objects in the right database/schema by environment and layer; uppercase unquoted identifiers; tags applied.
- [ ] Access via functional and access roles; no ACCOUNTADMIN usage; service users `TYPE = SERVICE` with key-pair, OAuth or PAT (network policy), no passwords.
- [ ] Dynamic tables set `REFRESH_MODE` and `TARGET_LAG` explicitly; BI warehouse `AUTO_SUSPEND` justified by metering history.
- [ ] Warehouses right-sized with auto-suspend, timeouts and resource monitors; query tags set.
- [ ] Queries prune partitions, select explicit columns, use bind variables; profile checked for spills.
- [ ] Masking and row access policies on sensitive data; clones governed.
- [ ] All objects defined as code and deployed through the pipeline.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Bigger warehouse, faster queries." | Often just more cost. Fix pruning and spills first; scale up only with profile evidence. |
| "One warehouse for everything is simpler." | Then BI users queue behind transformations and cost is unattributable. Separate by workload. |
| "ACCOUNTADMIN avoids permission errors." | It is the keys to the kingdom. Grant the specific role instead. |
| "Clustering keys on every table." | Auto-clustering burns credits. Use them only where pruning is measurably poor on large tables. |
