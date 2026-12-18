# Star Schema Example: From the Order Management Application to a Sales Mart

This example takes the normalised application schema in `ccs-database-design` (`references/oltp-schema-design.md`) and models it for analytics. SQL is ANSI-style and runs with minor changes on BigQuery, Snowflake, Databricks and Postgres; platform notes follow each section. In practice, write each model as a dbt or Dataform model (see `ccs-dbt`, `ccs-bigquery-dataform`).

## 1. Bus matrix and design decisions

| Process | Fact table | Grain | Type |
| --- | --- | --- | --- |
| Order placement | `fct_order_lines` | One row per order line as placed | Transaction |
| Payments | `fct_payments` | One row per payment capture or refund event | Transaction |
| Order fulfilment | `fct_order_fulfilment` | One row per order, updated as milestones occur | Accumulating snapshot |
| Daily customer value | `fct_customer_daily` | One row per customer per day | Periodic snapshot |

| Dimension | SCD | Source |
| --- | --- | --- |
| `dim_date` | 0 (generated) | Date spine |
| `dim_customer` | 2 on `segment`, `country_code`, `city`; 1 on `full_name` | `customers`, `customer_addresses` (default), CRM segment |
| `dim_product` | 2 on `category`, `brand`; 1 on `name` | `products`, product catalogue |
| `dim_tenant` | 1 | `tenants` |
| `dim_order_flags` (junk) | 0 | Combinations of channel, is_gift, is_express |

Personal data: `dim_customer` holds `email` and `phone` only if required, tagged and masked by policy (see `ccs-secure-coding` references and `ccs-metadata-management`). Most marts need only `customer_key` and segment attributes.

## 2. Model diagram

```mermaid
erDiagram
  dim_date ||--o{ fct_order_lines : "order_date_key"
  dim_customer ||--o{ fct_order_lines : customer_key
  dim_product ||--o{ fct_order_lines : product_key
  dim_tenant ||--o{ fct_order_lines : tenant_key
  dim_order_flags ||--o{ fct_order_lines : order_flags_key
  dim_date ||--o{ fct_payments : "payment_date_key"
  dim_customer ||--o{ fct_payments : customer_key
  dim_date ||--o{ fct_order_fulfilment : "placed, paid, shipped, delivered date keys"
  dim_customer ||--o{ fct_order_fulfilment : customer_key
```

## 3. Dimensions

### dim_date (generated)

```sql
-- One row per calendar date. Unknown member uses date_key = -1.
create table marts.dim_date as
with spine as (
    select d::date as calendar_date
    from generate_series(date '2015-01-01', date '2035-12-31', interval '1 day') as d   -- BigQuery: unnest(generate_date_array(...))
)
select
    cast(to_char(calendar_date, 'YYYYMMDD') as integer) as date_key,           -- 20261211
    calendar_date,
    extract(year from calendar_date)                    as calendar_year,
    extract(quarter from calendar_date)                 as calendar_quarter,
    extract(month from calendar_date)                   as calendar_month,
    to_char(calendar_date, 'Mon')                       as month_short_name,
    extract(isodow from calendar_date)                  as iso_day_of_week,
    extract(isodow from calendar_date) in (6, 7)        as is_weekend,
    -- Fiscal year starting 1 April (adjust per organisation)
    case when extract(month from calendar_date) >= 4
         then extract(year from calendar_date) + 1
         else extract(year from calendar_date) end      as fiscal_year
from spine;
```

### dim_customer (SCD Type 2)

dbt snapshot capturing history from staging:

```sql
{% snapshot snp_customers %}
{{ config(
    schema = 'snapshots',
    unique_key = 'customer_id',
    strategy = 'check',
    check_cols = ['segment', 'country_code', 'city'],
    hard_deletes = 'invalidate'
) }}
-- full_name is personal data: it stays out of snapshot history and joins in as Type 1 below
select customer_id, tenant_id, segment, country_code, city
from {{ ref('stg_app__customers') }}
{% endsnapshot %}
```

Dimension model on top of the snapshot:

```sql
-- dim_customer: one row per customer version (SCD2). Grain: customer_id + valid_from.
with versions as (
    select
        {{ dbt_utils.generate_surrogate_key(['customer_id', 'dbt_valid_from']) }} as customer_key,
        customer_id,
        tenant_id,
        segment,
        country_code,
        city,
        -- The first version must cover history before the snapshot started, or older facts
        -- would find no matching version and fall to the Unknown member.
        case when row_number() over (partition by customer_id order by dbt_valid_from) = 1
             then cast('1900-01-01' as timestamp) else dbt_valid_from end as valid_from,
        coalesce(dbt_valid_to, cast('9999-12-31' as timestamp)) as valid_to,
        dbt_valid_to is null                                   as is_current
    from {{ ref('snp_customers') }}
),

current_names as (                      -- Type 1 attribute: always the latest name
    select customer_id, full_name
    from {{ ref('stg_app__customers') }}
),

unknown_member as (
    select '-1' as customer_key, null as customer_id, null as tenant_id, 'Unknown' as segment,
           'ZZ' as country_code, 'Unknown' as city,
           cast('1900-01-01' as timestamp) as valid_from, cast('9999-12-31' as timestamp) as valid_to,
           true as is_current, 'Unknown' as full_name
)

select v.*, n.full_name
from versions as v
left join current_names as n on n.customer_id = v.customer_id
union all
select * from unknown_member
```

`dim_product` follows the same pattern with `check_cols = ['category', 'brand']`.

### dim_order_flags (junk dimension)

```sql
select
    {{ dbt_utils.generate_surrogate_key(['channel', 'is_gift', 'is_express']) }} as order_flags_key,
    channel, is_gift, is_express
from (
    select distinct channel, is_gift, is_express from {{ ref('stg_app__sales_orders') }}
)
```

## 4. Transaction fact: fct_order_lines

```sql
{{ config(
    materialized = 'incremental',
    unique_key = 'order_line_id',
    incremental_strategy = 'merge',
    partition_by = {'field': 'order_placed_at', 'data_type': 'timestamp', 'granularity': 'day'},
    cluster_by = ['tenant_key', 'customer_key']
) }}
-- Grain: one row per order line as placed. Measures in INR minor units (reporting currency).

with lines as (
    select * from {{ ref('stg_app__order_lines') }}
),
orders as (
    select * from {{ ref('stg_app__sales_orders') }}
    where status <> 'DRAFT'
    {% if is_incremental() %}
      and updated_at >= (select max(source_updated_at) - interval '3 days' from {{ this }})
    {% endif %}
),
fx as (
    select * from {{ ref('int_fx_rates_daily') }}          -- rate to INR per currency per day
),
customers as (
    select customer_key, customer_id, valid_from, valid_to from {{ ref('dim_customer') }}
),
products as (
    select product_key, product_id, valid_from, valid_to from {{ ref('dim_product') }}
)

select
    lines.order_line_id,                                                   -- natural key of the grain
    orders.order_number,                                                   -- degenerate dimension
    cast(to_char(orders.placed_at, 'YYYYMMDD') as integer)                 as order_date_key,
    coalesce(customers.customer_key, '-1')                                 as customer_key,
    coalesce(products.product_key, '-1')                                   as product_key,
    orders.tenant_id                                                       as tenant_key,
    {{ dbt_utils.generate_surrogate_key(['orders.channel', 'orders.is_gift', 'orders.is_express']) }} as order_flags_key,
    orders.placed_at                                                       as order_placed_at,
    lines.quantity,
    lines.quantity * lines.unit_price_minor                                as gross_amount_txn_minor,
    lines.discount_minor                                                   as discount_amount_txn_minor,
    lines.tax_minor                                                        as tax_amount_txn_minor,
    orders.currency                                                        as transaction_currency,
    round((lines.quantity * lines.unit_price_minor - lines.discount_minor) * fx.rate_to_inr) as net_amount_inr_minor,
    orders.updated_at                                                      as source_updated_at,
    current_timestamp                                                      as loaded_at
from lines
inner join orders on orders.order_id = lines.order_id
left join fx
    on fx.currency = orders.currency and fx.rate_date = cast(orders.placed_at as date)
left join customers                                                        -- as-was version at order time
    on customers.customer_id = orders.customer_id
   and orders.placed_at >= customers.valid_from and orders.placed_at < customers.valid_to
left join products
    on products.product_id = lines.product_id
   and orders.placed_at >= products.valid_from and orders.placed_at < products.valid_to
```

Measures: `quantity`, amounts and `net_amount_inr_minor` are additive. Unit price and margin percentage are deliberately not stored; compute them as `sum(amount) / sum(quantity)` in queries or the metrics layer.

## 5. Accumulating snapshot: fct_order_fulfilment

```sql
-- Grain: one row per order; milestone dates fill in as the order progresses.
with history as (
    select order_id, to_status, changed_at from {{ ref('stg_app__order_status_history') }}
),
milestones as (
    select
        order_id,
        min(case when to_status = 'PLACED'    then changed_at end) as placed_at,
        min(case when to_status = 'PAID'      then changed_at end) as paid_at,
        min(case when to_status = 'SHIPPED'   then changed_at end) as shipped_at,
        min(case when to_status = 'DELIVERED' then changed_at end) as delivered_at,
        max(case when to_status = 'CANCELLED' then 1 else 0 end) = 1 as is_cancelled
    from history
    group by order_id
)
select
    m.order_id,
    o.order_number,
    coalesce(c.customer_key, '-1')                                          as customer_key,
    coalesce(cast(to_char(m.placed_at, 'YYYYMMDD') as integer), -1)         as placed_date_key,
    coalesce(cast(to_char(m.paid_at, 'YYYYMMDD') as integer), -1)           as paid_date_key,
    coalesce(cast(to_char(m.shipped_at, 'YYYYMMDD') as integer), -1)        as shipped_date_key,
    coalesce(cast(to_char(m.delivered_at, 'YYYYMMDD') as integer), -1)      as delivered_date_key,
    extract(epoch from (m.paid_at - m.placed_at)) / 3600.0                  as hours_to_pay,
    extract(epoch from (m.shipped_at - m.paid_at)) / 3600.0                 as hours_to_ship,
    extract(epoch from (m.delivered_at - m.shipped_at)) / 3600.0            as hours_to_deliver,
    m.is_cancelled,
    1                                                                       as order_count
from milestones as m
inner join {{ ref('stg_app__sales_orders') }} as o on o.order_id = m.order_id
left join {{ ref('dim_customer') }} as c
    on c.customer_id = o.customer_id and m.placed_at >= c.valid_from and m.placed_at < c.valid_to
```

`-1` date keys point to the Unknown row in `dim_date` (add it with `date_key = -1`). Lags are additive only as sums for averaging (`sum(hours_to_ship) / count(*)`).

## 6. Periodic snapshot: fct_customer_daily

```sql
-- Grain: one row per customer per day. lifetime_net_amount_inr_minor is semi-additive:
-- sum across customers for one day, never across days.
select
    d.date_key,
    c.customer_key,
    count(f.order_line_id)                               as order_lines_that_day,
    coalesce(sum(f.net_amount_inr_minor), 0)             as net_amount_inr_minor_that_day,
    sum(coalesce(sum(f.net_amount_inr_minor), 0)) over (
        partition by c.customer_id order by d.calendar_date
        rows between unbounded preceding and current row
    )                                                    as lifetime_net_amount_inr_minor
from {{ ref('dim_date') }} as d
cross join (
    select customer_id, customer_key from {{ ref('dim_customer') }}
    where is_current and customer_id is not null            -- excludes the Unknown member
) as c
left join (
    -- Map every fact row to its durable customer_id, so revenue booked under earlier
    -- SCD2 versions is counted for the customer.
    select f.order_date_key, dc.customer_id, f.order_line_id, f.net_amount_inr_minor
    from {{ ref('fct_order_lines') }} as f
    join {{ ref('dim_customer') }} as dc on dc.customer_key = f.customer_key
) as f
    on f.order_date_key = d.date_key and f.customer_id = c.customer_id
where d.calendar_date between date '2024-01-01' and current_date
group by d.date_key, d.calendar_date, c.customer_id, c.customer_key
```

For large customer bases, build this incrementally per day and only for active customers.

## 7. Tests (dbt YAML)

```yaml
models:
  - name: fct_order_lines
    description: "Grain: one row per order line as placed. Amounts in INR minor units."
    data_tests:
      - dbt_utils.unique_combination_of_columns:
          arguments:
            combination_of_columns: [order_line_id]
    columns:
      - name: customer_key
        data_tests:
          - not_null
          - relationships: { arguments: { to: ref('dim_customer'), field: customer_key } }
      - name: order_date_key
        data_tests:
          - relationships: { arguments: { to: ref('dim_date'), field: date_key } }
      - name: net_amount_inr_minor
        data_tests:
          - dbt_utils.expression_is_true: { arguments: { expression: ">= 0" } }

  - name: dim_customer
    data_tests:
      - dbt_utils.unique_combination_of_columns:
          arguments:
            combination_of_columns: [customer_id, valid_from]
      - dbt_utils.mutually_exclusive_ranges:
          arguments:
            lower_bound_column: valid_from
            upper_bound_column: valid_to
            partition_by: customer_id
            gaps: not_allowed
```

Pass test inputs under `arguments:` (dbt 1.10.5 and later; without it dbt raises `MissingArgumentsPropertyInGenericTestDeprecation`, which the deprecation gate in `ccs-dbt` turns into a CI failure). Define the snapshot in YAML for new projects (see `ccs-dbt`); the Jinja block above still works.

Reconciliation test (singular test): the sum of `net_amount_inr_minor` for yesterday equals the sum computed directly from staging within 0.1%.

## 8. Platform notes

| Platform | Adjustments |
| --- | --- |
| BigQuery | Replace `generate_series` with `unnest(generate_date_array(...))`, `to_char` with `format_date('%Y%m%d', ...)`, `extract(epoch ...)` with `timestamp_diff(..., second)`; partition facts by `order_placed_at` date, cluster by `tenant_key, customer_key`; set `require_partition_filter` |
| Snowflake | `to_char` works; `datediff('hour', a, b)` for lags; consider clustering `fct_order_lines` on `order_date_key` only if pruning is poor |
| ClickHouse | Materialise an OBT `obt_order_lines` with customer and product attributes denormalised; `ORDER BY (tenant_key, order_date, customer_key)`; dimension lookups through dictionaries |
| Databricks | Delta tables, `MERGE` for SCD2 or dbt snapshots, liquid clustering on `tenant_key, order_date_key` |
| Redshift | `DISTSTYLE AUTO` by default; `ALL` only for small dimensions, `DISTKEY(customer_key)` (also on `dim_customer`) and `SORTKEY(order_date_key)` for the fact |

## 9. One Big Table for dashboards (optional)

```sql
-- obt_order_lines: denormalised for a specific dashboard; rebuilt from the star.
select
    f.order_line_id, f.order_number, d.calendar_date as order_date, d.fiscal_year,
    c.segment as customer_segment, c.country_code as customer_country,
    p.category as product_category, p.brand as product_brand,
    fl.channel, fl.is_gift,
    f.quantity, f.net_amount_inr_minor
from {{ ref('fct_order_lines') }} as f
join {{ ref('dim_date') }} as d on d.date_key = f.order_date_key
join {{ ref('dim_customer') }} as c on c.customer_key = f.customer_key
join {{ ref('dim_product') }} as p on p.product_key = f.product_key
join {{ ref('dim_order_flags') }} as fl on fl.order_flags_key = f.order_flags_key
```

The OBT is a consumer of the star, never the source of truth.
