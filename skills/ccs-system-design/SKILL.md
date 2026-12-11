---
name: ccs-system-design
description: System design principles and service criticality tiers - Tier 1 (mission critical), Tier 2 (business critical) and Tier 3 (standard) definitions with required SLOs, redundancy, DR, on-call, testing and change controls per tier; classic 3-tier and n-tier architecture; scalability (horizontal scaling, stateless services, sharding, caching, CDNs), availability and consistency trade-offs (CAP, PACELC), capacity planning, back-of-the-envelope estimation, rate limiting, and the design review template. Use when designing a new system or major feature, classifying a service's tier, reviewing an architecture, planning capacity, or preparing a system design document.
---

# System Design and Service Tiers

Good system design is the art of making trade-offs explicit. Start from requirements and the service's criticality tier, estimate the load, and choose the simplest architecture that meets both.

## When to use

- Designing a new system, service or major feature.
- Assigning or reviewing a service's criticality tier.
- Architecture and production readiness reviews.
- Capacity planning and scaling decisions.

## Service criticality tiers

Every production service is assigned a tier at design time, recorded in the service catalog (see `ccs-metadata-management`). The tier drives the non-functional requirements below. Downstream dependencies of a Tier 1 service must be Tier 1 or have a fallback.

| Tier | Definition | Examples |
| --- | --- | --- |
| **Tier 1: Mission critical** | Outage stops revenue, breaks contractual SLAs, harms safety or compliance, or affects all customers | Checkout and payments, authentication, core transaction APIs, production order processing, regulatory reporting deadlines |
| **Tier 2: Business critical** | Outage degrades important functions or a subset of customers; workarounds exist for hours | Search, notifications, reporting dashboards, partner integrations, internal tools used daily by operations |
| **Tier 3: Standard** | Outage is an inconvenience; can wait until the next business day | Internal admin tools, batch analytics, experimental features, documentation sites |

### Requirements by tier

| Requirement | Tier 1 | Tier 2 | Tier 3 |
| --- | --- | --- | --- |
| Availability SLO | 99.95% to 99.99% | 99.9% | 99.5% or best effort |
| Latency SLO | Defined p95 and p99 per critical endpoint | Defined p95 | Optional |
| RPO / RTO | Minutes / under 1 hour | Under 1 hour / under 4 hours | 24 hours / 24 to 72 hours |
| Redundancy | Multi-zone required; multi-region or warm standby when RTO demands | Multi-zone | Single zone acceptable |
| Data backup | Continuous (PITR) with cross-region copies; quarterly restore tests | Daily plus PITR where available; semi-annual restore tests | Daily; annual restore test |
| DR testing | Failover drill at least twice a year | Annual | Documented procedure |
| On-call | 24x7 paging with escalation, response in 15 minutes | Business hours paging plus best-effort off-hours, or 24x7 for customer-facing | Business hours tickets |
| Monitoring | Full RED/USE, SLO burn-rate alerts, synthetic probes, tracing | RED, SLO alerts, tracing | Basic health and error alerts |
| Change control | Progressive delivery (canary) with automated rollback; change freeze windows honoured; two approvals for risky changes | Rolling or blue-green with health checks; one approval | Standard pipeline |
| Testing | Unit, integration, contract, E2E, load tests each release, chaos experiments | Unit, integration, contract, periodic load tests | Unit and integration |
| Security | Threat model, ASVS L2 to L3, annual pentest | Threat model, ASVS L2 | ASVS L1 to L2 |
| Dependencies | Tier 1 dependencies or graceful degradation with fallbacks | Fallbacks for Tier 1 callers | No constraint |
| Capacity headroom | At least 2x expected peak, load-tested | 1.5x expected peak | Autoscaling defaults |
| Documentation | Runbook per alert, architecture doc, ADRs, DR plan | Runbook, ADRs | README and basic runbook |
| Postmortems | Every incident and near miss | Every customer-impacting incident | Major incidents only |

## Classic 3-tier and n-tier architecture

| Tier (layer) | Responsibility | Typical technology | Rules |
| --- | --- | --- | --- |
| Presentation | UI, rendering, client-side validation for UX | Web (React, Next.js), mobile, CDN | No business rules or direct DB access; talk to the API only |
| Application (logic) | Business rules, workflows, authorization, orchestration | API services, workers | Stateless; horizontally scalable; owns validation and authorization |
| Data | Persistence, integrity, search, caching | Relational DB, NoSQL, object storage, cache | Accessed only through the application tier; constraints enforce integrity |

Extensions for n-tier systems: an edge tier (CDN, WAF, API gateway), an integration tier (queues, event bus), and an analytics tier (warehouse, fed by events or CDC, never querying OLTP directly). Each tier sits in its own network segment with only the required flows allowed (web tier to app tier to data tier).

## Design process

1. **Requirements**: functional (use cases, APIs) and non-functional (tier, SLOs, scale, data volume, latency, consistency, security, compliance, cost budget).
2. **Estimate** (back of the envelope):
   - Traffic: daily active users times actions per user divided by 86,400 gives average RPS; peak is typically 2x to 10x average.
   - Storage: records per day times record size times retention; add indexes (roughly 1.5x to 2x) and replication.
   - Bandwidth: RPS times payload size.
   - Use powers-of-ten latency numbers: memory read ~100 ns, SSD read ~100 us, same-zone network round trip ~0.5 ms, cross-region round trip 50 to 150 ms.
3. **High-level design**: components, data flow, APIs, data model, sync vs async interactions.
4. **Deep dive** into the hardest parts: data partitioning, consistency, hot spots, failure modes.
5. **Failure analysis**: for each component, what happens if it is slow, down, or returns bad data? What is the blast radius?
6. **Trade-offs and alternatives** recorded in ADRs.
7. **Operational plan**: observability, deployment, scaling, DR, cost.

## Scalability principles

- **Stateless application tier**: session state in a shared store or tokens; any instance can serve any request; scale horizontally.
- **Scale reads** with caching (in-process, Redis, CDN), read replicas and precomputed read models.
- **Scale writes** with partitioning/sharding by a high-cardinality key (tenant, user, order ID), batching, and asynchronous processing via queues.
- **Avoid hot spots**: no monotonically increasing partition keys for distributed stores; spread hot tenants.
- **Asynchronous by default** for work the user does not need to wait for (emails, reports, exports, enrichment).
- **Backpressure** and load shedding to stay up under overload.
- **Rate limiting** per client and per tenant (token bucket or sliding window) at the gateway and in services.
- **CDN and edge caching** for static assets and cacheable API responses.
- **Pagination and limits** on every list and query.

## Availability and consistency

- CAP: during a network partition choose consistency or availability per operation. PACELC: even without partitions, trade latency against consistency.
- Strong consistency where correctness demands it (balances, inventory reservations, unique usernames); eventual consistency elsewhere (feeds, analytics, notifications, search indexes).
- Remove single points of failure: redundant instances across zones, managed databases with HA, multiple NAT/gateways, DNS with health checks.
- Degrade gracefully: define what the product does without each dependency.
- Calculate composite availability: services in series multiply (99.9% x 99.9% = 99.8%); redundancy in parallel improves it.

## Capacity planning

- Model expected growth for 12 to 18 months; review quarterly.
- Load-test to find the per-instance capacity and the system's breaking point; set autoscaling targets below the knee of the latency curve.
- Track saturation signals (CPU, memory, connections, queue depth, DB IOPS) against limits and cloud quotas.
- Plan for peak events (sales, month-end, tax deadlines) with pre-scaling.

## Design review template

```markdown
# Design: <system>
- Tier: 1 | 2 | 3 (justification)
- Owners:
## Requirements (functional, non-functional, SLOs, scale estimates)
## Architecture (diagram: C4 context and container levels)
## Data model and storage choices
## APIs and events
## Scaling strategy
## Failure modes and mitigations (per component)
## Security and privacy (threat model summary, data classification)
## Observability (SLIs, dashboards, alerts)
## Deployment and rollback
## DR (RPO, RTO, strategy, test plan)
## Cost estimate
## Alternatives considered and ADR links
## Open questions
```

## Review checklist

- [ ] Tier assigned and requirements for that tier met or exceptions approved.
- [ ] Load and storage estimated; capacity headroom matches tier.
- [ ] Stateless app tier; data tier accessed only through services.
- [ ] Single points of failure removed; failure modes analysed with mitigations.
- [ ] Consistency model chosen per operation; caching and invalidation defined.
- [ ] Rate limits, pagination, timeouts and backpressure in place.
- [ ] DR, observability and cost covered in the design.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Everything is Tier 1." | Then nothing is. Tiers focus scarce effort where outages hurt most. |
| "We will design for scale later." | Statelessness, partition keys and async boundaries are cheap now and expensive later. Over-engineering is not required; sensible defaults are. |
| "Our cloud provider handles availability." | Providers offer zones and building blocks; you must use them correctly. |
| "Estimates are guesses, so skip them." | Order-of-magnitude estimates prevent order-of-magnitude mistakes. |
