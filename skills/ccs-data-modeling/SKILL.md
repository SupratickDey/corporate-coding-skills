---
name: ccs-data-modeling
description: Analytical data modelling standard for warehouses and lakehouses - choosing between dimensional (Kimball star schema), Data Vault 2.0, One Big Table and activity schema; declaring the grain; fact table types (transaction, periodic snapshot, accumulating snapshot, factless); dimension design (conformed, role-playing, junk, degenerate, outrigger, bridge, date and time dimensions); surrogate keys; slowly changing dimensions types 0 to 7; additive, semi-additive and non-additive measures; the bus matrix; late-arriving data; and physical design for BigQuery, Snowflake, ClickHouse, Databricks and Redshift. Use when designing or reviewing warehouse schemas, marts, fact and dimension tables, dbt or Dataform mart models, or translating an application (OLTP) schema into an analytical model.
---

# Analytical Data Modelling

Application databases are normalised to protect writes; analytical models are shaped to make questions easy, fast and consistent to answer. This skill covers the analytical side. For the normalised application schema, see `ccs-database-design`; for pipelines and tests, see `ccs-data-engineering` and `ccs-dbt`. A complete star schema built from the order management application is in `references/star-schema-example.md`.

## When to use

- Designing marts, facts and dimensions in BigQuery, Snowflake, ClickHouse, Databricks, Redshift, Synapse or Postgres-based warehouses.
- Translating OLTP tables into analytical models.
- Choosing a modelling approach for a new data platform or domain.
- Reviewing dbt or Dataform mart models for grain, keys and history handling.

## OLTP vs analytical modelling

| Aspect | Application (OLTP) | Analytical (OLAP) |
| --- | --- | --- |
| Goal | Integrity of concurrent writes | Fast, consistent reads and aggregations |
| Shape | Normalised (3NF/BCNF), many narrow tables | Dimensional (star), wide denormalised dimensions |
| Keys | Natural or application IDs | Surrogate keys plus durable business keys |
| History | Current state (plus audit/history tables) | Full history by design (SCDs, snapshots) |
| Queries | Point lookups and small updates | Scans, joins to small dimensions, group by |
| Change | Migrations with zero downtime | Rebuildable models, versioned contracts |

## Choosing an approach

| Approach | Use when | Notes |
| --- | --- | --- |
| **Kimball dimensional (star schema)** | Default for marts consumed by BI, analysts and metrics layers | Intuitive, performant, conformed dimensions across processes |
| **Data Vault 2.0** (hubs, links, satellites) | Many volatile sources, strong auditability, enterprise integration layer | Use as the integration (silver) layer, then publish stars for consumption; never expose vaults to BI users |
| **One Big Table (OBT)** | A single, well-defined use case or a columnar engine where joins are costly (ClickHouse, BigQuery dashboards) | Build from the star; do not replace conformed dimensions with it |
| **Activity schema / event stream** | Product analytics on user events | Single activity table plus entity tables |
| **Normalised (Inmon) EDW** | Existing enterprise warehouses | Publish dimensional marts on top |

Layering (see `ccs-data-engineering`): raw (as received) to staging (cleaned, typed, one model per source table) to intermediate (integration, optionally Data Vault) to marts (stars, OBTs, metrics).

## The four-step dimensional design process

1. **Select the business process**: an operational activity that generates events (order placement, payment capture, shipment, support ticket), not a department or report.
2. **Declare the grain**: exactly what one fact row represents, in business terms. Example: "one row per order line as placed". The grain is decided before choosing dimensions or measures and must never be mixed within a table.
3. **Identify the dimensions**: the who, what, where, when, why and how that describe each fact row at that grain (customer, product, date, store, channel, promotion).
4. **Identify the facts**: numeric measures true to the grain (quantity, gross amount, discount, tax, net amount).

Write the grain statement as the first line of the model's description and test it with a uniqueness test on the grain columns.

## Fact tables

| Type | Grain | Example | Measures |
| --- | --- | --- | --- |
| **Transaction** | One row per event | `fct_order_lines`, `fct_payments` | Fully additive amounts and counts |
| **Periodic snapshot** | One row per entity per period | `fct_inventory_daily`, `fct_account_balance_monthly` | Semi-additive balances (not additive across time) |
| **Accumulating snapshot** | One row per process instance, updated as milestones occur | `fct_order_fulfilment` with placed, paid, shipped, delivered dates and lags | Durations between milestones, counts |
| **Factless** | One row per event or coverage with no measures | `fct_student_attendance`, `fct_promotion_coverage` | Counts of rows |
| **Aggregate** | Rolled-up grain for performance | `agg_daily_sales_by_product` | Derived from the atomic fact, never the only copy |

Rules:
- Store the **atomic grain** first; aggregates are optional accelerators built from it.
- Facts contain foreign keys to dimensions, degenerate dimensions (order number), measures, and audit columns (load timestamp, source).
- **Additivity**: amounts and counts are additive; balances and inventory levels are semi-additive (sum across products, not across days; use last value or average over time); ratios, percentages and unit prices are non-additive (store the numerator and denominator, compute the ratio in queries or the metrics layer).
- Money in a single reporting currency (plus the transaction currency and an exchange-rate key if needed); state the currency in the column name (`net_amount_inr`).
- No nulls in foreign keys: point unknown or not-applicable members to special dimension rows (`-1` Unknown, `-2` Not applicable).
- Facts from different processes at different grains are separate tables. Do not glue payments onto order lines; join through conformed dimensions or drill across.

## Dimension tables

- Wide, flat, descriptive, denormalised (snowflaking is the exception, not the default). Decode codes into readable labels (`status_code` plus `status_label`).
- **Surrogate key** (`customer_key`) as the primary key: integer sequence or a deterministic hash of the business key plus version (`dbt_utils.generate_surrogate_key`). Keep the **durable business key** (`customer_id`) as a column.
- **Conformed dimensions** (`dim_date`, `dim_customer`, `dim_product`) are shared across facts with identical keys and attribute meanings, which makes cross-process analysis possible. Maintain them once, in one model.
- **Date dimension** generated, not derived on the fly: one row per date with calendar and fiscal attributes, holidays, week definitions, `is_weekend`, and so on. Add a separate time-of-day dimension only if needed.
- **Role-playing dimensions**: one physical dimension used in several roles (order date, ship date, delivery date) via views or aliased joins.
- **Degenerate dimensions**: transaction identifiers (order number, invoice number) stored directly on the fact, without a dimension table.
- **Junk dimensions**: combine low-cardinality flags and indicators (gift wrap, express, channel flags) into one small dimension instead of many columns or tiny dimensions.
- **Outriggers**: a dimension referencing another (customer referencing first purchase date); use sparingly.
- **Bridge tables**: many-to-many relationships (account with multiple customers, patient with multiple diagnoses), with weighting factors to avoid double counting.
- **Mini-dimensions**: split rapidly changing attributes (age band, credit score band) from a large dimension to keep SCD2 history manageable.

## Slowly changing dimensions (SCD)

| Type | Behaviour | Use for |
| --- | --- | --- |
| 0 | Retain original value forever | Original signup date, original channel |
| 1 | Overwrite, no history | Corrections, attributes where history is irrelevant (spelling of a name) |
| 2 | New row per change with `valid_from`, `valid_to`, `is_current` | Attributes whose history matters for reporting (customer segment, region, product category) |
| 3 | Previous value in an extra column | A single planned reorganisation (old and new territory) |
| 4 | Mini-dimension for rapidly changing attributes | Demographic bands, scores |
| 5 | Mini-dimension (Type 4) plus a Type 1 outrigger of the current mini-dimension key on the base dimension | Current band reporting without joining through the fact |
| 6 | Type 1 current values alongside Type 2 history (1+2+3) | Report on both "as was" and "as is" |
| 7 | Dual foreign keys: surrogate (as was) plus durable key (as is) | Flexible as-was and as-is reporting from the same fact |

SCD2 rules: half-open validity intervals (`valid_from <= t < valid_to`), `valid_to` of the current row set to a far-future date (`9999-12-31`) rather than null for simpler joins, no gaps or overlaps (test them), and fact rows join to the version valid at the event time. In dbt use snapshots on staging or source data; in Snowflake use streams and tasks or dynamic tables; in BigQuery Dataform use incremental models with merge logic.

## Late-arriving data

- **Late-arriving facts**: look up the dimension version valid at the event time, not the current one.
- **Late-arriving dimensions (early facts)**: insert an inferred member row with the business key and placeholder attributes, then update it (Type 1 on that row) when the real record arrives.
- Reprocess a lookback window in incremental models (see `ccs-data-engineering`).

## The bus matrix

Plan the warehouse as a matrix of business processes (rows) against conformed dimensions (columns). It shows which facts can be analysed together and drives the build order.

| Business process | Date | Customer | Product | Channel | Promotion | Warehouse |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Orders | X | X | X | X | X | |
| Payments | X | X | | X | | |
| Fulfilment | X | X | X | | | X |
| Inventory snapshot | X | | X | | | X |

## Physical design by platform

| Platform | Guidance |
| --- | --- |
| BigQuery | Partition facts by event date; cluster by the most filtered dimension keys; consider nested and repeated fields for header-line structures in OBTs; keep dimensions as small tables (broadcast joins) |
| Snowflake | Rely on natural load ordering; add clustering keys only for very large facts with poor pruning; transient tables for staging |
| ClickHouse | Prefer denormalised OBTs or dictionaries for dimension lookups (`dictGet`); `ORDER BY` on common filters; star joins work best with small right-hand dimensions |
| Databricks | Delta tables with liquid clustering or Z-ordering on filter keys; `MERGE` for SCD2; constraints are informational, so test them |
| Redshift | Distribution style `ALL` for small dimensions, `KEY` on the main join key for large facts, sort keys on dates |

Constraints (primary and foreign keys) are mostly informational in warehouses: declare them for documentation and optimisers where supported, and **enforce them with tests**.

## Naming

`fct_<process>` (grain in the description), `dim_<entity>`, `bridge_<a>_<b>`, `agg_<grain>_<measure>`, `snp_<entity>` for snapshots, surrogate keys `<entity>_key`, business keys `<entity>_id`, measures with units or currency (`net_amount_inr`, `quantity`), flags `is_`/`has_`, dates `<event>_date`, timestamps `<event>_at`. See `ccs-naming-conventions`.

## Testing the model

- Grain uniqueness on every fact (`unique_combination_of_columns`).
- `not_null` and `relationships` from every fact foreign key to its dimension (including unknown members).
- SCD2: no overlapping or gapped validity ranges per business key; exactly one current row per business key.
- Reconciliation: fact totals match the source system for a period within tolerance.
- Accepted values for decoded attributes; freshness on sources.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Just point the BI tool at the application database." | It slows production, exposes personal data, and every analyst reinvents joins. Build marts. |
| "One wide table per dashboard is simpler." | Metrics drift between dashboards. Build conformed stars first, then OBTs from them. |
| "We will decide the grain later." | Mixed grain causes double counting that nobody notices. Declare it first. |
| "Type 1 everywhere, history is rarely needed." | When it is needed, it is gone. Choose SCD types per attribute with the business. |
| "Store the margin percentage on the fact." | Percentages are not additive; totals will be wrong. Store numerator and denominator. |

## Verification checklist

- [ ] Business process and grain stated in the model description; grain enforced by a uniqueness test.
- [ ] Fact type chosen deliberately; measures classified as additive, semi-additive or non-additive.
- [ ] Dimensions conformed, wide and decoded; surrogate and durable business keys present.
- [ ] SCD type chosen per attribute; SCD2 validity tested for gaps and overlaps.
- [ ] Unknown and not-applicable members instead of null foreign keys.
- [ ] Bus matrix updated; physical design matches the platform guidance.
- [ ] Reconciliation and relationship tests pass.
