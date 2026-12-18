# dbt model example

Import CTEs, logical CTEs, `final`, then `select * from final`. Explicit columns throughout.

```sql
with

orders as (
    select * from {{ ref('stg_shop__orders') }}
),

payments as (
    select * from {{ ref('stg_payments__payments') }}
),

order_payments as (
    select
        order_id,
        sum(case when status = 'SUCCESS' then amount_minor else 0 end) as paid_amount_minor
    from payments
    group by order_id
),

final as (
    select
        orders.order_id,
        orders.customer_id,
        orders.ordered_at,
        orders.status,
        coalesce(order_payments.paid_amount_minor, 0) as paid_amount_minor
    from orders
    left join order_payments
        on orders.order_id = order_payments.order_id
)

select * from final
```
