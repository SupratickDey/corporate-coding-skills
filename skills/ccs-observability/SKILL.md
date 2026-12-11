---
name: ccs-observability
description: Observability standard - structured JSON logging with levels and correlation IDs, OpenTelemetry tracing and metrics, RED and USE methods, metric naming and cardinality rules, SLIs, SLOs and error budgets, actionable alerting, dashboards, health checks and runbooks. Use when adding logs, metrics, traces, alerts or dashboards, instrumenting a new service or endpoint, or preparing a service for production.
---

# Observability

If you cannot see it, you cannot operate it. Every production service must answer three questions quickly: Is it healthy? What is broken? Why? This skill covers instrumentation and SLO design; detailed rules live in `ccs-logging` (log statements and audit logs), `ccs-monitoring-alerting` (what to watch and alert on) and `ccs-profiling` (CPU and memory).

## When to use

- Building a new service, job, pipeline or endpoint.
- Adding logging, metrics, tracing, dashboards or alerts.
- Preparing a production readiness review.
- After an incident where diagnosis was slow.

## The three signals

| Signal | Answers | Tooling (vendor-neutral first) |
| --- | --- | --- |
| Logs | What happened in this specific event? | Structured JSON to stdout, collected by the platform (Cloud Logging, CloudWatch, Loki, Elastic) |
| Metrics | How is the system behaving in aggregate? | OpenTelemetry metrics or Prometheus client, exported to Prometheus, Cloud Monitoring, Datadog |
| Traces | Where did time go across services for one request? | OpenTelemetry SDK, exported via OTLP to Cloud Trace, Tempo, Jaeger, X-Ray, Datadog |

Standardize on **OpenTelemetry** for instrumentation so backends can change without code changes. Use semantic conventions for attribute names (`http.request.method`, `http.response.status_code`, `db.system`, `server.address`).

## Logging

### Format
- JSON, one event per line, to stdout/stderr. Never write log files inside containers.
- Required fields: `timestamp` (RFC 3339 UTC), `level`, `message`, `service`, `version`, `environment`, `trace_id`, `span_id`, and a request or job ID.
- Message is a constant, human-readable event name; variable data goes in fields:

```json
{"timestamp":"2026-12-11T08:15:30.120Z","level":"ERROR","message":"payment capture failed","service":"billing","version":"1.14.2","environment":"prod","trace_id":"4bf92f35...","order_id":"ord_01HZX","provider":"stripe","error":"card_declined","duration_ms":812}
```

### Levels

| Level | Use for | Example |
| --- | --- | --- |
| `ERROR` | A request or job failed and needs attention | Payment capture failed after retries |
| `WARN` | Unexpected but handled; may need attention if frequent | Retrying upstream after timeout; deprecated API used |
| `INFO` | Significant business or lifecycle events | Service started, order placed, batch completed with counts |
| `DEBUG` | Diagnostic detail, off in production by default | Parsed config, cache decisions |

### Rules
- Log once per error, at the boundary that handles it, with the full error chain and context identifiers.
- No secrets, tokens, passwords, full card numbers, or unmasked personal data. Use redaction middleware (see `ccs-secure-coding`).
- No logging inside tight loops; aggregate counts instead.
- Log the start and end of batch jobs with counts (read, written, skipped, failed) and duration.
- Use the language's structured logger: Python `structlog` or stdlib `logging` with a JSON formatter, Go `log/slog`, Node `pino`, Java SLF4J with Logback JSON encoder, .NET `ILogger` with JSON console formatter, Rust `tracing`.
- Sample high-volume success logs if cost requires; never sample errors.

## Metrics

### What to measure
- **RED** for every request-driven service: Rate (requests/s), Errors (failed requests/s or ratio), Duration (latency histogram).
- **USE** for every resource: Utilization, Saturation (queue depth, thread pool backlog), Errors.
- **Business metrics**: orders placed, payments captured, documents processed, LLM tokens consumed and cost.
- **Pipelines and jobs**: last success timestamp, records processed, lag, duration, failure count.

### Naming and types
- Prometheus style: `snake_case`, unit suffix, `_total` for counters: `http_server_request_duration_seconds`, `orders_placed_total`, `queue_depth`, `llm_tokens_total`.
- Counters for things that only increase; gauges for current values; histograms for latency and sizes (choose buckets that cover your SLO threshold).
- Base units: seconds and bytes.

### Cardinality
- Labels must have bounded values: `method`, `route` (templated `/orders/{id}`, never the raw path), `status_class`, `region`.
- Never use user IDs, emails, order IDs, full URLs, error messages or timestamps as labels. Put those in logs or trace attributes.
- Review the number of series a new metric creates (product of label cardinalities).

## Tracing

- Auto-instrument HTTP servers and clients, gRPC, database drivers and message clients with OpenTelemetry instrumentation libraries.
- Add manual spans for significant internal operations (external API calls, heavy computation, LLM calls) with useful attributes (`order.id`, and OpenTelemetry GenAI conventions such as `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`).
- Propagate W3C Trace Context (`traceparent`) across every hop, including message queues (inject into message attributes).
- Record exceptions on spans and set span status to error.
- Sampling: either head-based (parent-based ratio, for example 10%), or, where all errors and slow traces must be kept, export 100% from SDKs to an OpenTelemetry Collector running tail-based sampling (keep errors and slow traces, sample the rest). Traces dropped by a head sampler never reach a tail sampler.
- Put `trace_id` in every log line to jump between logs and traces.

## SLIs, SLOs and error budgets

1. Pick SLIs that reflect user experience: availability (good requests / valid requests), latency (requests faster than threshold / valid requests), freshness for data pipelines (data younger than N minutes), correctness for critical computations.
2. Set SLOs per service with the product owner, for example: 99.9% of `POST /checkout` requests succeed over 28 days; 95% complete under 400 ms.
3. Error budget = 1 - SLO. When the budget is exhausted, prioritize reliability work over features until it recovers.
4. Document SLOs in the service README with the measurement query.

## Alerting

- **Alert on symptoms, not causes**: page on SLO burn rate, not on CPU at 80%.
- Use multi-window, multi-burn-rate alerts: for example, page when 2% of the 30-day budget burns in 1 hour (burn rate 14.4) or 5% in 6 hours (burn rate 6); ticket when 10% burns in 3 days (burn rate 1). Pair each long window with a short window of one twelfth its length so alerts stop soon after errors stop.
- Every alert is **actionable**, has an **owner**, a **severity**, and a **runbook link**. If nobody needs to act, it is not an alert; make it a dashboard.
- Page only for user-impacting issues that need action now. Everything else becomes a ticket.
- Review noisy alerts monthly; delete or tune alerts that fired without action.

Alert template:

```yaml
alert: CheckoutAvailabilityBurnRateFast
expr: |
  (sum(rate(http_server_requests_total{route="/checkout",status_class="5xx"}[1h]))
   / sum(rate(http_server_requests_total{route="/checkout"}[1h]))) > (14.4 * 0.001)
  and
  (sum(rate(http_server_requests_total{route="/checkout",status_class="5xx"}[5m]))
   / sum(rate(http_server_requests_total{route="/checkout"}[5m]))) > (14.4 * 0.001)
for: 2m
labels: { severity: page, team: payments }
annotations:
  summary: "Checkout is burning its error budget 14x faster than allowed"
  runbook: "https://runbooks.example.com/payments/checkout-availability"
```

## Dashboards

Each service has one overview dashboard, top to bottom:
1. SLO status and error budget remaining.
2. RED: traffic, error ratio, latency p50/p95/p99, by route.
3. Saturation: CPU, memory, connection pools, queue depth, consumer lag.
4. Dependencies: latency and errors of downstream calls.
5. Business metrics.
6. Deploy markers.

Dashboards are stored as code (Grafana JSON or Terraform) in the repo.

## Health checks

- `/livez` (liveness): the process is running and not deadlocked. No dependency checks; failing it restarts the pod.
- `/readyz` (readiness): the instance can serve traffic (config loaded, critical dependencies reachable, warm-up done). Failing it removes the instance from load balancing.
- `/startupz` for slow-starting apps.
- Keep checks cheap and unauthenticated but not publicly exposed with internal detail.

## Production readiness checklist

- [ ] Structured logs with trace correlation and redaction.
- [ ] RED metrics per route and USE metrics per resource; business metrics for core flows.
- [ ] Distributed tracing with context propagation through queues.
- [ ] SLOs defined and documented; burn-rate alerts with runbooks.
- [ ] Overview dashboard as code.
- [ ] Liveness and readiness probes.
- [ ] Runbook covers common failures, dependencies, scaling and rollback (see `ccs-documentation`).

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "We will add monitoring after launch." | The first incident will happen at launch. Instrument before go-live. |
| "Log everything, just in case." | Noise hides signal and costs money. Log meaningful events with context. |
| "Alert on CPU so we catch problems early." | Cause-based alerts page people for non-problems and miss real ones. Alert on user impact. |
| "Adding user_id as a metric label helps debugging." | It explodes cardinality and the metrics bill. Use traces and logs for per-user detail. |
