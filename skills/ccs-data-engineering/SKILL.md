---
name: ccs-data-engineering
description: Data pipeline standard - layers, idempotent incremental loads, schema contracts, data quality, orchestration, backfills. Use for ETL, ELT or streaming pipelines.
---

# Data Engineering

Data pipelines are production software whose bugs are silent: wrong numbers look like right numbers. Build them to be idempotent, observable, tested and documented.

## When to use

- New or changed batch or streaming pipelines, ingestion, CDC.
- Warehouse/lakehouse modelling (BigQuery, Snowflake, Redshift, Databricks, Synapse).
- dbt, Dataform, Spark, Beam/Dataflow, Flink, Airflow, Dagster, Prefect work.
- Data quality incidents and backfills.

Also load `ccs-data-modeling` for fact and dimension design, `ccs-sql` for SQL style and `ccs-bigquery-dataform` for BigQuery-specific rules.

## Architecture

Use clear layers with one responsibility each:

| Layer | Also called | Contents | Rules |
| --- | --- | --- | --- |
| Raw / landing | bronze | Source data exactly as received, plus ingestion metadata | Append-only, immutable, never edited by hand, partitioned by ingestion date |
| Staging | silver (part) | One model per source table: renamed, typed, deduplicated, light cleaning | 1:1 with sources, no joins across sources, no business logic |
| Core / intermediate | silver | Conformed entities, business keys, joins, history (SCD2) | Business logic lives here, tested |
| Marts / serving | gold | Facts and dimensions or wide tables for consumers | Documented, owned, versioned contracts |

Rules:
- Data flows one way: raw to staging to core to marts. No mart reads raw.
- Every dataset has an owner, description, update frequency (freshness SLA) and classification (public, internal, confidential, personal).
- Separate environments (dev, staging, prod projects or databases). Developers never write to prod datasets from laptops.

## Pipeline design rules

### Idempotency
- Re-running a pipeline for the same inputs and time window produces the same result. No duplicates, no double counting.
- Use `MERGE`/upsert on business keys, or replace whole partitions (`INSERT OVERWRITE` / partition replace) for the window being processed.
- Never `INSERT` blindly into a target in a job that can retry.

### Incremental processing
- Process by event time windows or watermarks (high-water mark on an `updated_at` column, CDC log position, Kafka offsets).
- Reprocess a lookback window (for example, the last 3 days) to catch late-arriving data, relying on idempotency.
- Keep a full-refresh path that is tested and documented.

### Schema contracts
- Define schemas explicitly (dbt/Dataform model contracts, Avro/Protobuf for streams, JSON Schema for files, a data contract in the Open Data Contract Standard YAML for cross-team products). Do not rely on autodetect in production.
- A contract names the owner, grain, schema, freshness SLA, quality rules and classification, lives in the repository, and a CI check fails when a change breaks it.
- Additive changes (new nullable columns) are allowed; breaking changes (rename, type change, drop) need versioning and consumer sign-off.
- Validate source data against the contract at ingestion; quarantine bad records in a dead-letter table with the error reason instead of failing the whole load or silently dropping them.

### Time
- Store timestamps in UTC as `TIMESTAMP`; keep the source time zone if it matters.
- Distinguish event time, ingestion time and processing time; carry them as columns.
- Be explicit about date boundaries and time zones in business logic (for example, "day" in the customer's local time).

### Deduplication
- Define the business key and the rule for choosing the winner (latest `updated_at`, highest sequence number).
- At-least-once delivery is the norm for streams: deduplicate by event ID within a window.

### Slowly changing dimensions
- Choose deliberately: Type 1 (overwrite) for corrections, Type 2 (`valid_from`, `valid_to`, `is_current`) for history that matters to reporting. Use snapshots in dbt/Dataform where available.

## Data quality

Every model has tests. Minimum set:

| Test | Applies to |
| --- | --- |
| `not_null` | Primary and business keys, required fields |
| `unique` | Primary keys, business keys per grain |
| `accepted_values` | Status and enum columns |
| `relationships` | Foreign keys to dimensions |
| Row count and freshness | Every source and mart: alert when stale past the SLA or when daily volume leaves an agreed band around the trailing 28-day median (for example 30 percent) |
| Reconciliation | Totals between layers or against the source system (sums, counts) for critical metrics |
| Custom business rules | Non-negative amounts, end date after start date, percentages between 0 and 100 |

- Severity: `error` blocks downstream models; `warn` alerts.
- Tools: dbt tests, Dataform assertions, Great Expectations, Soda, Elementary, Monte Carlo.
- Document the grain of every table ("one row per order line per day") and test it with a uniqueness check.

## Orchestration

- DAGs are code in the repo, reviewed and tested (DAG import test in CI).
- Tasks are idempotent, atomic and parameterized by the run's data interval (Airflow `data_interval_start` and `data_interval_end`, Dagster partitions), never by `now()`.
- Retries with backoff for transient errors; alerting on final failure to the owning team.
- Sensors and dependencies on data availability (partition exists, upstream success), not on wall-clock guesses.
- No heavy processing on the orchestrator workers; push compute to the warehouse, Spark, Dataflow or containers.
- Backfills: run through the orchestrator with explicit date ranges, in batches, with cost estimates first; cap concurrency so a backfill cannot starve scheduled runs.
- Credentials come from workload identity or a secret manager, never from files in the repo; one service account per pipeline with least privilege.
- Observability: emit run duration, rows read and written, freshness lag and failure counts per task; every alert links to a runbook and names an owner.

## Streaming

- Choose delivery semantics deliberately; design consumers to be idempotent.
- Handle late data with watermarks and allowed lateness; route very late data to a correction path.
- Monitor consumer lag, throughput, error rate and dead-letter volume.
- Keep schemas in a registry with compatibility enforcement.
- Use the outbox pattern or CDC (Debezium, Datastream) to get changes out of operational databases reliably.

## Performance and cost

- Partition by date or ingestion time; cluster or sort by common filter columns.
- Prune: always filter on partition columns; select only needed columns.
- Prefer incremental models over full rebuilds for large tables.
- File formats for lakes: Parquet (or Iceberg/Delta tables) with compaction; avoid many tiny files.
- Estimate cost before running large queries or backfills (dry runs).

## Governance and privacy

- Classify columns; apply column-level security or masking for personal and confidential data.
- Keep personal data in restricted layers; marts for broad audiences use pseudonymized or aggregated data.
- Implement retention via partition expiration or scheduled deletes; support deletion requests across layers.
- Maintain lineage (dbt docs, Dataform, Knowledge Catalog, OpenLineage, Purview, DataHub) so impact of changes is known.
- See `ccs-secure-coding` references on data protection.

## Testing pipelines

- Unit-test transformation logic with small fixture datasets (dbt unit tests, Dataform unit tests, pytest with DataFrames, Beam `TestPipeline`).
- Integration-test against a dev dataset with representative (synthetic) data.
- Compare outputs before and after changes for critical models (data diff tools, row-level comparisons) before deploying to prod.

## Example

A daily orders load: the orchestrator passes the data interval (`2026-12-17`); the job validates rows against the contract, writes rejects with the error reason to `orders_dead_letter`, and replaces exactly that date partition of the target (partition overwrite or a `MERGE` on the business key), so a retry or backfill of the same date yields the same rows. Row count and freshness checks run after the load and alert the owning team on failure.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The source is reliable, no need for tests." | Sources change without notice. Tests are how you find out before your consumers do. |
| "Just append, we will dedupe later." | Later means every consumer dedupes differently. Make loads idempotent now. |
| "Autodetect schema is fine." | Autodetect changes types silently between runs. Declare schemas. |
| "It is only a backfill, run it from my laptop." | Unreviewed manual writes to prod corrupt data and are untraceable. Run it through the orchestrator. |

## Verification checklist

- [ ] Layers respected; model grain documented and tested.
- [ ] Loads are idempotent and incremental with a lookback for late data.
- [ ] Schema contracts declared (owner, grain, SLA, rules) and checked in CI; breaking changes versioned.
- [ ] Quality tests on keys, values, relationships, freshness and volume.
- [ ] Orchestrated with retries, runbook-linked alerts, data-aware dependencies and data-interval parameters; backfill concurrency capped.
- [ ] Partitioning, clustering and cost estimates in place.
- [ ] Personal data classified, protected and retention-managed.
