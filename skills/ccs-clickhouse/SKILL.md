---
name: ccs-clickhouse
description: ClickHouse standard - MergeTree engines, ORDER BY and partition keys, materialized views, ingestion, query tuning. Use for ClickHouse schemas or queries.
---

# ClickHouse Standard

ClickHouse is extremely fast when tables are designed for the queries and data arrives in large batches. Most problems come from a poor `ORDER BY`, too many small inserts, too many partitions, or treating it like an OLTP database. Also load `ccs-sql` and `ccs-data-engineering`.

## When ClickHouse fits

- Fits: high-volume event, log, metrics, clickstream and time-series analytics; real-time dashboards; aggregations over billions of rows with sub-second latency.
- Does not fit: frequent single-row updates and deletes, transactional workloads, highly normalized schemas with many large joins. Use PostgreSQL or a warehouse for those.

## Table engine selection

| Engine | Use for |
| --- | --- |
| `MergeTree` | Default for append-only facts and events |
| `ReplacingMergeTree(version)` | Latest state per key (CDC, upserts); deduplication happens at merge time, so query with `FINAL` or `argMax` patterns where exactness matters |
| `AggregatingMergeTree` | Pre-aggregated rollups with `-State`/`-Merge` combinators, usually fed by materialized views |
| `SummingMergeTree` | Simple additive rollups |
| `CollapsingMergeTree` / `VersionedCollapsingMergeTree` | State changes with sign columns |
| `Replicated*MergeTree` | Self-managed clusters with replication (ClickHouse Cloud uses `SharedMergeTree` automatically) |
| `Distributed` | Querying across shards in self-managed clusters |
| `Dictionary`, `Join`, `Memory`, `Buffer`, `Kafka`, `S3` | Special purposes; use deliberately |

## ORDER BY (primary key) design

The sorting key is the most important design decision. It determines on-disk order, the sparse primary index and compression.

- Order columns from **low to high cardinality** among those used in filters: for example `ORDER BY (tenant_id, event_type, toDate(event_time), user_id)`.
- Put the columns used in the most selective and most frequent `WHERE` clauses first.
- Keep the primary key short (a prefix of `ORDER BY` via `PRIMARY KEY` when the sort key is long).
- Time usually appears after tenant and type, not first, unless queries are always time-range scans across all tenants.
- Validate with `EXPLAIN indexes = 1` that granules are skipped; add data-skipping indexes (`minmax`, `bloom_filter`) only for filters outside the key, and re-check with the same `EXPLAIN`.

## Partitioning

- Partition by month (`toYYYYMM(event_date)`) or day only for very large daily volumes; partitions are for data management (TTL, dropping, moving), not for query speed.
- Keep the number of partitions small (tens to low hundreds); never partition by high-cardinality columns such as user or tenant ID. Too many parts causes `Too many parts` errors and slow merges.

## Data types

- Smallest adequate types: `UInt8/16/32/64`, `Int*`, `Float32` only when precision allows, `Decimal(P, S)` for money.
- `LowCardinality(String)` for columns with fewer than about 10,000 distinct values (status, country, event type).
- `DateTime`/`DateTime64(3, 'UTC')` with explicit time zone; `Date` for days.
- Avoid `Nullable` unless semantically needed (it adds storage and overhead); use defaults instead.
- `Enum8/16` for fixed sets known at design time.
- `JSON` type (production ready from ClickHouse 25.3; do not use it on older versions) or `Map`/`Tuple` for semi-structured data. Declare type hints for known paths (`JSON(user.id UInt64, SKIP debug)`), keep `max_dynamic_paths` at the default 1024 unless measured, and extract hot fields into typed or materialized columns. If a payload is only stored and read whole, use `String`.
- Codecs for specific columns: `Delta`/`DoubleDelta` + `ZSTD` for timestamps and monotonic counters, `Gorilla` for floats in metrics, `ZSTD(3)` as a general default for large strings.

```sql
CREATE TABLE analytics.events
(
    tenant_id      UInt32,
    event_type     LowCardinality(String),
    event_time     DateTime64(3, 'UTC') CODEC(Delta, ZSTD(3)),
    event_date     Date MATERIALIZED toDate(event_time),
    user_id        UInt64,
    session_id     UUID,
    country        LowCardinality(String),
    properties     JSON,
    ingested_at    DateTime DEFAULT now()
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(event_date)
ORDER BY (tenant_id, event_type, event_date, user_id)
TTL event_date + INTERVAL 13 MONTH DELETE
SETTINGS index_granularity = 8192;
```

## Ingestion

- **Batch inserts**: at least thousands to hundreds of thousands of rows per insert, at most around one insert per second per table. Small frequent inserts create too many parts.
- When clients cannot batch, enable **async inserts** (`async_insert = 1`, `wait_for_async_insert = 1` for durability) or buffer in Kafka and use the Kafka table engine or ClickPipes.
- Insert deduplication: replicated and cloud tables deduplicate identical retried blocks; use `insert_deduplication_token` for idempotent retries.
- Load from object storage with the `s3` table function or `S3Queue` engine; use Parquet/Native formats for efficiency.
- Do not use `ALTER TABLE ... UPDATE/DELETE` mutations for routine changes; they rewrite the affected columns or whole parts. Use `ReplacingMergeTree`, lightweight `DELETE FROM` sparingly, or TTL. Lightweight `UPDATE` is beta, needs `SETTINGS enable_block_number_column = 1, enable_block_offset_column = 1` on the table, and is meant for changes to up to about 10 percent of a table; batch statements and test it before relying on it in production.

## Materialized views and projections

- Incremental materialized views (`CREATE MATERIALIZED VIEW ... TO target_table`) transform rows at insert time into rollup tables (`AggregatingMergeTree` with `-State` functions). Query rollups with `-Merge` functions.
- Always use the `TO` form with an explicit target table so schema and engine are controlled.
- Materialized views only see new inserts; backfill historical data explicitly.
- Refreshable materialized views for periodic full recomputations.
- Projections for alternative sort orders or pre-aggregations on the same table when queries filter on different keys; they add storage and insert cost.

## Querying

- Filter on the sorting key prefix; select only needed columns; avoid `SELECT *`.
- `PREWHERE` is applied automatically for selective filters; use explicitly when helpful.
- Aggregation functions: `uniq`/`uniqCombined` for approximate distinct counts, `uniqExact` only when needed; `quantileTDigest`/`quantiles` for percentiles; `argMax(value, version)` for latest-value lookups instead of `FINAL` on large ranges.
- Joins: put the smaller table on the right side (it is loaded into memory by the default hash join); prefer **dictionaries** for dimension lookups (`dictGet`); denormalize at ingestion where practical; consider `join_algorithm = 'grace_hash'` or `'partial_merge'` for large right tables.
- Set query limits for users and apps: `max_execution_time`, `max_memory_usage`, `max_rows_to_read`, `max_result_rows`, via settings profiles and quotas.
- Use parameterized queries (`{name:Type}` syntax) from applications; never concatenate values.

## TTL and storage

- `TTL ... DELETE` for retention; `TTL ... TO VOLUME 'cold'` for tiered storage on self-managed clusters; ClickHouse Cloud separates storage automatically.
- Column-level TTL to drop detailed fields earlier than aggregates.

## Cluster operations (self-managed)

- ClickHouse Keeper (not ZooKeeper) for replication coordination; at least three Keeper nodes.
- Replicated tables on every node; `Distributed` tables over shards with a sharding key that spreads load and keeps related data together (for example `cityHash64(tenant_id)`).
- `ON CLUSTER` DDL or migration tooling that applies DDL consistently.
- Backups with `BACKUP ... TO S3` on a schedule, with restore tests.
- Prefer ClickHouse Cloud unless there is a strong reason to operate clusters.

## Security

- Separate users and roles per application and team with least privilege (`GRANT SELECT ON analytics.* TO role_bi`); row policies for tenant isolation (`CREATE ROW POLICY ... USING tenant_id = ...`).
- TLS for all client connections; IP allow-lists or private endpoints.
- Prefer SQL-driven access control (`CREATE USER`, `CREATE ROLE`, `GRANT`) kept in migrations over hand-edited XML. Passwords are stored only as SHA-256 or bcrypt hashes; service credentials come from a secret manager.
- Settings profiles with readonly mode for BI users.

## Monitoring

- `system.query_log` (slow and heavy queries), `system.parts` (part counts per partition), `system.merges`, `system.mutations`, `system.replication_queue`, `system.errors`, `system.asynchronous_metrics`.
- Alert on: active parts per partition above 300 (inserts are delayed at 1000 and rejected with `Too many parts` at 3000 by default), replication lag, failed mutations, disk usage, memory limit errors, query error rate.

## Schema migrations

- Version DDL in the repository and apply with a migration tool (golang-migrate, clickhouse-migrations, Atlas, or dbt-clickhouse for transformations).
- Changing `ORDER BY` requires creating a new table and backfilling (`INSERT INTO new SELECT * FROM old`), then swapping with `EXCHANGE TABLES`.
- Adding columns is cheap; changing types may trigger mutations; plan large changes.

## Review checklist

- [ ] Engine chosen for the access pattern; `ORDER BY` matches the most common filters, low to high cardinality.
- [ ] Monthly (or coarser) partitions; no high-cardinality partition keys.
- [ ] Compact types, `LowCardinality`, codecs; minimal `Nullable`.
- [ ] Inserts batched or async; no routine mutations; JSON columns have type hints and `SKIP` paths; alerts at 300 parts per partition.
- [ ] Rollups via `TO` materialized views with state/merge functions; backfill plan documented.
- [ ] Query limits, row policies, TLS; monitoring of parts, merges and query log.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Insert each event as it arrives." | Thousands of tiny parts will throttle the server. Batch or use async inserts. |
| "Partition by customer for faster queries." | Partitions are not indexes. Put the customer in the ORDER BY. |
| "Just use FINAL everywhere." | `FINAL` merges at query time and can be slow on large ranges. Design with `argMax` or rollups. |
| "We will fix the ORDER BY later." | Changing it means rewriting the table. Design it from the query patterns now. |
