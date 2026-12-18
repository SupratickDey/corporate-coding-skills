---
name: ccs-monitoring-alerting
description: Monitoring standard - what to monitor per component, symptom-based alerts, SLO burn rates, dashboards, on-call runbooks. Use when adding alerts or dashboards.
---

# Monitoring and Alerting

Monitoring tells us the system is healthy before users tell us it is not. Alerts must be few, actionable and owned. This skill lists what to watch per component and gives a starting alert catalog; `ccs-observability` covers instrumentation (metrics, traces) and SLO design, and `ccs-logging` covers logs. The full alert catalog with example rules is in `references/alert-catalog.md`.

## When to use

- A new service, job, pipeline or infrastructure component goes to production.
- Adding, tuning or deleting alerts; reviewing on-call noise.
- Building or reviewing dashboards.
- After an incident where detection was slow or noisy.

## Principles

1. **Alert on symptoms users feel** (errors, latency, freshness, availability), and use cause metrics (CPU, disk, lag) on dashboards and for early-warning tickets.
2. **Every page is actionable, urgent, owned, and has a runbook.** If no one needs to act now, it is a ticket or a dashboard panel, not a page.
3. **SLO-based alerting** for user-facing services: multi-window, multi-burn-rate alerts on the error budget.
4. **Severity drives routing**: page (24x7 for Tier 1, see `ccs-system-design`), ticket (next business day), info (dashboard only).
5. **Monitoring is code**: alert rules, dashboards and synthetic checks live in the repository and deploy through the pipeline.
6. **Test alerts**: every new alert is fired at least once in staging (or with a test rule) to verify routing and runbook links. Unit-test Prometheus rules with `promtool test rules` in CI, and run `promtool check rules` on every rule file.
7. **Monitor the monitoring**: scrape targets, rule evaluation and notification delivery are themselves alerted on (watchdog alert, below).

## What to monitor, by component

| Component | Signals |
| --- | --- |
| HTTP and gRPC services | Request rate, error ratio (5xx, gRPC `UNAVAILABLE`/`INTERNAL`), latency p50/p95/p99 by route, saturation (in-flight requests, thread/worker pool usage), SLO burn rate |
| Workers and consumers | Processing rate, failure rate, processing duration, consumer lag or queue depth, oldest message age, DLQ depth, redelivery count |
| Batch and scheduled jobs | Last successful run timestamp, duration vs normal, records processed vs expected, failures; missed schedules |
| Data pipelines | Freshness per dataset, row counts vs expected range, data quality test failures, schema drift, cost per run |
| Relational databases | Connections used vs max, query latency, slow queries, lock waits and deadlocks, replication lag, CPU, memory, disk usage and growth, IOPS, transaction ID wraparound (PostgreSQL), backup success and age |
| Caches | Hit ratio, evictions, memory usage, latency, connection errors |
| Message brokers | Broker health, partition under-replication, disk, publish errors, consumer group lag |
| Kubernetes | Pod restarts and crash loops, OOMKilled events, pending pods, node pressure, HPA at max replicas, PVC usage, deployment rollout failures |
| VMs and hosts | CPU, memory, disk space and inodes, disk I/O, network errors, clock drift |
| Frontend | Core Web Vitals from real users (LCP, INP, CLS), JavaScript error rate, failed API calls, page load by region |
| External dependencies | Latency and error rate per dependency, circuit breaker state, quota usage |
| Certificates and secrets | Days until TLS certificate expiry, secret and key rotation age |
| LLM features | Tokens and cost per feature and tenant, latency, error and rate-limit responses, output validation failure rate, eval or feedback score trend |
| Security | Authentication failure spikes, authorization denials, WAF blocks, unusual data export volume, privileged actions |
| Cost | Daily spend per project and service vs budget, anomalies |

## Synthetic and real-user monitoring

- **Synthetic checks** (uptime checks, scripted journeys with Playwright or k6 browser) from multiple regions for critical user journeys: login, search, checkout, API health of public endpoints. Run every 1 to 5 minutes; alert after consecutive failures from more than one location.
- **Real-user monitoring** for frontends: Core Web Vitals, errors and slow API calls by page, browser, device and region.
- Status page fed from the same SLO data for customer-facing communication.

## Dashboards

One overview dashboard per service (see `ccs-observability` for layout), plus:
- A team dashboard listing all owned services with SLO status.
- Dependency dashboards for shared infrastructure (databases, brokers, clusters).
- Deploy markers and incident annotations on every time-series panel.
Dashboards use consistent units, time ranges, and naming (`<Team> / <service> / <purpose>`), and are stored as code.

## Alert design

Each alert definition contains:

| Field | Requirement |
| --- | --- |
| Name | `PascalCase` symptom: `CheckoutErrorBudgetBurnFast` |
| Expression | Uses rates over windows, not instantaneous values; avoids flapping (`for:` duration) |
| Severity | `page`, `ticket` or `info` |
| Owner | Team label used for routing |
| Summary and description | Plain language: what is wrong, impact, current value; no emojis or decorative symbols |
| Runbook URL | Link to the section of the runbook for this alert |
| Dashboard URL | Link to the relevant panel |

Thresholds come from SLOs and measured baselines, not guesses. Prefer ratios and percentiles over absolute counts that scale with traffic.

## Starter alert catalog (summary)

| Alert | Condition (indicative) | Severity |
| --- | --- | --- |
| Error budget burn fast | Burn rate over 14.4 for 1 h and 5 min windows | page |
| Error budget burn slow | Burn rate over 6 for 6 h and 30 min windows | page (Tier 1) or ticket |
| Error budget burn gradual | Burn rate over 1 for 3 d and 6 h windows | ticket |
| Latency SLO burn | Share of slow requests burning budget, same windows | page or ticket |
| Synthetic journey failing | 2 consecutive failures from 2 or more regions | page |
| Consumer lag growing | Oldest message age over the processing SLO for 10 min | page (Tier 1) or ticket |
| DLQ not empty | DLQ depth above 0 for 15 min on critical flows | ticket |
| Job missed or failed | No successful run within schedule plus tolerance | ticket (page if Tier 1 deadline) |
| Data freshness breach | Dataset older than its freshness SLA | ticket or page per tier |
| Pod crash looping | Restarts over 3 in 15 min | ticket (page if availability affected) |
| OOMKilled | Any OOM kill in production | ticket |
| Disk filling | Predicted full within 24 h (linear prediction) | ticket; page if within 4 h |
| Database connections saturated | Over 85% of max for 10 min | ticket; page if errors follow |
| Replication lag | Above the RPO or read-consistency tolerance | page for Tier 1 |
| Certificate expiry | Under 21 days ticket, under 7 days page | ticket or page |
| Backup missing | No successful backup in 26 h | ticket |
| Cost anomaly | Daily spend over 150% of the trailing average | ticket |
| LLM spend over budget | Projected monthly spend over budget | ticket |
| Auth failure spike | Failures over 5x baseline for 10 min | ticket to security; page if ongoing attack |
| Telemetry missing | `absent()` or `up == 0` for a Tier 1 target for 5 min | page (a silent target hides every other alert) |
| Alerting pipeline dead | Always-firing watchdog alert stops arriving at an external dead man's switch within 10 min | page via a separate channel |

Full rules and runbook prompts are in `references/alert-catalog.md`.

## On-call and alert hygiene

- Route by team and severity; escalate if not acknowledged within the response target (15 minutes for Tier 1 pages).
- Every page gets a quick review: was it actionable, was the runbook useful, should the alert change?
- Monthly alert review: delete or downgrade alerts that fired without action; fix flapping alerts; track pages per on-call shift (target: fewer than two per shift outside incidents).
- Group related alerts per service and severity (Alertmanager `group_by`), and use inhibition so a node, cluster or dependency outage suppresses the symptom alerts it causes.
- Silence alerts during planned maintenance with an expiry and a reason.
- Postmortem action items include detection improvements (see `ccs-documentation`).

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Alert on CPU over 80% to be safe." | High CPU without user impact is normal under load. Alert on SLO burn; show CPU on dashboards. |
| "More alerts means better coverage." | Alert fatigue means real pages get ignored. Few, actionable, owned alerts. |
| "We will write the runbook after the first incident." | The first incident is when the on-call engineer needs it. Link a runbook before enabling the page. |
| "No alert fired, so the service is fine." | A dead scraper or broken routing also fires nothing. Alert on missing data and keep a watchdog. |
| "Synthetic checks are redundant with metrics." | Metrics cannot see a broken login page that returns 200. Check critical journeys end to end. |

## Verification checklist

- [ ] Component signals from the table are collected and on the service dashboard.
- [ ] SLO burn-rate alerts exist for user-facing services; job, freshness and lag alerts for async work.
- [ ] Every alert has severity, owner, plain-language summary, runbook and dashboard links.
- [ ] Synthetic checks cover critical journeys; RUM enabled for frontends.
- [ ] Alerts, dashboards and checks are defined as code and were test-fired.
- [ ] Alert review cadence and on-call escalation are configured.
