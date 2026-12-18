---
name: ccs-observability
description: Observability standard - OpenTelemetry tracing and metrics, RED and USE, cardinality, SLOs, correlation. Use when instrumenting services.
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

Standardize on **OpenTelemetry** for instrumentation so backends can change without code changes. Use semantic conventions for attribute names (`http.request.method`, `http.response.status_code`, `db.system.name`, `server.address`); HTTP and database conventions are stable, GenAI conventions are still in development, so pin the semconv version and do not hand-invent names that exist.

Configure SDKs through environment variables, not code: `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES=service.version=1.14.2,deployment.environment.name=prod`, `OTEL_EXPORTER_OTLP_ENDPOINT` (a Collector), `OTEL_TRACES_SAMPLER=parentbased_traceidratio`, `OTEL_TRACES_SAMPLER_ARG=0.1`. Run an OpenTelemetry Collector per cluster or host with `memory_limiter` first and `batch` last in each pipeline, so apps never talk to the backend directly and a backend outage cannot exhaust app memory.

## Logging

Full rules (levels, wording, redaction, audit logs, per-language setup) are in `ccs-logging`. The essentials for instrumentation:

- JSON, one event per line, to stdout/stderr; never write log files inside containers.
- Required fields: `timestamp` (RFC 3339 UTC), `level`, `message`, `service`, `version`, `environment`, `trace_id`, `span_id`, and a request or job ID. They mirror the OpenTelemetry resource attributes `service.name`, `service.version` and `deployment.environment.name`; map them once in the logger setup.
- The message is a constant event name; variable data goes in fields:

```json
{"timestamp":"2026-12-11T08:15:30.120Z","level":"ERROR","message":"payment capture failed","service":"billing","version":"1.14.2","environment":"prod","trace_id":"4bf92f35...","order_id":"ord_01HZX","provider":"stripe","error":"card_declined","duration_ms":812}
```

- Log once per error at the handling boundary; never log secrets or unmasked personal data; sample high-volume success logs if cost requires, never errors.

## Metrics

### What to measure
- **RED** for every request-driven service: Rate (requests/s), Errors (failed requests/s or ratio), Duration (latency histogram).
- **USE** for every resource: Utilization, Saturation (queue depth, thread pool backlog), Errors.
- **Business metrics**: orders placed, payments captured, documents processed, LLM tokens consumed and cost.
- **Pipelines and jobs**: last success timestamp, records processed, lag, duration, failure count.

### Naming and types
- Prometheus style: `snake_case`, unit suffix, `_total` for counters: `http_server_request_duration_seconds`, `orders_placed_total`, `queue_depth`, `llm_tokens_total`.
- Counters for things that only increase; gauges for current values; histograms for latency and sizes. Put an explicit bucket boundary exactly at each SLO threshold (OpenTelemetry's default HTTP duration buckets jump from 0.25 s to 0.5 s, so a 400 ms SLO needs a custom boundary), or use exponential (native) histograms where the backend supports them.
- Base units: seconds and bytes.
- Attach trace exemplars to latency histograms where the backend supports them, so a slow bucket links to a trace.

### Cardinality
- Labels must have bounded values: `method`, `route` (templated `/orders/{id}`, never the raw path), `status_class`, `region`.
- Never use user IDs, emails, order IDs, full URLs, error messages or timestamps as labels. Put those in logs or trace attributes.
- Review the number of series a new metric creates (product of label cardinalities). Set a per-metric series budget (for example 1,000 per service) and require review to exceed it.

## Tracing

- Auto-instrument HTTP servers and clients, gRPC, database drivers and message clients with OpenTelemetry instrumentation libraries.
- Add manual spans for significant internal operations (external API calls, heavy computation, LLM calls) with useful attributes (`order.id`, and OpenTelemetry GenAI conventions such as `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`).
- Propagate W3C Trace Context (`traceparent`) across every hop, including message queues (inject into message attributes).
- Record exceptions on spans and set span status to error.
- Sampling: either head-based (parent-based ratio, for example 10%), or, where all errors and slow traces must be kept, export 100% from SDKs to an OpenTelemetry Collector running tail-based sampling (keep errors and slow traces, sample the rest). Traces dropped by a head sampler never reach a tail sampler. Tail sampling needs every span of a trace on one Collector: put a load-balancing exporter keyed on trace ID in front of the sampling tier.
- Span attributes are telemetry too: no secrets, tokens, raw SQL parameters, request bodies or unmasked personal data (see `ccs-logging`). Set `db.query.text` only in sanitized form.
- Put `trace_id` in every log line to jump between logs and traces.

## SLIs, SLOs and error budgets

1. Pick SLIs that reflect user experience: availability (good requests / valid requests), latency (requests faster than threshold / valid requests), freshness for data pipelines (data younger than N minutes), correctness for critical computations.
2. Set SLOs per service with the product owner, for example: 99.9% of `POST /checkout` requests succeed over 28 days; 95% complete under 400 ms.
3. Error budget = 1 - SLO, over a rolling window (28 days is the default here; the burn-rate thresholds below come from the Google SRE Workbook's 30-day table and consume about 2.1%, 5.4% and 10.7% of a 28-day budget). When the budget is exhausted, prioritize reliability work over features until it recovers.
4. Document SLOs in the service README with the measurement query.

## Alerting

- **Alert on symptoms, not causes**: page on SLO burn rate, not on CPU at 80%.
- Use multi-window, multi-burn-rate alerts: for example, page when about 2% of the budget burns in 1 hour (burn rate 14.4) or 5% in 6 hours (burn rate 6); ticket when 10% burns in 3 days (burn rate 1). Burn rate = observed error ratio / (1 - SLO). Pair each long window with a short window of one twelfth its length so alerts stop soon after errors stop.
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
- `/readyz` (readiness): the instance can serve traffic (config loaded, critical dependencies reachable, warm-up done). Failing it removes the instance from load balancing. Do not fail readiness on a shared dependency that every replica shares and cannot fix by being removed; that turns a partial outage into a total one. Degrade instead and report it in metrics.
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
