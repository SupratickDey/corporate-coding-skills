---
name: ccs-microservices-design
description: Microservices standard - when to split, bounded contexts, data ownership, sagas, resilience patterns, contracts. Use for service boundaries or distributed design.
---

# Microservices Design

Microservices trade code complexity for operational complexity. Use them to let independent teams ship independently, not because they are fashionable.

## When to use

- Designing a new system with multiple teams or clear independent domains.
- Splitting a monolith or merging over-fragmented services.
- Choosing how services communicate and share data.

## Decide the architecture first

| Situation | Recommendation |
| --- | --- |
| One team, new product, unclear domain | **Modular monolith**: one deployable, strict internal module boundaries |
| Several teams, domains stable and well understood | Microservices aligned to bounded contexts and teams |
| Hotspot with different scaling or reliability needs | Extract that capability only |
| Distributed monolith (services that must deploy together) | Merge back or redraw boundaries |

Record the decision in an ADR. Conway's law applies: service boundaries should match team boundaries.

## Decomposition with domain-driven design

1. Run event storming or domain mapping with domain experts: identify domain events, commands, aggregates and actors.
2. Group into **bounded contexts**: areas where a term has one meaning (an "account" in billing differs from an "account" in identity).
3. Classify subdomains: core (differentiating, build in-house with best engineers), supporting, generic (buy or use SaaS).
4. Draw a context map: upstream/downstream relations, anti-corruption layers where models differ, shared kernel only when unavoidable.
5. One service (or a small set) per bounded context, owned by one team.

Good boundary signals: high cohesion inside, few synchronous calls across, can change and deploy independently, owns its data. Bad signals: chatty calls, shared database tables, lockstep deployments, a change touching many services.

## Data ownership

- **Database per service** (logical at minimum: separate schema and credentials). No service reads or writes another service's tables.
- Share data through APIs or events. Replicate read models where needed (CQRS), accepting eventual consistency.
- Reference other services' entities by ID; do not copy full records unless as a deliberate, event-maintained read model.
- Reporting and analytics consume events or CDC into the warehouse, not cross-service joins in production databases.

## Communication

| Style | Use for | Watch out for |
| --- | --- | --- |
| Synchronous request/response (REST, gRPC) | Queries needing an immediate answer; commands where the caller needs the result now | Temporal coupling, cascading failures, latency chains |
| Asynchronous events (pub/sub) | Notifying others that something happened; decoupled reactions | Eventual consistency, ordering, duplicate handling |
| Asynchronous commands (queues) | Work to be done by one consumer, load levelling | Poison messages, retries, backpressure |
| Workflow orchestration (Temporal, Step Functions, Workflows) | Long-running multi-step processes with compensation | Orchestrator becomes a central point; keep business rules in services |

Rules:
- Prefer asynchronous events between bounded contexts; keep synchronous call chains to a depth of two or less in the request path.
- Every synchronous call has a timeout, a retry policy (only for idempotent operations, at most 3 attempts with backoff and jitter, and a retry budget of about 10% of requests so retries cannot multiply load) and a circuit breaker. Propagate the caller's deadline and give each hop less time than its caller.
- Contracts are versioned and backward compatible (see `ccs-api-design`); consumers are tolerant readers; consumer-driven contract tests (Pact or schema checks) run in CI for every consumer.
- Messaging details in `ccs-messaging-queues`.

## Edge and routing

- **API gateway** at the edge for authentication, rate limiting, routing, request size limits and TLS termination. No business logic in the gateway.
- **Backend for frontend (BFF)** per client type when web and mobile need different aggregations.
- Service discovery through the platform (Kubernetes DNS, Cloud Run URLs, Consul); never hardcoded IPs.
- **Service mesh** (Istio, Linkerd, Cilium) when you need mTLS everywhere, uniform traffic policies and telemetry across many services; avoid it for a handful of services where libraries suffice. Prefer sidecarless modes (Istio ambient, Cilium) to cut per-pod overhead.

## Resilience patterns

| Pattern | Purpose |
| --- | --- |
| Timeouts | Bound waiting; set per call from the latency budget |
| Retries with exponential backoff and jitter | Recover from transient failures; cap attempts; idempotent operations only |
| Circuit breaker | Stop calling a failing dependency; fail fast; probe for recovery |
| Bulkhead | Isolate resources (pools, threads) per dependency so one failure cannot exhaust all |
| Rate limiting and load shedding | Protect services from overload; return 429/503 early |
| Fallbacks and graceful degradation | Serve cached or partial results when a dependency is down |
| Idempotency keys | Make retries safe for commands |
| Health checks and readiness | Route traffic only to healthy instances |

Use well-tested libraries (resilience4j, Polly, failsafe-go, tenacity, cockatiel) or the mesh; do not hand-roll.

## Distributed transactions

- No two-phase commit across services.
- **Saga** pattern for multi-service business transactions: a sequence of local transactions with compensating actions on failure.
  - Choreography (services react to events) for simple flows with few steps.
  - Orchestration (a coordinator service or workflow engine) for complex flows; clearer visibility and error handling.
- **Transactional outbox**: write the business change and the event to the same database transaction; a relay publishes from the outbox table. Guarantees no lost or phantom events.
- **Inbox / dedupe table** on consumers to process each message once.
- Design compensations as real business operations (refund, release reservation), not database rollbacks.

## Consistency

- Accept eventual consistency between services and design the UX for it (pending states, notifications).
- Keep invariants that must be strongly consistent inside one aggregate in one service.
- Use correlation and causation IDs across messages for tracing.

## Observability

- Distributed tracing across every hop including queues (W3C trace context), structured logs with trace IDs, RED metrics per service and per dependency (see `ccs-observability`).
- A service catalog (Backstage or similar) lists every service with owner, docs, APIs, dependencies, SLOs and runbooks (see `ccs-metadata-management`).

## Security

- Zero trust: every service authenticates callers (mTLS or signed service tokens) and authorizes per operation.
- Propagate end-user identity (validated JWT or token exchange) when downstream decisions depend on the user; never trust headers set by clients.
- Least-privilege credentials per service; secrets from a manager.
- Network policies restrict which services can talk to which.

## Deployment independence

- Each service has its own repository or path, pipeline, versioning and release cadence.
- Backward-compatible changes allow any order of deployment; contract tests in CI catch breaks.
- Feature flags for coordinated releases instead of lockstep deploys.

## Service template checklist

Every new service starts from a template that includes:

- [ ] Standard structure and Make targets (see `ccs-project-structure`).
- [ ] Health endpoints, graceful shutdown, config validation.
- [ ] Structured logging, tracing, metrics, dashboards as code.
- [ ] AuthN/AuthZ middleware, input validation, error format.
- [ ] Resilience defaults for outbound calls.
- [ ] Dockerfile, Kubernetes/Helm or serverless manifest, CI/CD pipeline.
- [ ] README, runbook, ADR folder, OpenAPI or proto, CODEOWNERS.
- [ ] Catalog entry with owner and tier (see `ccs-system-design`).

## Anti-patterns

| Anti-pattern | Symptom | Fix |
| --- | --- | --- |
| Distributed monolith | Services deploy together, share libraries with domain logic | Redraw boundaries, merge, or make contracts backward compatible |
| Shared database | Multiple services write the same tables | Assign ownership, expose APIs/events, migrate |
| Nano-services | One function per service, chatty calls | Merge into cohesive services |
| Synchronous chains | A request fans through five services | Async events, read models, BFF aggregation |
| Entity services | `CustomerService`, `OrderService` as CRUD wrappers with logic elsewhere | Services around business capabilities |
| Shared domain library | Every service imports `common-models` | Each service owns its model; share only contracts and generic tooling |

## Example

Checkout calls Payments synchronously with a timeout from its latency budget, at most 3 attempts with backoff and jitter on the idempotent authorize call (with an `Idempotency-Key`), and a circuit breaker. Order placement runs as an orchestrated saga: Orders writes the order and an `OrderPlaced` event in one transaction (outbox), Inventory reserves stock, and if payment capture fails the saga releases the reservation and cancels the order as business operations, not rollbacks. Each consumer dedupes by message ID in an inbox table.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Microservices will make us faster." | Only with independent teams and mature platform automation. Otherwise a modular monolith is faster. |
| "We will share the database for now." | Shared tables couple services permanently. Separate ownership from day one. |
| "Retries make it reliable." | Retries without timeouts, backoff and idempotency cause retry storms and duplicates. |
| "Two-phase commit keeps it simple." | It couples availability across services. Use sagas and outbox. |
