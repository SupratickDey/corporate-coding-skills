---
name: ccs-cloud-architecture
description: AWS, GCP and Azure architecture per Well-Architected - landing zones, IAM, networking, DR, cost. Use when designing or reviewing cloud infrastructure.
---

# Cloud Architecture

Design for failure, least privilege and cost from the first diagram. The three major clouds publish Well-Architected frameworks built on the same five core pillars (operational excellence, security, reliability, performance, cost); AWS and Google Cloud add sustainability as a sixth pillar, and Azure keeps five. This skill condenses them into rules.

## When to use

- New system or major component on GCP, AWS or Azure.
- Architecture reviews, DR planning, cost reviews.
- Choosing compute, storage, messaging or database services.

Implement everything as code (see `ccs-terraform`).

## Pillars and rules

### 1. Operational excellence
- Everything as code: infrastructure, policies, dashboards, alerts.
- Small, frequent, reversible changes through pipelines (see `ccs-ci-cd`).
- Runbooks and on-call for every production service (see `ccs-documentation`, `ccs-observability`).

### 2. Security
- **Organisation structure**: separate accounts/projects/subscriptions per environment (and per workload for larger estates) under an organisation with guardrail policies (GCP Organization Policies, AWS SCPs, Azure Policy).
- **Identity**: human access through SSO with MFA; no long-lived user keys; groups not individuals in IAM bindings; just-in-time elevation for admin.
- **Workload identity**: service accounts or roles per workload with least privilege; no shared service accounts; no service account keys where workload identity federation works.
- **Network**: private by default; databases and internal services without public IPs; private service access/PrivateLink/Private Endpoints for managed services; egress controls; WAF in front of public endpoints.
- **Backups and ransomware**: keep backup copies in a separate account/project with deletion protection or object lock, so a compromised production credential cannot delete them.
- **Data**: encryption at rest (provider default minimum, customer-managed keys for restricted data or client demand), TLS everywhere, bucket public access prevention, data residency per contract.
- **Detection**: audit logs enabled and retained (Cloud Audit Logs, CloudTrail, Azure Activity Log) and forwarded to the SIEM; security posture tools (Security Command Center, Security Hub/GuardDuty, Defender for Cloud).

### 3. Reliability
- Deploy across at least two zones for production; multi-region only where the RTO/RPO or latency demands it (it is expensive and complex).
- Define RPO (data loss tolerance) and RTO (downtime tolerance) per service with the business, then design backups and DR to meet them:

| Tier | Example RPO / RTO | Pattern |
| --- | --- | --- |
| Tier 1 critical | Minutes / under 1 hour | Multi-zone, cross-region replicas, warm standby or active-active |
| Tier 2 important | Under 1 hour / under 4 hours | Multi-zone, cross-region backups, pilot light |
| Tier 3 standard | 24 hours / 24 to 72 hours | Backups with restore runbook |

- Test restores and failovers on a schedule; an untested backup is not a backup.
- Timeouts, retries with backoff and jitter, circuit breakers and bulkheads on every remote call.
- Quotas and limits checked before launches; capacity headroom for peaks.
- Graceful degradation: decide what the system does when each dependency is down.

### 4. Performance efficiency
- Choose managed services sized from measurements; autoscale on meaningful signals.
- Put data close to compute and users; use CDNs and caches deliberately (see `ccs-performance`).

### 5. Cost optimization
- Every resource tagged/labelled: `owner`, `team`, `environment`, `cost-center`, `application`, `data-classification`.
- Budgets and alerts per project/account; monthly cost reviews per team.
- Right-size, autoscale, scale to zero for idle; committed use discounts or savings plans for steady baselines; spot/preemptible for fault-tolerant batch.
- Lifecycle policies for storage and logs; delete unattached disks, old snapshots and idle IPs.
- Watch egress and cross-region traffic.

### 6. Sustainability
- Prefer regions with lower carbon intensity when latency and residency allow; scale down idle resources; choose efficient instance types.

## Compute selection

| Option | Use when | Examples |
| --- | --- | --- |
| Serverless containers | Stateless HTTP/event services, spiky traffic, small teams | Cloud Run, Amazon ECS Express Mode on Fargate (App Runner is closed to new customers), Azure Container Apps |
| Functions | Small event handlers, glue code | Cloud Run functions (formerly Cloud Functions), Lambda, Azure Functions |
| Kubernetes | Many services, complex networking, platform team exists | GKE (Autopilot first), EKS, AKS |
| VMs | Legacy, licensing, special hardware or OS needs | Compute Engine, EC2, Azure VMs |
| Managed batch/data | Large data processing | Dataflow, Dataproc, BigQuery, EMR, Glue, Databricks, Synapse |

Default: serverless containers until a concrete requirement pushes you elsewhere.

## Managed services first

Prefer managed databases, queues, caches, identity and observability over self-hosting. Self-host only with an ADR showing why (cost at scale, features, portability, compliance) and who will operate it.

## Messaging and integration

- Queues (Pub/Sub, SQS, Service Bus) for decoupling and load levelling; topics for fan-out; streams (Kafka/MSK/Confluent, Kinesis, Event Hubs) for ordered high-volume event logs.
- Dead-letter queues with alerts; idempotent consumers (see `ccs-messaging-queues`).
- Workflow engines (Workflows, Step Functions, Logic Apps, Temporal) for multi-step processes with retries and compensation.

## Multi-cloud and portability

- Do not pursue multi-cloud by default; it multiplies cost and complexity. Use it when contracts, regulations or acquisitions require it.
- Keep portability where cheap: containers, Terraform, OpenTelemetry, standard protocols, Postgres-compatible databases, abstraction at the adapter layer in code.

## Architecture review checklist

- [ ] Environments separated by account/project; guardrail policies applied.
- [ ] SSO with MFA for humans; workload identity for services; least-privilege roles.
- [ ] Private networking for data stores; WAF and TLS for public endpoints.
- [ ] Encryption and key management meet data classification.
- [ ] Multi-zone production; RPO/RTO defined; backups and DR tested.
- [ ] Timeouts, retries, circuit breakers, graceful degradation designed.
- [ ] Observability, alerts and runbooks in place.
- [ ] Tags, budgets and cost alerts configured; cost estimate documented.
- [ ] Everything defined in code and deployed through a pipeline.

## Example

A Tier 2 order service on GCP: Cloud Run (regional, so multi-zone) behind a load balancer with Cloud Armor; Cloud SQL for PostgreSQL on a private IP with cross-region backups in a separate project; secrets from Secret Manager through the service's own service account; labels `owner`, `team`, `environment`, `cost-center`, `application` and `data-classification`; a budget alert; everything in Terraform deployed by the pipeline. The ADR records RPO under 1 hour, RTO under 4 hours and the date of the last restore test.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "One project for dev and prod is simpler." | One mistake in dev then hits prod data and permissions. Separate them. |
| "We gave the service Editor role to unblock it." | Broad roles turn any compromise into a full breach. Grant the specific permissions and track them. |
| "Backups are enabled, so DR is covered." | Until you restore one, you do not know. Test restores and measure RTO. |
| "We will tag resources later." | Untagged spend is unowned spend. Enforce tags in policy and Terraform. |
