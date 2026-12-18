---
name: ccs-api-design
description: REST, gRPC, GraphQL and webhook API design - naming, status codes, RFC 9457 errors, pagination, versioning, idempotency. Use when designing or changing an API.
---

# API Design

APIs are contracts that outlive the code behind them. Design them deliberately, document them as a spec first, and evolve them without breaking clients. Detailed examples are in `references/http-api-cookbook.md`.

## When to use

- Adding or changing an HTTP endpoint, gRPC service, GraphQL type, webhook, or event/message schema.
- Reviewing an API change for consistency and compatibility.

## Contract first

1. Write or update the spec before the implementation: OpenAPI 3.1 or 3.2 (3.2.1 is current; check that your linter and generators support 3.2 before adopting it) for HTTP, `.proto` for gRPC, SDL for GraphQL, AsyncAPI or JSON Schema/Avro/Protobuf for events.
2. Review the spec in the PR with the consumers.
3. Generate server stubs, clients and docs from the spec where tooling allows. Lint the spec in CI (Spectral, `buf lint`, `buf breaking`).

## Choosing a style

| Style | Use when |
| --- | --- |
| REST over HTTP/JSON | Public and partner APIs, CRUD-shaped resources, broad client compatibility |
| gRPC | Internal service-to-service calls with high throughput, streaming, strong typing |
| GraphQL | Client-driven aggregation for rich UIs with many entity types; needs query cost limits |
| Events (Pub/Sub, Kafka, SNS/SQS) | Decoupled notifications, fan-out, eventual consistency, audit trails |
| Webhooks | Notifying external systems of events |

## REST rules

### Resources and URLs
- Nouns, plural, kebab-case: `/v1/purchase-orders/{orderId}/line-items`.
- Hierarchy no deeper than two levels; use query filters beyond that.
- Identifiers are opaque strings (UUIDv7, ULID, or prefixed IDs like `ord_01HZX...`). Never expose sequential database IDs publicly.
- Actions that do not map to CRUD use a sub-resource verb with POST: `POST /v1/invoices/{id}:void` or `POST /v1/invoices/{id}/void`. Pick one convention per API.

### Methods

| Method | Semantics | Idempotent | Success code |
| --- | --- | --- | --- |
| GET | Read, no side effects | Yes | 200 |
| POST | Create or action | No (make it so with `Idempotency-Key`) | 201 + `Location` for create, 200/202 for actions |
| PUT | Full replace | Yes | 200 or 204 |
| PATCH | Partial update (JSON Merge Patch, RFC 7396) | Should be | 200 |
| DELETE | Remove | Yes | 204 (also 204 if already deleted) |

### Status codes
- `200` OK, `201` Created, `202` Accepted (async), `204` No Content.
- `400` malformed request, `401` unauthenticated, `403` authenticated but not allowed, `404` not found (also for resources the caller may not know exist), `409` conflict (state, duplicate, version mismatch), `412` precondition failed (ETag), `415` unsupported media type, `422` validation failed, `429` rate limited (with `Retry-After`).
- `500` unexpected server error, `502`/`503`/`504` upstream or availability problems.
- Never return `200` with an error body.

### Errors: RFC 9457 Problem Details

```json
{
  "type": "https://api.example.com/problems/insufficient-funds",
  "title": "Insufficient funds",
  "status": 422,
  "detail": "Account balance 120.00 is less than the requested 150.00.",
  "instance": "/v1/transfers/trf_01HZX4",
  "code": "INSUFFICIENT_FUNDS",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "errors": [{ "field": "amount", "message": "must not exceed available balance" }]
}
```

- Content type `application/problem+json`.
- Stable machine-readable `code`; human `title`/`detail` may change.
- Never leak stack traces, SQL, hostnames or internal IDs of other tenants.

### Naming and payloads
- JSON fields in `camelCase` (or `snake_case`; pick one per organisation and enforce it in the linter).
- Timestamps in RFC 3339 UTC: `"2026-12-11T08:15:30Z"`. Dates as `"2026-12-11"`.
- Money as an object with integer minor units and ISO 4217 currency: `{"amount": 15000, "currency": "INR"}`, or a decimal string. Never floats.
- Enums as `UPPER_SNAKE` strings; clients must tolerate unknown values.
- Booleans named as predicates (`isActive`). Avoid nullable booleans.
- Envelope only for collections: `{ "data": [...], "nextCursor": "..." }`. Single resources are returned unwrapped.

### Pagination, filtering, sorting
- Cursor-based pagination for anything that can grow: `?limit=50&cursor=eyJpZCI6...`. Return `nextCursor` (absent at the end). Default limit 20 to 50, max 100 to 500.
- Offset pagination only for small, stable admin lists.
- Filtering with explicit fields: `?status=OPEN&createdAfter=2026-01-01T00:00:00Z`.
- Sorting: `?sort=-createdAt,amount` with an allow-list of sortable fields.
- Sparse fieldsets if payloads are large: `?fields=id,status,total`.

### Idempotency and concurrency
- All POST endpoints that create or charge accept an `Idempotency-Key` header. Store key, request hash and response for at least 24 hours; replay the stored response for repeats; return `422` if the same key arrives with a different body and `409` (with `Retry-After`) while the original request is still in progress.
- Optimistic concurrency with `ETag` and `If-Match` on updates; return `412` on mismatch.

### Versioning and evolution
- Major version in the path (`/v1/`) for public HTTP APIs. Additive changes do not bump the version.
- **Non-breaking**: adding optional request fields, adding response fields, adding endpoints, adding enum values (if clients were told to tolerate unknowns).
- **Breaking**: removing or renaming fields, changing types or meaning, making optional fields required, changing status codes, tightening validation, changing defaults, changing URL structure.
- Deprecation: announce, mark in the spec (`deprecated: true`), send `Deprecation` (RFC 9745) and `Sunset` (RFC 8594) headers with a `Link` rel="deprecation", monitor usage, remove only after the sunset date and when usage is zero or contractually allowed.

### Security and limits
- Authenticate every request (OAuth 2.0 bearer tokens following RFC 9700 security practices: authorization code with PKCE, no implicit or password grants; or mTLS for service-to-service). Authorize at object level and per property (Broken Object Level Authorization is API1 and Broken Object Property Level Authorization, which covers mass assignment, is API3 in the OWASP API Security Top 10 2023; see `ccs-secure-coding`).
- Rate limit per client with `429`, `Retry-After` and `RateLimit` headers. The IETF RateLimit header draft is not yet an RFC and its syntax has changed between drafts, so pin the draft you implement in the spec and keep `Retry-After` authoritative.
- Request size limits, timeouts, and maximum page sizes.
- CORS allow-list for browser clients.

## gRPC rules

- Follow Google AIP and `buf` style: `package acme.orders.v1;`, services `OrderService`, RPCs `GetOrder`, `ListOrders`, `CreateOrder`, `UpdateOrder` (with `FieldMask`), `DeleteOrder`.
- One request and one response message per RPC (`GetOrderRequest`, `GetOrderResponse` or the resource), even if they are small today.
- Never reuse or renumber field tags; `reserved` removed fields and names.
- Use canonical status codes (`NOT_FOUND`, `INVALID_ARGUMENT`, `FAILED_PRECONDITION`, `ALREADY_EXISTS`, `PERMISSION_DENIED`, `UNAUTHENTICATED`, `RESOURCE_EXHAUSTED`, `UNAVAILABLE`) with `google.rpc.ErrorInfo` details.
- Always set deadlines on the client; propagate them.
- `buf breaking --against '.git#branch=main'` in CI.

## GraphQL rules

- Schema-first SDL, reviewed like any contract.
- Relay-style connections for lists (`edges`, `node`, `pageInfo`).
- Mutations take a single `input` object and return a payload with the changed object and `userErrors`.
- Enforce query depth and complexity limits, persisted queries for public clients, and DataLoader batching to avoid N+1.
- Deprecate fields with `@deprecated(reason: "...")`; never remove without usage evidence.
- Authorization in resolvers or the domain layer, not only at the gateway.

## Events and messaging

- Event names in past tense describing a fact: `order.placed`, `payment.captured`.
- Use a standard envelope (CloudEvents): `id`, `source`, `type`, `specversion`, `time`, `subject`, `datacontenttype`, `data`.
- Schemas registered and versioned (Schema Registry, Protobuf, Avro). Only backward-compatible evolution within a version: add optional fields with defaults; never remove or change types.
- Consumers are idempotent (dedupe by event `id`) and tolerate out-of-order delivery.
- Include enough data for common consumers, but not entire aggregates or sensitive personal data. Prefer IDs plus essential attributes.
- Dead-letter queues with alerting; replay tooling documented.
- Use the outbox pattern to publish events atomically with database changes.

## Webhooks

- Sign every payload (HMAC-SHA-256 with a per-subscriber secret) and send a timestamp; receivers verify both and reject stale timestamps (over 5 minutes).
- Retry with exponential backoff for at least 24 hours; deliver at-least-once; include an event ID for dedupe.
- Let subscribers rotate secrets with an overlap window.
- Senders block SSRF: resolve and reject private, loopback and link-local targets, require HTTPS, and do not follow redirects.

## Review checklist

- [ ] Spec updated and linted; consumers consulted for changes.
- [ ] Naming, status codes and error format follow this skill.
- [ ] Change is backward compatible, or versioned with a deprecation plan.
- [ ] Pagination, idempotency, concurrency control where relevant.
- [ ] AuthN, object-level AuthZ, rate limits and size limits in place.
- [ ] Contract tests or generated clients updated.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Only our frontend calls it, so breaking changes are fine." | Mobile apps, cached clients and partners linger for months. Version or stay compatible. |
| "We will add pagination when the list grows." | Adding it later is a breaking change. Paginate from day one. |
| "Returning 200 with an error flag is simpler." | It breaks HTTP tooling, retries, monitoring and client libraries. |
| "Floats are fine for prices." | 0.1 + 0.2 is not 0.3. Use integer minor units or decimals. |
