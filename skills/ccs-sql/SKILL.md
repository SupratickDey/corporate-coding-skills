---
name: ccs-sql
description: SQL standard - SQLFluff formatting, naming, CTEs, explicit joins, NULL handling, parameterisation, query plans. Use when writing or reviewing SQL.
---

# SQL Standard

SQL is code: formatted, reviewed, tested and versioned. For schema design and migrations see `ccs-database-design`; for warehouse specifics see `ccs-bigquery-dataform`, `ccs-snowflake`, `ccs-clickhouse` and `ccs-dbt`.

## When to use

- Writing, reviewing or optimising SQL in applications, migrations, views, procedures, dbt or Dataform models.
- Choosing between dialect features, or debugging slow, wrong or duplicated query results.

## Tooling

- SQLFluff (pin the version, currently 4.x) with the correct dialect (`postgres`, `mysql`, `tsql`, `oracle`, `bigquery`, `snowflake`, `clickhouse`) and templater (`dbt`, `jinja`) in pre-commit and CI; commit a `.sqlfluff` file so editors and CI agree.
- SQL files live in the repository (migrations, views, dbt/Dataform models, query files for applications); no SQL edited only in production consoles.

## Formatting

- Keywords and function names in lowercase or uppercase consistently per repository (SQLFluff `capitalisation` rules). Default: lowercase keywords, `snake_case` identifiers.
- One clause per line; one selected column per line; leading or trailing commas consistently (default trailing).
- Indent consistently (four spaces); align `join` conditions under the join.
- Explicit `as` for column and table aliases; meaningful aliases (`orders as o` is fine; `t1`, `t2` are not).

```sql
with paid_orders as (
    select
        o.order_id,
        o.customer_id,
        o.total_amount_minor,
        o.paid_at
    from orders as o
    where o.status = 'PAID'
      and o.paid_at >= :start_date
      and o.paid_at <  :end_date
),

customer_revenue as (
    select
        customer_id,
        count(*) as order_count,
        sum(total_amount_minor) as revenue_minor
    from paid_orders
    group by customer_id
)

select
    c.customer_id,
    c.display_name,
    cr.order_count,
    cr.revenue_minor
from customer_revenue as cr
inner join customers as c
    on c.customer_id = cr.customer_id
order by cr.revenue_minor desc
limit 100;
```

## Query structure rules

- **CTEs over nested subqueries** for readability: name each step for what it produces. In engines where CTEs are optimization fences (older PostgreSQL), check plans.
- **Explicit column lists**: never `select *` in production queries, views or models (except `select * from final` at the end of a dbt model or quick ad hoc exploration). Never `insert` without a column list.
- **Explicit joins**: `inner join`, `left join` with `on`; never comma joins with conditions in `where`. Avoid `right join` (rewrite as left join).
- **Qualify columns** with table aliases when more than one table is involved.
- **Filter early**: push predicates into the earliest CTE; filter on partition/clustering/index columns.
- **Sargable predicates**: do not wrap indexed columns in functions (`where date(created_at) = ...` prevents index use; use a range on `created_at`).
- **Half-open ranges for timestamps**: `ts >= :start and ts < :end`, never `between` (it includes the upper bound, so midnight rows count twice across adjacent windows).
- **Guard division**: `numerator / nullif(denominator, 0)` (or `safe_divide` on BigQuery); a zero denominator otherwise fails the whole query on PostgreSQL and SQL Server (MySQL returns NULL in a SELECT but fails INSERT and UPDATE under strict mode with `ERROR_FOR_DIVISION_BY_ZERO`).
- **`union all` not `union`** unless deduplication is required.
- **Deterministic ordering**: `order by` with a unique tiebreaker when results feed pagination or "latest" logic.
- **Avoid `distinct` as a fix for duplicate rows** caused by join fan-out; fix the join or aggregate first.
- Comment non-obvious business logic with `--` comments explaining why.

## NULL semantics

- `NULL` is unknown: `= NULL` is never true; use `is null` / `is not null`, or `is distinct from` where supported.
- `not in (subquery)` returns no rows if the subquery yields any `NULL`; use `not exists`.
- Aggregates ignore `NULL` (except `count(*)`); `count(column)` counts non-null values.
- Use `coalesce` deliberately and document defaults; do not coalesce away data quality problems.
- Outer joins produce `NULL`s; filtering the right-side table in `where` turns a left join into an inner join (put the predicate in the `on` clause instead).

## Window functions

- Prefer window functions over self-joins for running totals, rankings, latest-per-group and gaps:

```sql
select *
from (
    select
        e.*,
        row_number() over (partition by e.customer_id order by e.updated_at desc, e.event_id desc) as rn
    from customer_events as e
) as ranked
where rn = 1;
```

- Specify frames explicitly for running aggregates (`rows between unbounded preceding and current row`).
- Use `qualify` where the engine supports it (BigQuery, Snowflake, Databricks, DuckDB) instead of wrapping subqueries.

## Set-based thinking

- Process sets, not rows: avoid cursors and row-by-row loops in procedures; use `insert ... select`, `update ... from`, `merge`.
- Batch large modifications (for example 1,000 to 10,000 rows per transaction) to limit locks and log growth.

## Security

- **Parameterize every query** that includes external values. Use the driver's bind parameters (`$1`, `?`, `:name`, `@name`).
- Dynamic identifiers (table, column, sort direction) only from an allow-list in application code, or quoted with the database's identifier-quoting function (`quote_ident`, `QUOTENAME`).
- In stored procedures, never build dynamic SQL by concatenating parameters; use `sp_executesql` with parameters, `EXECUTE ... USING` (PostgreSQL), or bind variables (Oracle).
- Least privilege database roles per application; no application connects as owner or superuser.
- Do not select personal data you do not need; mask in views for analysts. Never log bound parameter values for queries that touch personal data.

## Transactions and locking

- Keep transactions short; no user interaction or external calls inside.
- Understand the isolation level; use `select ... for update` (with `skip locked` for queues) or optimistic locking for concurrent updates.
- Order updates consistently to avoid deadlocks; retry on deadlock and serialization errors.

## Performance

- Read the plan: `explain (analyze, buffers)` (PostgreSQL), `explain analyze` (MySQL 8), actual execution plans (SQL Server), `dbms_xplan` (Oracle), query profile (warehouses).
- Look for sequential scans on large tables, nested loops over large inputs, sorts spilling to disk, row estimate mismatches (update statistics).
- Paginate with keyset pagination (`where (created_at, id) < (:last_created_at, :last_id) order by created_at desc, id desc limit 50`) instead of large offsets. Row-value comparison works on PostgreSQL and MySQL 8; on SQL Server and Oracle expand it to `created_at < :c or (created_at = :c and id < :i)`.
- Avoid correlated subqueries over large sets when a join or window function works.
- Use `exists` for existence checks rather than `count(*) > 0`.

## Stored procedures and functions

- Prefer application or transformation-layer code (dbt, services) for business logic; use stored procedures for performance-critical set operations, security boundaries or legacy systems.
- When used: versioned in migrations, reviewed, tested, documented, with error handling (`try...catch`, `exception` blocks) and explicit transactions.
- No hidden side effects in functions used in `select` lists.

## Dialect notes

| Topic | PostgreSQL | MySQL 8 | SQL Server | Oracle |
| --- | --- | --- | --- | --- |
| Upsert | `insert ... on conflict do update` | `insert ... on duplicate key update` | `merge` (with care) or update-then-insert in a transaction | `merge` |
| Limit | `limit n offset m` | `limit m, n` | `offset m rows fetch next n rows only` / `top` | `fetch first n rows only` |
| Timestamps | `timestamptz` | `datetime(6)` in UTC or `timestamp` | `datetime2`, `datetimeoffset` | `timestamp with time zone` |
| Booleans | `boolean` | `tinyint(1)` / `boolean` alias | `bit` | `number(1)` or `boolean` (23ai and later, including 26ai) |
| String concat | `\|\|` | `concat()` | `+` or `concat()` | `\|\|` |
| Identifier quoting | `"name"` | `` `name` `` | `[name]` | `"NAME"` |

## Testing SQL

- Unit-test transformation SQL against small fixture datasets (dbt unit tests, Dataform tests, pgTAP for PostgreSQL, tSQLt for SQL Server, utPLSQL for Oracle).
- Data tests for keys, nullability, accepted values and relationships on every model.
- Test queries against production-like volumes for performance before release.

## Review checklist

- [ ] SQLFluff clean for the dialect.
- [ ] CTEs named by purpose; explicit columns, joins and aliases; no `select *` in production SQL.
- [ ] NULL handling correct (`not exists` over `not in`, outer join predicates in `on`).
- [ ] Parameters bound; dynamic identifiers allow-listed.
- [ ] Plan reviewed for large tables; sargable predicates; keyset pagination; half-open timestamp ranges (no `between`); divisions guarded with `nullif`.
- [ ] Tests for logic and data quality.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "`select *` is convenient." | It breaks when columns change, wastes I/O and leaks sensitive columns. List columns. |
| "`distinct` fixes the duplicates." | It hides a join fan-out bug and inflates cost. Fix the join grain. |
| "Concatenating the parameter is fine, it is an integer." | Today. Bind parameters always. |
