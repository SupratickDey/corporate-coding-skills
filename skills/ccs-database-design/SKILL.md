---
name: ccs-database-design
description: Application database design - normalisation, keys, constraints, indexes, transactions, migrations, datastore choice. Use for OLTP schemas or migrations.
---

# Database Design and Migrations

The database outlives the application. Model it carefully, enforce integrity in the database itself, and change it without downtime.

## When to use

- Designing a new schema, table or collection.
- Writing or reviewing migrations.
- Adding or changing indexes, constraints or partitioning.
- Choosing a datastore.
- Diagnosing deadlocks, slow queries or data integrity problems.

For query style see `ccs-sql`; for warehouses see `ccs-data-engineering` and `ccs-bigquery-dataform`.

## Choosing a datastore

| Need | Default choice | Notes |
| --- | --- | --- |
| General OLTP with relations and transactions | PostgreSQL | Rich types, JSONB, extensions (pgvector, PostGIS), strong consistency. Run a supported major: as of December 2026 that is 15 to 19 (14 reached end of life on 2026-11-12); plan each upgrade 6 months before end of life |
| Existing MySQL/SQL Server/Oracle estate | Keep it | Do not add a second relational engine without an ADR |
| Key-value at massive scale, predictable access patterns | DynamoDB, Bigtable, Cassandra | Design around queries; single-table design for DynamoDB |
| Flexible documents, nested data, moderate relations | MongoDB, Firestore | Still define schemas and validate (JSON Schema validators) |
| Caching, rate limiting, ephemeral state, queues | Redis/Valkey | Not a primary store unless persistence is configured and accepted |
| Analytics | BigQuery, Snowflake, Redshift, ClickHouse | Never run analytics on the OLTP primary |
| Search | OpenSearch, Elasticsearch, Postgres FTS for small cases | Index from the system of record; rebuildable |
| Time series | TimescaleDB, InfluxDB, Prometheus for metrics | |

Default to the boring, well-understood choice. Record anything else in an ADR.

## Schema creation workflow

Application (OLTP) databases are normalised for integrity; analytical databases are modelled dimensionally for querying. Never use one schema for both. This skill covers the application side; `ccs-data-modeling` covers the analytical side.

1. **Conceptual model**: list entities, relationships and business rules with domain experts (event storming output, glossary terms).
2. **Logical model**: attributes, keys, cardinalities and normal form, drawn as an ERD in code (Mermaid `erDiagram`, DBML) and committed with the design doc.
3. **Normalise to 3NF/BCNF**: remove repeating groups (1NF), partial dependencies (2NF), transitive dependencies (3NF), and non-key determinants (BCNF). Keep deliberate historical snapshots (price and address at order time) and document them.
4. **Physical model**: types, constraints, indexes for known queries, partitioning for very large tables, tenant isolation, retention.
5. **Review** against the checklist below and the data classification; record decisions in an ADR.
6. **Migrations**: express the physical model as versioned migration files and apply them through the pipeline.

A complete worked example (normalisation walkthrough, ERD, full PostgreSQL DDL with composite tenant keys, constraints, row-level security, indexes and migration conventions) is in `references/oltp-schema-design.md`.

## Modelling rules

- Start in third normal form for OLTP. Denormalize deliberately for proven read performance, and document how the copy is kept consistent.
- Name tables in `snake_case`, plural or singular consistently per database (pick one); columns in `snake_case`; no reserved words; no type prefixes (`tbl_`, `str_`).
- Every table has a primary key. Prefer surrogate keys: `bigint` identity for internal tables, or UUIDv7/ULID when IDs are generated outside the database or exposed externally (time-ordered for index locality; PostgreSQL 18+ has native `uuidv7()`, earlier versions generate it in the application). Never use random UUIDv4 as a clustered or hot B-tree key on large tables. Keep natural keys unique with constraints.
- Use the right types: `timestamptz` for instants (store UTC), `date` for calendar dates, `numeric(p,s)` or integer minor units for money, `boolean` not `char(1)`, `text`/`varchar` with checks rather than arbitrary lengths, enums or lookup tables for fixed sets, `jsonb` only for genuinely schemaless attributes.
- Standard columns: `created_at`, `updated_at` (maintained by the database or a single code path), and `version` for optimistic locking where concurrent updates occur.
- Model money with currency; model quantities with units.

## Integrity in the database

The database is the last line of defence against bugs in every service that writes to it:

- `NOT NULL` by default; nullable only with a reason.
- Foreign keys with explicit `ON DELETE` behaviour (usually `RESTRICT`).
- `UNIQUE` constraints for business uniqueness (email per tenant, idempotency keys).
- `CHECK` constraints for invariants (`amount >= 0`, `end_date > start_date`, allowed status values).
- Exclusion constraints for non-overlapping ranges (bookings).
- Do not rely on application-level checks alone for uniqueness; races will defeat them.

## Indexing

- Index for actual query patterns; verify with `EXPLAIN (ANALYZE, BUFFERS)` on production-sized data.
- Foreign key columns used in joins or cascades need indexes.
- Composite index order: equality columns first, then range, then sort columns. The leftmost prefix rule applies.
- Covering indexes (`INCLUDE`) for hot read paths; partial indexes for skewed predicates (`WHERE status = 'PENDING'`).
- Every index slows writes and uses memory. Remove unused indexes (check `pg_stat_user_indexes`).
- Create indexes on large tables concurrently (`CREATE INDEX CONCURRENTLY` in PostgreSQL, online DDL in MySQL/SQL Server).

## Transactions and concurrency

- Keep transactions short; never hold one open across network calls or user think time.
- Know your isolation level (PostgreSQL default `READ COMMITTED`). Use `SERIALIZABLE` or explicit locking for invariants spanning rows, and retry on serialization failures.
- Prefer atomic statements (`UPDATE ... SET balance = balance - :x WHERE balance >= :x`) and `INSERT ... ON CONFLICT` over read-modify-write.
- Optimistic locking with a `version` column for user-facing edits; pessimistic `SELECT ... FOR UPDATE` (with `SKIP LOCKED` for job queues) when contention is high.
- Acquire locks in a consistent order to avoid deadlocks; handle deadlock errors with retries.
- For cross-service consistency use the outbox pattern and sagas, not distributed transactions.

## Migrations

- Versioned migration files in the repo, applied by the pipeline (Flyway, Liquibase, Alembic, Django migrations, golang-migrate, Atlas, EF Core, Prisma, Rails). Never edit a migration that has run in a shared environment; add a new one.
- Every migration is reviewed like code and tested on a copy of production-sized data for duration and locking.
- **Zero-downtime rules (expand and contract)**:
  1. Add new columns as nullable or with a constant default (fast in modern PostgreSQL/MySQL).
  2. Deploy code that writes both old and new structures and reads the old.
  3. Backfill in batches (e.g., 1,000 to 10,000 rows per transaction with pauses), resumable and idempotent.
  4. Switch reads to the new structure.
  5. Stop writing the old structure.
  6. Drop the old structure in a later release.
- Dangerous operations need special handling: adding `NOT NULL` to big tables (add `CHECK (col IS NOT NULL) NOT VALID`, run `VALIDATE CONSTRAINT`, then `SET NOT NULL`, which skips the table scan in PostgreSQL 12+), changing column types (new column plus backfill), renaming (add new, dual write, drop old), adding foreign keys (`NOT VALID` then `VALIDATE`).
- Set `lock_timeout` (for example `5s`) and `statement_timeout` for migration sessions so a blocked `ALTER TABLE` fails fast instead of queueing every query behind it; retry the migration rather than raising the timeout.
- Destructive migrations (drops, truncates) require explicit approval and a verified backup.

## ORM rules

- ORMs are fine for CRUD; drop to SQL for complex queries, reporting and bulk operations.
- Watch for N+1: eager-load relations deliberately and assert query counts in tests for hot paths.
- Never build queries by string concatenation, even through ORM raw APIs.
- Keep entities free of business logic that requires I/O; keep transactions at the service layer.
- Log slow queries with their parameters masked.

## Multi-tenancy

| Model | Isolation | Use when |
| --- | --- | --- |
| Shared tables with `tenant_id` | Lowest, needs discipline | Many small tenants; enforce with row-level security and tenant-scoped repositories |
| Schema per tenant | Medium | Tens to hundreds of tenants with customization needs |
| Database per tenant | Highest | Regulated or large clients requiring physical isolation |

With shared tables: `tenant_id` on every tenant-owned table, in every unique constraint and index prefix, and enforced by PostgreSQL Row-Level Security or equivalent.

## Deletion, history and auditing

- Prefer hard deletes plus an audit log or event history; use soft deletes (`deleted_at`) only when the business needs restore, and then add partial unique indexes and default filters.
- Personal data deletion must actually remove or anonymize data (see `ccs-secure-coding` references).
- Audit tables or CDC for changes to sensitive records: who, what, when, old and new values (masked where needed).

## Operations

- Connection pooling (PgBouncer, RDS Proxy, Cloud SQL connectors, HikariCP) sized to the database's capacity, not to the number of app instances times threads.
- Automated backups with point-in-time recovery, kept in a separate account or project with deletion protection or immutability; restore tests on a schedule with recorded results; documented RPO and RTO.
- Read replicas for read scaling; be aware of replication lag for read-after-write flows.
- Monitor: connections, slow queries, locks and deadlocks, replication lag, disk, bloat and vacuum (PostgreSQL), cache hit ratio.

## NoSQL specifics

- Design from access patterns: list every query first, then design keys and indexes to serve them.
- Avoid hot partitions: high-cardinality partition keys, write sharding for hot keys.
- Define and validate document schemas; version documents (`schemaVersion`) and migrate lazily or in batches.
- Understand the consistency model per operation (eventual vs strong reads).
- Set TTLs for ephemeral data.

## Verification checklist

- [ ] Datastore choice justified (ADR for anything beyond the default).
- [ ] Every table has a primary key, correct types, `NOT NULL` by default, and constraints for invariants.
- [ ] Indexes match real query patterns and were verified with `EXPLAIN` on production-sized data.
- [ ] Transactions short; concurrency handled with atomic statements, locking or versions.
- [ ] Migrations versioned, reviewed, tested for lock impact, and follow expand and contract.
- [ ] Tenant isolation enforced at the data layer; personal data deletion supported.
- [ ] Backups with PITR and a recorded restore test; pooling and monitoring configured.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The application validates it, no need for constraints." | Every new service, script and bug bypasses application checks. Constraints are permanent. |
| "We will add indexes when it gets slow." | Then you will add them in a hurry on a large table under load. Index for known queries now. |
| "Just rename the column in one migration." | Running instances still use the old name and fail during deploy. Expand and contract. |
| "Floats are fine for amounts." | Rounding errors become accounting discrepancies. Use numeric or integer minor units. |
