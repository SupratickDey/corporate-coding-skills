# BigQuery Patterns

## 1. Idempotent partition replacement

```sql
-- Replace exactly the processed days; safe to re-run.
declare start_date date default @start_date;
declare end_date date default @end_date;

begin transaction;
delete from mart_commerce.fct_daily_revenue
where revenue_date between start_date and end_date;

insert into mart_commerce.fct_daily_revenue (revenue_date, tenant_id, revenue_minor, order_count)
select
  date(order_ts) as revenue_date,
  tenant_id,
  sum(total_amount_minor) as revenue_minor,
  count(*) as order_count
from mart_commerce.fct_orders
where date(order_ts) between start_date and end_date
group by revenue_date, tenant_id;
commit transaction;
```

## 2. MERGE with partition pruning on the target

```sql
merge mart_commerce.fct_orders as t
using (
  select * from stg_shop.orders_changes
  where _ingested_at >= timestamp_sub(current_timestamp(), interval 1 day)
    and order_ts >= timestamp_sub(current_timestamp(), interval 7 day)  -- must match the target window below;
                                                                         -- older changes go through a backfill
) as s
on t.order_id = s.order_id
   and t.order_ts >= timestamp_sub(current_timestamp(), interval 7 day)  -- prunes target partitions
when matched and s.updated_at > t.updated_at then
  update set status = s.status, total_amount_minor = s.total_amount_minor, updated_at = s.updated_at
when not matched then
  insert (order_id, customer_id, status, total_amount_minor, order_ts, updated_at)
  values (s.order_id, s.customer_id, s.status, s.total_amount_minor, s.order_ts, s.updated_at);
```

## 3. Deduplicate latest record per key

```sql
select * except(rn)
from (
  select *, row_number() over (partition by customer_id order by updated_at desc, _ingested_at desc) as rn
  from raw_crm.customers
)
where rn = 1;
-- or with QUALIFY:
select *
from raw_crm.customers
qualify row_number() over (partition by customer_id order by updated_at desc, _ingested_at desc) = 1;
```

## 4. Nested and repeated fields instead of joins

```sql
create table mart_commerce.orders_nested
partition by date(order_ts)
cluster by customer_id as
select
  o.order_id,
  o.customer_id,
  o.order_ts,
  array_agg(struct(l.sku, l.quantity, l.unit_price_minor) order by l.line_no) as lines
from stg_shop.orders as o
join stg_shop.order_lines as l using (order_id)
group by o.order_id, o.customer_id, o.order_ts;

-- Query lines without a join:
select order_id, line.sku, line.quantity
from mart_commerce.orders_nested, unnest(lines) as line
where date(order_ts) = @day;
```

## 5. Parameterized queries from Python

```python
from google.cloud import bigquery

client = bigquery.Client()
job_config = bigquery.QueryJobConfig(
    query_parameters=[
        bigquery.ScalarQueryParameter("tenant_id", "STRING", tenant_id),
        bigquery.ScalarQueryParameter("day", "DATE", day),
    ],
    maximum_bytes_billed=50 * 1024**3,
    labels={"app": "billing-api", "query": "daily-revenue"},
)
rows = client.query(
    """
    select revenue_minor, order_count
    from mart_commerce.fct_daily_revenue
    where tenant_id = @tenant_id and revenue_date = @day
    """,
    job_config=job_config,
).result()
```

## 6. Finding expensive queries

```sql
select
  user_email,
  job_id,
  (select value from unnest(labels) where key = 'pipeline') as pipeline,
  round(total_bytes_billed / pow(1024, 4), 3) as tib_billed,
  total_slot_ms,
  creation_time
from `region-asia-south1`.INFORMATION_SCHEMA.JOBS
where creation_time >= timestamp_sub(current_timestamp(), interval 7 day)
  and job_type = 'QUERY'
  and statement_type != 'SCRIPT'   -- script parents duplicate their child statements' bytes
order by total_bytes_billed desc
limit 50;
```

## 7. Row access policy

```sql
create row access policy tenant_filter
on mart_commerce.fct_orders
grant to ("group:analysts-tenant-42@example.com")
filter using (tenant_id = "t_42");
```

## 8. Dataform assertion (custom)

```sqlx
config { type: "assertion", tags: ["commerce"] }

-- Revenue in marts must reconcile with staging within 0.1%
with mart as (select sum(revenue_minor) as v from ${ref("fct_daily_revenue")} where revenue_date = current_date() - 1),
     stg as (select sum(total_amount_minor) as v from ${ref("stg_shop__orders")} where date(order_ts) = current_date() - 1 and status = 'PAID')
select * from mart, stg
where abs(mart.v - stg.v) > 0.001 * stg.v
```

## 9. Dataform unit test

```sqlx
config { type: "test", dataset: ["mart_commerce", "fct_daily_revenue"] }   // name only works for tables in the default schema

input "fct_orders" {
  select "o1" as order_id, "t1" as tenant_id, timestamp("2026-12-01 10:00:00") as order_ts, 1000 as total_amount_minor union all
  select "o2", "t1", timestamp("2026-12-01 12:00:00"), 500
}

select date("2026-12-01") as revenue_date, "t1" as tenant_id, 1500 as revenue_minor, 2 as order_count
```

## 10. Anti-patterns

| Anti-pattern | Fix |
| --- | --- |
| `where date(order_ts) = current_date()` on an ingestion-time partitioned table | Filter `_PARTITIONTIME`/`_PARTITIONDATE` or partition by `order_ts` |
| `select *` from wide raw tables | Explicit columns |
| Frequent single-row `INSERT` statements | Batch loads or Storage Write API |
| Views stacking five levels deep queried by dashboards | Materialize intermediate results |
| `CROSS JOIN UNNEST` producing duplicated aggregates | Aggregate within the array or before unnesting |
| Using `STRING` for timestamps | Parse to `TIMESTAMP` in staging |
