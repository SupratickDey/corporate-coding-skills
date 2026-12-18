---
name: ccs-metadata-management
description: Metadata standard - data catalogs, glossary, lineage, data contracts, ownership, service catalog. Use when documenting or governing data and service assets.
---

# Metadata Management

Metadata is data about our data, services and APIs: what they are, who owns them, where they come from, how sensitive they are and how fresh. Without it, nothing is discoverable, governable or safely changeable.

## When to use

- Creating a dataset, table, pipeline, service, API, topic or ML model.
- Setting up a data catalog, service catalog or lineage.
- Defining data ownership, classification, retention or contracts.
- Preparing for audits or privacy requests that need to locate data.

## Types of metadata

| Type | Examples | Source |
| --- | --- | --- |
| Business | Definitions, glossary terms, KPIs and their formulas, owners, stewards | Glossary, catalog |
| Technical | Schemas, data types, partitions, APIs, event schemas, code location | Warehouse, schema registry, repos |
| Operational | Freshness, row counts, job runs, SLAs, quality test results, cost | Orchestrator, observability, warehouse |
| Governance | Classification, policy tags, retention, legal basis, access policies | Catalog, policy engine |
| Lineage | Upstream sources and downstream consumers at dataset and column level | OpenLineage, dbt/Dataform, warehouse lineage |
| Usage | Query frequency, top users, dashboards depending on the asset | Warehouse audit logs, BI tools |

## Principles

1. **Metadata as code**: definitions live next to the asset in the repository (dbt `schema.yml`, Dataform `config` blocks, `catalog-info.yaml`, OpenAPI, AsyncAPI, schema files) and are published to catalogs by CI. Manual catalog edits are the exception.
2. **Every asset has an owner** (a team, not an individual) and a steward for business meaning.
3. **Classify at creation**: no table, bucket or topic without a data classification.
4. **Automate harvesting** of technical, operational and lineage metadata; humans write the business meaning.
5. **One glossary**: a business term has one definition, referenced by datasets and metrics.

## Required metadata per asset

### Datasets and tables
- Name, description (purpose, grain: "one row per order line"), owner team, steward, domain.
- Column descriptions; primary and business keys; units and currencies.
- Classification per column (public, internal, confidential, restricted/personal) and policy tags.
- Freshness SLA and update schedule; retention period; source systems.
- Quality tests and their status; lineage upstream and downstream.
- Tags: domain, tier (see `ccs-system-design`), certified/deprecated status.

Example (dbt):

```yaml
models:
  - name: fct_orders
    description: "One row per order. Revenue in INR minor units. Source of truth for finance reporting."
    meta:
      owner: team-data-commerce
      steward: finance-analytics
      tier: 1
      freshness_sla: "hourly"
      retention: "7y"
    config:
      contract: { enforced: true }   # every column must then be listed with name and data_type
      persist_docs: { relation: true, columns: true }   # required for policy_tags to apply
    columns:
      - name: order_id
        description: "Business key of the order."
        data_type: string
        constraints: [{ type: not_null }, { type: primary_key }]
        data_tests: [unique]   # `tests:` is the pre-1.8 key
      - name: customer_email
        description: "Customer email at time of order."
        data_type: string
        meta: { classification: restricted, pii: true }
        policy_tags: ["projects/acme/locations/asia-south1/taxonomies/123/policyTags/pii-email"]
```

### Services (service catalog)
Backstage `catalog-info.yaml` in every repository:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: billing-api
  description: Issues invoices and captures payments.
  annotations:
    github.com/project-slug: example/billing-api
    pagerduty.com/service-id: PXXXXXX
  tags: [python, fastapi, tier-1]
  links:
    - url: https://runbooks.example.com/billing-api
      title: Runbook
spec:
  type: service
  lifecycle: production
  owner: team-payments
  system: billing
  providesApis: [billing-api-v1]
  consumesApis: [payments-provider-api]
  dependsOn: [resource:billing-postgres, resource:invoice-events-topic]
```

### APIs and events
- OpenAPI/AsyncAPI/proto files are the metadata; publish them to the API catalog and developer portal.
- Event types registered in the schema registry with owner, description, compatibility mode and example payloads.

### ML models
- Model card: purpose, training data and lineage, evaluation metrics, limitations, owner, version, approval status, monitoring.

## Data contracts

A data contract is an agreement between a producer and consumers about a dataset or event:

- Schema (names, types, nullability, keys) and semantics (definitions, units).
- Quality expectations (tests and thresholds) and freshness SLA.
- Classification and allowed uses.
- Versioning and change policy (backward-compatible changes only within a version; deprecation notice period for breaking changes).
- Ownership and support channel.

Enforce in CI: dbt model contracts (`contract.enforced: true`, which fail the build on column or type drift), Dataform assertions, schema registry compatibility, `datacontract-cli` or similar checks. For a tool-neutral contract file use the Open Data Contract Standard (ODCS, Bitol project) so producers and consumers lint the same YAML. Run the contract check on the producer's PR, not only in production.

## Lineage

- Emit lineage automatically: dbt and Dataform produce model lineage; use OpenLineage integrations for Airflow, Spark, Flink, Dataflow; enable warehouse-native lineage (BigQuery/Knowledge Catalog, Unity Catalog, Snowflake ACCESS_HISTORY, Purview).
- Use lineage for impact analysis before changing or deprecating an asset, and for root-cause analysis when data is wrong.
- Column-level lineage for restricted data to prove where personal data flows.

## Classification and policies

- Use a taxonomy aligned with the data classification policy (see `ccs-it-standards-compliance`).
- Apply policy tags or masking policies at the column level (BigQuery policy tags, Snowflake masking policies and tags, Unity Catalog tags, Purview labels).
- Automate detection of sensitive data (Cloud DLP / Sensitive Data Protection, Macie, Purview scanners) and reconcile with declared classifications.

## Lifecycle and quality of metadata

- Status values: `experimental`, `production`/`certified`, `deprecated` (with replacement and sunset date), `retired`.
- Review ownership quarterly; orphaned assets (no owner team) are flagged and either adopted or retired.
- Track metadata completeness as a metric: percent of production assets with owner, description, classification and tests. Target 100% for Tier 1.

## Tooling options

| Category | Options |
| --- | --- |
| Data catalog | Google Knowledge Catalog (formerly Dataplex Universal Catalog), Databricks Unity Catalog, Microsoft Purview, AWS Glue Data Catalog / DataZone, Snowflake Horizon, DataHub, OpenMetadata, Collibra, Atlan, Alation |
| Lineage | OpenLineage + Marquez, dbt docs, Dataform, catalog-native lineage |
| Service catalog | Backstage, Port, Cortex, OpsLevel |
| Schema registry | Confluent, Apicurio, AWS Glue, Pub/Sub schemas |
| API catalog | Backstage API plugin, Apigee, Azure API Management, Postman |

## Review checklist

- [ ] New asset has owner team, description, classification and lifecycle status.
- [ ] Metadata defined as code next to the asset and published by CI.
- [ ] Column descriptions, keys, units and policy tags for sensitive columns.
- [ ] Lineage captured automatically; impact analysis done for changes.
- [ ] Data contract or schema compatibility enforced.
- [ ] Service has `catalog-info.yaml` with owner, tier, APIs and dependencies.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Everyone on the team knows what this table means." | Teams change. Undocumented data gets misused and misreported. |
| "We will catalog it after go-live." | After go-live nobody does. Metadata as code makes it part of the PR. |
| "Classification slows us down." | Unclassified personal data is a compliance incident waiting to happen. |
