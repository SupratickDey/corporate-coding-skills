# Application (OLTP) Schema Design: Worked Example

A complete, normalised PostgreSQL schema for a multi-tenant order management application, built step by step. Use it as a template for designing transactional schemas. The analytical model built from the same domain is in `ccs-data-modeling`.

## Contents

1. From requirements to entities
2. Normalisation walkthrough (1NF to BCNF)
3. Logical model (ERD)
4. Physical DDL
5. Row-level security for tenant isolation
6. Indexing rationale
7. Migration file conventions
8. When to denormalise
9. Schema review checklist

## 1. From requirements to entities

Requirements (abridged):
- Tenants (merchant companies) have users, customers, products and orders.
- A customer can have several addresses; an order ships to one address and bills to one address, as they were at order time.
- An order has one or more lines; each line is a product at a price at order time.
- Orders can be paid by several payments (partial captures, retries) and partially refunded.
- Product prices change over time; historical orders keep their original price.

Entities: `tenant`, `app_user`, `customer`, `customer_address`, `product`, `product_price`, `sales_order`, `order_line`, `order_address` (snapshot), `payment`, `refund`, `order_status_history`.

Naming: plural or singular tables consistently (this example uses plural), `snake_case`, `id` primary keys, `<entity>_id` foreign keys, `_at` for timestamps (see `ccs-naming-conventions`).

## 2. Normalisation walkthrough

Start from the denormalised spreadsheet a business user might send:

| order_no | order_date | customer_name | customer_email | customer_phones | ship_address | sku | product_name | qty | unit_price | currency | payment_ref | paid_amount |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1001 | 2026-12-01 | Asha Rao | asha@example.com | 98..., 99... | 12 MG Road, Pune | SKU-1 | Kettle | 2 | 1499.00 | INR | pay_1 | 2998.00 |
| 1001 | 2026-12-01 | Asha Rao | asha@example.com | 98..., 99... | 12 MG Road, Pune | SKU-7 | Mug | 4 | 299.00 | INR | pay_1 | 1196.00 |

Problems: repeated customer data (update anomalies), a multi-valued `customer_phones` field, payments mixed with lines, product names duplicated per order.

| Normal form | Rule | Change in this example |
| --- | --- | --- |
| **1NF** | Atomic values, no repeating groups, a key identifies each row | Split `customer_phones` into a `customer_phones` table (or typed columns if there are exactly two roles); one row per order line with key `(order_no, sku)` |
| **2NF** | No non-key attribute depends on part of a composite key | `order_date` and customer columns depend only on `order_no`: move them to `sales_orders`. `product_name` depends only on `sku`: move to `products` |
| **3NF** | No transitive dependencies (non-key depending on non-key) | `customer_email` depends on the customer, not the order: move to `customers` and keep `customer_id` on the order. Address parts depend on the address: move to `customer_addresses` |
| **BCNF** | Every determinant is a candidate key | Payments are not determined by order lines: separate `payments` with its own key referencing the order |
| **4NF** | No independent multi-valued facts in one table | Customer phones and customer tags in one table would multiply rows: keep them in separate tables |

Deliberate exceptions (not violations):
- `order_lines.unit_price_minor` and `order_lines.product_name` are **snapshots** of facts at order time. They are historical facts about the line, not copies of the current product, so they belong on the line.
- `order_addresses` snapshots the shipping and billing address at order time, because later edits to a customer's address book must not change past orders.

## 3. Logical model

```mermaid
erDiagram
  tenants ||--o{ app_users : has
  tenants ||--o{ customers : has
  tenants ||--o{ products : sells
  customers ||--o{ customer_addresses : keeps
  products ||--o{ product_prices : "priced over time"
  customers ||--o{ sales_orders : places
  sales_orders ||--|{ order_lines : contains
  products ||--o{ order_lines : "ordered as"
  sales_orders ||--|{ order_addresses : "ships and bills to"
  sales_orders ||--o{ payments : "paid by"
  payments ||--o{ refunds : "refunded by"
  sales_orders ||--o{ order_status_history : "moves through"
```

## 4. Physical DDL (PostgreSQL 15+)

```sql
-- V1__create_core_schema.sql
create extension if not exists citext;

create table tenants (
    id            uuid primary key,                 -- UUIDv7: application-generated, or default uuidv7() on PostgreSQL 18+
    name          text not null check (length(name) between 1 and 200),
    country_code  char(2) not null check (country_code ~ '^[A-Z]{2}$'),
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now()
);

create table app_users (
    id            uuid primary key,
    tenant_id     uuid not null references tenants (id) on delete restrict,
    email         citext not null,
    display_name  text not null,
    role          text not null check (role in ('OWNER', 'ADMIN', 'STAFF', 'VIEWER')),
    is_active     boolean not null default true,
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now(),
    constraint uq_app_users__tenant_id_email unique (tenant_id, email)
);

create table customers (
    id            uuid primary key,
    tenant_id     uuid not null references tenants (id) on delete restrict,
    external_ref  text,                                -- id in the merchant's own system
    full_name     text not null,
    email         citext,
    phone_e164    text check (phone_e164 ~ '^\+[1-9][0-9]{7,14}$'),
    marketing_consent_at timestamptz,                  -- consent evidence (privacy law)
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now(),
    constraint uq_customers__tenant_id_email unique (tenant_id, email),
    constraint uq_customers__tenant_id_external_ref unique (tenant_id, external_ref),
    constraint uq_customers__tenant_id_id unique (tenant_id, id)   -- enables composite FKs
);

create table customer_addresses (
    id            uuid primary key,
    tenant_id     uuid not null,
    customer_id   uuid not null,
    label         text not null default 'default',
    line1         text not null,
    line2         text,
    city          text not null,
    region        text,
    postal_code   text not null,
    country_code  char(2) not null,
    is_default    boolean not null default false,
    created_at    timestamptz not null default now(),
    constraint fk_customer_addresses__customers
        foreign key (tenant_id, customer_id) references customers (tenant_id, id) on delete cascade
);
-- At most one default address per customer
create unique index uq_customer_addresses__default
    on customer_addresses (customer_id) where is_default;

create table products (
    id            uuid primary key,
    tenant_id     uuid not null references tenants (id),
    sku           text not null,
    name          text not null,
    is_active     boolean not null default true,
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now(),
    constraint uq_products__tenant_id_sku unique (tenant_id, sku),
    constraint uq_products__tenant_id_id unique (tenant_id, id)
);

-- Price history: non-overlapping validity ranges per product and currency
create extension if not exists btree_gist;
create table product_prices (
    id               uuid primary key,
    tenant_id        uuid not null,
    product_id       uuid not null,
    currency         char(3) not null,
    unit_price_minor bigint not null check (unit_price_minor >= 0),
    valid_during     tstzrange not null,
    constraint fk_product_prices__products
        foreign key (tenant_id, product_id) references products (tenant_id, id),
    constraint ex_product_prices__no_overlap
        exclude using gist (product_id with =, currency with =, valid_during with &&)
);

create table sales_orders (
    id               uuid primary key,
    tenant_id        uuid not null,
    order_number     bigint not null,                  -- human-facing, sequential per tenant
    customer_id      uuid not null,
    status           text not null check (status in ('DRAFT', 'PLACED', 'PAID', 'SHIPPED', 'DELIVERED', 'CANCELLED')),
    currency         char(3) not null,
    placed_at        timestamptz,
    version          integer not null default 0,       -- optimistic locking
    created_at       timestamptz not null default now(),
    updated_at       timestamptz not null default now(),
    constraint uq_sales_orders__tenant_id_order_number unique (tenant_id, order_number),
    constraint uq_sales_orders__tenant_id_id unique (tenant_id, id),
    constraint fk_sales_orders__customers
        foreign key (tenant_id, customer_id) references customers (tenant_id, id),
    constraint ck_sales_orders__placed_at_required
        check (status = 'DRAFT' or placed_at is not null)
);

create table order_lines (
    id               uuid primary key,
    tenant_id        uuid not null,
    order_id         uuid not null,
    line_number      smallint not null check (line_number > 0),
    product_id       uuid not null,
    product_sku      text not null,                    -- snapshot at order time
    product_name     text not null,                    -- snapshot at order time
    quantity         integer not null check (quantity > 0),
    unit_price_minor bigint not null check (unit_price_minor >= 0),
    discount_minor   bigint not null default 0 check (discount_minor >= 0),
    tax_minor        bigint not null default 0 check (tax_minor >= 0),
    constraint uq_order_lines__order_id_line_number unique (order_id, line_number),
    constraint fk_order_lines__sales_orders
        foreign key (tenant_id, order_id) references sales_orders (tenant_id, id) on delete cascade,
    constraint fk_order_lines__products
        foreign key (tenant_id, product_id) references products (tenant_id, id),
    constraint ck_order_lines__discount_le_gross
        check (discount_minor <= quantity * unit_price_minor)
);

create table order_addresses (
    order_id      uuid not null,
    tenant_id     uuid not null,
    address_role  text not null check (address_role in ('SHIPPING', 'BILLING')),
    line1         text not null,
    line2         text,
    city          text not null,
    region        text,
    postal_code   text not null,
    country_code  char(2) not null,
    primary key (order_id, address_role),
    constraint fk_order_addresses__sales_orders
        foreign key (tenant_id, order_id) references sales_orders (tenant_id, id) on delete cascade
);

create table payments (
    id                 uuid primary key,
    tenant_id          uuid not null,
    order_id           uuid not null,
    provider           text not null,
    provider_reference text not null,
    status             text not null check (status in ('PENDING', 'AUTHORIZED', 'CAPTURED', 'FAILED', 'VOIDED')),
    amount_minor       bigint not null check (amount_minor > 0),
    currency           char(3) not null,
    idempotency_key    text not null,
    captured_at        timestamptz,
    created_at         timestamptz not null default now(),
    constraint uq_payments__provider_reference unique (provider, provider_reference),
    constraint uq_payments__tenant_id_idempotency_key unique (tenant_id, idempotency_key),
    constraint uq_payments__tenant_id_id unique (tenant_id, id),
    constraint fk_payments__sales_orders
        foreign key (tenant_id, order_id) references sales_orders (tenant_id, id)
);

create table refunds (
    id             uuid primary key,
    tenant_id      uuid not null,
    payment_id     uuid not null,
    amount_minor   bigint not null check (amount_minor > 0),
    reason         text not null check (reason in ('DAMAGED', 'LATE', 'NOT_RECEIVED', 'OTHER')),
    status         text not null check (status in ('REQUESTED', 'APPROVED', 'REJECTED', 'COMPLETED')),
    requested_at   timestamptz not null default now(),
    completed_at   timestamptz,
    constraint fk_refunds__payments
        foreign key (tenant_id, payment_id) references payments (tenant_id, id)
);

-- Append-only history: the source for analytics accumulating snapshots
create table order_status_history (
    id            bigint generated always as identity primary key,
    tenant_id     uuid not null,
    order_id      uuid not null,
    from_status   text,
    to_status     text not null,
    changed_at    timestamptz not null default now(),
    changed_by    uuid,                                -- app_users.id or null for system
    constraint fk_order_status_history__sales_orders
        foreign key (tenant_id, order_id) references sales_orders (tenant_id, id)
);

-- Transactional outbox for reliable events (see ccs-messaging-queues)
create table outbox (
    id            uuid primary key,
    aggregate_id  uuid not null,
    event_type    text not null,
    payload       jsonb not null,
    created_at    timestamptz not null default now(),
    published_at  timestamptz
);
create index ix_outbox__unpublished on outbox (created_at) where published_at is null;
```

Design notes:
- **Composite foreign keys including `tenant_id`** make it impossible for an order in tenant A to reference a customer in tenant B, enforced by the database, not just the code.
- **Money** in integer minor units plus an ISO 4217 currency column. Over-refund protection (sum of refunds not above captured amount) is enforced in the service inside a transaction with `select ... for update` on the payment, because it spans rows.
- **Status** as `text` with `check` constraints is easy to evolve; a lookup table is preferable when statuses carry attributes or are managed by users. PostgreSQL enums are hard to change.
- **Snapshots** on `order_lines` and `order_addresses` preserve history; `product_prices` keeps price history with a non-overlap exclusion constraint.
- **Human-facing numbers** (`order_number`) are separate from opaque primary keys and generated per tenant (a per-tenant counter row updated with `update ... returning` inside the order transaction).
- **`updated_at`** is maintained by one code path (a trigger or the ORM), never ad hoc.

## 5. Row-level security for tenant isolation

```sql
alter table sales_orders enable row level security;
alter table sales_orders force row level security;

create policy tenant_isolation on sales_orders
    using (tenant_id = current_setting('app.tenant_id')::uuid)
    with check (tenant_id = current_setting('app.tenant_id')::uuid);

-- The application sets the tenant per transaction:
-- begin; set local app.tenant_id = '...'; ...; commit;
```

Repeat for every tenant-owned table. The application role must not own the tables and must not have `bypassrls`.

## 6. Indexing rationale

```sql
-- V2__core_indexes.sql (created concurrently on existing tables; see migration rules)
create index ix_sales_orders__tenant_id_customer_id_placed_at
    on sales_orders (tenant_id, customer_id, placed_at desc);          -- customer order history
create index ix_sales_orders__tenant_id_status_placed_at
    on sales_orders (tenant_id, status, placed_at desc);               -- operations queues by status
create index ix_order_lines__tenant_id_product_id
    on order_lines (tenant_id, product_id);                            -- FK and product sales lookups
create index ix_payments__tenant_id_order_id on payments (tenant_id, order_id);
create index ix_refunds__tenant_id_payment_id on refunds (tenant_id, payment_id);
create index ix_order_status_history__order_id_changed_at
    on order_status_history (order_id, changed_at);
create index ix_customer_addresses__tenant_id_customer_id
    on customer_addresses (tenant_id, customer_id);
```

Every index maps to a known query; `tenant_id` leads because every query is tenant-scoped. Unique constraints already create indexes, so do not duplicate them.

## 7. Migration file conventions

- One logical change per file, named by version and purpose: `V3__add_refund_reason_note.sql`.
- Expand and contract for changes to existing columns (see the main skill).
- Large tables: `create index concurrently` (outside a transaction), `alter table ... add constraint ... not valid` then `validate constraint`.
- Each migration has a tested rollback (`U3__...` or down migration) or a documented forward fix.
- Seed only reference data (countries, currencies) in migrations; never customer data.

## 8. When to denormalise in the application database

Only with evidence and a consistency mechanism:

| Denormalisation | When | Keep consistent by |
| --- | --- | --- |
| Cached totals on `sales_orders` (`total_minor`) | Order lists need totals and summing lines is measurably slow | Computing in the same transaction that writes lines; a check job comparing totals |
| Read model table for a heavy screen | Complex joins on a hot path | Event-driven projection from the outbox; rebuildable |
| JSONB attributes | Genuinely variable attributes per tenant or product type | JSON Schema validation in the application; GIN index for queried keys |

Reporting and analytics never justify denormalising the OLTP schema. Model them separately in the warehouse (see `ccs-data-modeling`).

## 9. Schema review checklist

- [ ] Every table has a primary key and a documented grain ("one row per order line").
- [ ] Schema is in 3NF/BCNF except documented snapshots or measured denormalisations.
- [ ] Foreign keys (with tenant in composite keys for multi-tenant data), unique, check and exclusion constraints enforce business rules.
- [ ] Types: `timestamptz`, integer minor units or `numeric` for money, `citext` or normalised case for emails, constrained text for codes.
- [ ] Personal data columns identified and classified; consent and retention modelled.
- [ ] Indexes match documented queries; no duplicate indexes.
- [ ] Row-level security or tenant-scoped repositories enforced.
- [ ] Outbox or CDC in place for events that analytics and other services consume.
