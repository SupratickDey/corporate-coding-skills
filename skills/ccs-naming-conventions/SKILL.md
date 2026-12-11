---
name: ccs-naming-conventions
description: Single source of truth for naming across the stack - identifiers per language, files and directories, repositories, branches and tags, database objects, API paths and fields, events and topics, environment variables, configuration keys, metrics and log fields, cloud resources, Kubernetes objects and labels, container images, feature flags, and data warehouse layers. Use whenever you name anything new, review names in a PR, or set conventions for a project.
---

# Naming Conventions

Names are the interface between people and systems. Consistent names make code searchable, infrastructure auditable and costs attributable. When a repository already has a convention, follow it; otherwise use these.

## Universal rules

1. **Intention-revealing**: the name says what it is or does, in domain language (`invoiceDueDate`, not `d2`).
2. **Consistent vocabulary**: one word per concept across the codebase (do not mix `fetch`, `get`, `retrieve`, `load` for the same operation; do not mix `customer`, `client`, `account` for the same entity). Keep a glossary for the domain.
3. **No encodings**: no Hungarian notation, type prefixes or `tbl_`/`str_`/`I` prefixes.
4. **Pronounceable and searchable**: avoid single letters outside tiny scopes and avoid ambiguous abbreviations.
5. **Units and formats explicit**: `timeoutSeconds`, `sizeBytes`, `amountMinor`, `createdAtUtc` when the type does not carry the unit.
6. **Booleans as predicates**: `isEnabled`, `hasAccess`, `canRetry`, `shouldNotify`.
7. **ASCII, lowercase where case-insensitive systems are involved** (URLs, DNS, buckets, Docker images, Kubernetes).
8. **No personal names, client names in shared infrastructure names unless the resource is client-dedicated, or secrets in names.**

## Case styles by context

| Context | Style | Example |
| --- | --- | --- |
| Python variables, functions, modules | `snake_case` | `calculate_tax`, `billing_service.py` |
| Python classes | `PascalCase` | `InvoiceGenerator` |
| Python constants | `UPPER_SNAKE_CASE` | `MAX_RETRIES` |
| Go exported / unexported | `PascalCase` / `camelCase`, initialisms uppercase | `ParseURL`, `userID` |
| Go packages | short lowercase, no underscores | `order`, `httpserver` |
| JavaScript/TypeScript variables, functions | `camelCase` | `fetchOrders` |
| TS types, classes, components | `PascalCase` | `OrderSummary` |
| Java/Kotlin/C#/Scala/Swift/Dart classes | `PascalCase` | `PaymentGateway` |
| Java/Kotlin/Scala/Swift/Dart methods, variables | `camelCase` | `capturePayment` |
| C# methods and properties | `PascalCase`; private fields `_camelCase` | `CapturePayment`, `_logger` |
| Java packages | reverse domain, lowercase | `com.example.billing.invoice` |
| Rust functions, variables, modules | `snake_case`; types `PascalCase`; constants `UPPER_SNAKE_CASE` | `parse_header`, `HttpClient` |
| C and C++ | follow project style; default `snake_case` functions, `PascalCase` types (C++), `UPPER_SNAKE` macros | `buffer_append`, `RingBuffer` |
| Ruby and Elixir | `snake_case` methods and files; `PascalCase` modules and classes | `OrderMailer` |
| PHP | PSR-1/PSR-12: `PascalCase` classes, `camelCase` methods | `InvoiceRepository::findByNumber` |
| R | `snake_case` (tidyverse style) | `clean_sales_data` |
| PowerShell functions | `Verb-Noun` with approved verbs, `PascalCase` | `Get-InvoiceReport` |
| Bash variables | `lower_snake` local, `UPPER_SNAKE` exported/env | `log_file`, `APP_ENV` |
| CSS classes | `kebab-case`; BEM `block__element--modifier` | `card__title--muted` |
| Environment variables | `UPPER_SNAKE_CASE` with app prefix | `BILLING_DATABASE_URL` |

## Files and directories

| Item | Convention | Example |
| --- | --- | --- |
| Source files | Follow language convention (see above); one primary type per file in Java, C#, Kotlin, Swift | `InvoiceService.java`, `invoice_service.py`, `invoice-service.ts` (TS: kebab-case or match framework) |
| React components | `PascalCase.tsx` | `OrderSummary.tsx` |
| Tests | Mirror source name with language suffix | `test_invoice_service.py`, `invoice_service_test.go`, `InvoiceServiceTests.cs`, `order-summary.test.tsx` |
| Directories | lowercase `kebab-case` (or `snake_case` in Python packages) | `payment-gateway/`, `billing_core/` |
| Markdown docs | `kebab-case.md`; well-known files uppercase | `deployment-guide.md`, `README.md`, `CHANGELOG.md` |
| ADRs | `NNNN-kebab-title.md` | `0007-use-postgres-for-orders.md` |
| Migrations | timestamp or sequence plus description | `20261211083000_add_refund_requests.sql`, `V12__add_refund_requests.sql` |
| Scripts | `kebab-case.sh`, verb first | `rotate-keys.sh`, `seed-dev-data.py` |

## Repositories

`<domain>-<component>[-<type>]`, lowercase kebab-case:

```
billing-api            payments-worker         web-checkout
platform-terraform     data-pipelines-dbt      mobile-customer-app
lib-auth-go            charts-billing          docs-engineering
```

Prefixes for shared types: `lib-` (libraries), `infra-`/`platform-` (infrastructure), `charts-` (Helm), `tool-` (internal tools), `template-` (scaffolds).

## Git

- Branches: `<type>/<ticket>-<short-desc>` such as `feat/PROJ-142-proration` (see `ccs-git-workflow`).
- Tags: `v<MAJOR>.<MINOR>.<PATCH>` such as `v1.4.0`; monorepo packages `<package>@v1.4.0` or `<package>/v1.4.0`.
- Commits: Conventional Commits.

## Databases

| Object | Convention | Example |
| --- | --- | --- |
| Database / schema | `snake_case`, domain-based | `billing`, `billing_audit` |
| Tables | `snake_case`, plural (or singular; pick one per database) | `invoices`, `invoice_lines` |
| Join tables | both entities | `user_roles` |
| Columns | `snake_case`; no table name prefix | `due_date`, `customer_id` |
| Primary key | `id` | `id` |
| Foreign keys | `<referenced_singular>_id` | `invoice_id` |
| Booleans | `is_`/`has_` prefix | `is_active` |
| Timestamps | `_at` suffix (instants), `_on`/`_date` (dates) | `created_at`, `billing_date` |
| Indexes | `ix_<table>__<columns>` | `ix_invoices__customer_id_due_date` |
| Unique constraints | `uq_<table>__<columns>` | `uq_users__tenant_id_email` |
| Foreign key constraints | `fk_<table>__<ref_table>` | `fk_invoice_lines__invoices` |
| Check constraints | `ck_<table>__<rule>` | `ck_invoices__amount_non_negative` |
| Views | `v_` prefix only if the database mixes views and tables confusingly; otherwise domain names | `active_customers` |
| Stored procedures | verb_noun | `recalculate_balances` |

## Data warehouse and analytics

| Layer | Prefix / dataset | Example |
| --- | --- | --- |
| Raw/landing | `raw_<source>` dataset | `raw_salesforce.accounts` |
| Staging | `stg_<source>__<entity>` | `stg_salesforce__accounts` |
| Intermediate | `int_<entity>__<verb>` | `int_orders__joined_payments` |
| Facts | `fct_<process>` | `fct_orders` |
| Dimensions | `dim_<entity>` | `dim_customers` |
| Marts / reporting | `mart_<domain>` dataset, `rpt_<report>` | `mart_finance.rpt_monthly_revenue` |
| Snapshots | `snp_<entity>` | `snp_customers` |

Metric columns state aggregation and unit: `revenue_usd`, `order_count`, `avg_basket_size_minor`.

## APIs

| Item | Convention | Example |
| --- | --- | --- |
| URL paths | lowercase, plural nouns, kebab-case | `/v1/purchase-orders/{orderId}/line-items` |
| Path parameters | `camelCase` | `{orderId}` |
| Query parameters | `camelCase` | `?createdAfter=...&pageSize=50` |
| JSON fields | `camelCase` (or `snake_case`, one per organisation) | `"dueDate"` |
| Headers | `Train-Case`, standard names first; custom without `X-` | `Idempotency-Key`, `Request-Id` |
| Error codes | `UPPER_SNAKE_CASE` | `INSUFFICIENT_FUNDS` |
| gRPC | packages `company.domain.v1`; services `PascalCaseService`; RPCs `VerbNoun`; fields `snake_case` | `billing.v1.InvoiceService/GetInvoice` |
| GraphQL | types `PascalCase`, fields `camelCase`, enums `UPPER_SNAKE` | `invoice(id:)` |

## Events, topics and queues

| Item | Convention | Example |
| --- | --- | --- |
| Event type | `<domain>.<entity>.<past-tense-verb>` | `billing.invoice.issued` |
| Topic / stream | `<env>.<domain>.<entity>.<event-or-purpose>[.v<N>]` | `prod.billing.invoice.events.v1` |
| Queue | `<consumer-service>.<purpose>` | `notifications.invoice-issued` |
| Dead-letter | `<queue>.dlq` | `notifications.invoice-issued.dlq` |
| Consumer group | `<service>-<purpose>` | `notifications-invoice-mailer` |
| Schema subject | `<topic>-value` | `prod.billing.invoice.events.v1-value` |

## Configuration and secrets

- Env vars: `<APP>_<SECTION>_<KEY>` such as `BILLING_DB_POOL_SIZE`.
- Config file keys: `snake_case` or `camelCase` matching the format's ecosystem (YAML often `snake_case`, JSON often `camelCase`).
- Secrets in managers: `<env>/<app>/<purpose>` or `<app>-<env>-<purpose>` such as `prod/billing/stripe-api-key`.
- Feature flags: `<area>.<feature>[.<variant>]`, lowercase kebab-case segments, with owner and expiry metadata: `checkout.one-click-pay`.

## Observability

| Item | Convention | Example |
| --- | --- | --- |
| Metric names | `snake_case`, unit suffix, `_total` for counters, namespace prefix | `billing_invoices_issued_total`, `http_server_request_duration_seconds` |
| Metric labels | `snake_case`, bounded values | `route`, `status_class` |
| Log fields | `snake_case`, OpenTelemetry semantic conventions where defined | `trace_id`, `order_id`, `http.request.method` |
| Span names | low cardinality, `<verb> <resource>` | `GET /v1/orders/{id}`, `capture payment` |
| Alerts | `PascalCase` symptom description | `CheckoutAvailabilityBurnRateFast` |
| Dashboards | `<team> / <service> / <purpose>` | `Payments / billing-api / Overview` |

## Cloud resources

Pattern: `<org>-<env>-<region>-<app>-<component>[-<nn>]`, lowercase, hyphens (or as the provider's character rules allow). Drop segments that the scope already implies (for example, region inside a regional project).

| Resource | Example |
| --- | --- |
| GCP project | `acme-billing-prod` |
| AWS account alias | `acme-billing-prod` |
| Azure resource group | `rg-billing-prod-cin` |
| VPC / VNet | `vpc-shared-prod`, `vnet-billing-prod-cin` |
| Subnet | `snet-billing-app-prod-cin` |
| Bucket | `acme-prod-billing-invoices` (globally unique, no dots) |
| Database instance | `pg-billing-prod-01` |
| Service account / role | `sa-billing-api@...`, `role-billing-api-prod` |
| Kubernetes cluster | `gke-prod-asia-south1-01`, `aks-prod-cin-01` |
| BigQuery dataset | `billing_prod_marts` (underscores; datasets disallow hyphens) |
| Terraform resource names | `snake_case` describing purpose | `google_storage_bucket.invoices` |

Azure CAF abbreviations (`rg`, `vnet`, `snet`, `kv`, `st`, `aks`, `func`, `appi`) are recommended on Azure.

**Mandatory tags/labels** on every resource: `owner`, `team`, `environment` (`dev`, `staging`, `prod`), `application`, `cost-center`, `data-classification`, `managed-by` (`terraform`).

## Kubernetes and containers

- Namespaces: `<team>-<env>` or `<app>-<env>`, lowercase.
- Object names: `<app>-<component>` such as `billing-api`, `billing-worker`.
- Labels: `app.kubernetes.io/name`, `app.kubernetes.io/instance`, `app.kubernetes.io/version`, `app.kubernetes.io/component`, `app.kubernetes.io/part-of`, `app.kubernetes.io/managed-by`, plus `team`, `environment`.
- Images: `<registry>/<org>/<app>[-<component>]:<semver>` plus git SHA tag; deploy by digest. Example: `asia-south1-docker.pkg.dev/acme/apps/billing-api:1.4.0`.
- Helm charts: chart name equals app name; values keys `camelCase`.

## Review checklist

- [ ] New names follow the case style of their context.
- [ ] Domain vocabulary is consistent with the glossary and existing code.
- [ ] Units, formats and booleans are explicit.
- [ ] Infrastructure names follow the pattern and carry mandatory tags.
- [ ] Metric labels are bounded; event names are past tense.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Everyone knows what `tmp2` means." | Nobody will in six months. Name it for what it holds. |
| "Tags are bureaucracy." | Untagged resources cannot be costed, owned or audited. |
| "Renaming is too risky now." | For code, IDEs rename safely. For infrastructure and APIs, plan an expand and contract migration. Do not leave misleading names. |
