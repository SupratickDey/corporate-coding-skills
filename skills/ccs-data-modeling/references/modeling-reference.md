# Data Modeling Reference

Detail moved from the main skill.

## Bus matrix example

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
| Databricks | Delta tables with liquid clustering (automatic liquid clustering needs predictive optimization) instead of partitioning or `ZORDER` on new tables; `MERGE` for SCD2; constraints are informational, so test them |
| Redshift | Start with `DISTSTYLE AUTO` (automatic table optimization); explicit `ALL` for small dimensions that cannot be collocated, `KEY` on the shared join key of the fact and largest dimension (high cardinality, low skew), sort keys on dates |


## SCD types 4 to 7

| Type | Behaviour | Use for |
| --- | --- | --- |
| 4 | Mini-dimension for rapidly changing attributes | Demographic bands, scores |
| 5 | Mini-dimension (Type 4) plus a Type 1 outrigger of the current mini-dimension key on the base dimension | Current band reporting without joining through the fact |
| 6 | Type 1 current values alongside Type 2 history (1+2+3) | Report on both "as was" and "as is" |
| 7 | Dual foreign keys: surrogate (as was) plus durable key (as is) | Flexible as-was and as-is reporting from the same fact |
