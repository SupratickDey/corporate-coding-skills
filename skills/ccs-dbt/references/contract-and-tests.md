# Contract, tests and unit test examples

Both variants were built on dbt 1.12.8 with contract, tests and unit test passing, after mapping types to the adapter. On Postgres that means `text`, `timestamp` (or `timestamptz` to match your column) and `numeric` for `paid_amount_minor`, because `sum(bigint)` returns numeric there (`bigint` fails the contract).

## A. Contract for the short model in SKILL.md (order_id, status, paid_amount_minor)

```yaml
models:
  - name: fct_orders
    description: "One row per order."
    config:
      contract: { enforced: true }
      meta: { owner: team-data-commerce, tier: 1 }
    columns:
      - name: order_id
        data_type: string
        constraints: [{ type: not_null }]
        data_tests: [unique, not_null]
      - name: status
        data_type: string
        data_tests:
          - accepted_values: { arguments: { values: ['PLACED', 'PAID', 'SHIPPED', 'CANCELLED'] } }
      - name: paid_amount_minor
        data_type: int64      # adapter-specific: int64 on BigQuery, number on Snowflake
```

The unit test in SKILL.md runs against this model.

## B. Contract for the full model in model-example.md (adds customer_id and ordered_at)

```yaml
models:
  - name: fct_orders
    description: "One row per order."
    config:
      contract: { enforced: true }
      meta: { owner: team-data-commerce, tier: 1 }
    columns:
      - name: order_id
        data_type: string
        constraints: [{ type: not_null }]
        data_tests: [unique, not_null]
      - name: customer_id
        data_type: string
        data_tests:
          - relationships: { arguments: { to: ref('dim_customers'), field: customer_id } }
      - name: status
        data_type: string
        data_tests:
          - accepted_values: { arguments: { values: ['PLACED', 'PAID', 'SHIPPED', 'CANCELLED'] } }
      - name: ordered_at
        data_type: timestamp
      - name: paid_amount_minor
        data_type: int64      # adapter-specific type names: int64 on BigQuery, number on Snowflake

unit_tests:
  - name: test_paid_amount_ignores_failed_payments
    model: fct_orders
    given:
      - input: ref('stg_shop__orders')
        rows: [{ order_id: "o1", customer_id: "c1", status: "PAID" }]
      - input: ref('stg_payments__payments')
        rows:
          - { order_id: "o1", status: "SUCCESS", amount_minor: 1000 }
          - { order_id: "o1", status: "FAILED", amount_minor: 1000 }
    expect:
      rows: [{ order_id: "o1", paid_amount_minor: 1000 }]
```
