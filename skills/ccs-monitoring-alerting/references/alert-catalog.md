# Alert Catalog with Example Rules

Prometheus-style rules are shown; translate to Cloud Monitoring, CloudWatch, Azure Monitor, Datadog or Grafana alerting as needed. Thresholds are starting points: tune them to your SLOs and baselines.

## SLO burn-rate alerts (99.9% availability SLO)

```yaml
groups:
  - name: checkout-slo
    rules:
      - record: job:http_errors:ratio_rate5m
        expr: sum(rate(http_server_requests_total{route="/checkout",status_class="5xx"}[5m]))
              / sum(rate(http_server_requests_total{route="/checkout"}[5m]))
      - record: job:http_errors:ratio_rate1h
        expr: sum(rate(http_server_requests_total{route="/checkout",status_class="5xx"}[1h]))
              / sum(rate(http_server_requests_total{route="/checkout"}[1h]))
      - record: job:http_errors:ratio_rate30m
        expr: sum(rate(http_server_requests_total{route="/checkout",status_class="5xx"}[30m]))
              / sum(rate(http_server_requests_total{route="/checkout"}[30m]))
      - record: job:http_errors:ratio_rate3d
        expr: sum(rate(http_server_requests_total{route="/checkout",status_class="5xx"}[3d]))
              / sum(rate(http_server_requests_total{route="/checkout"}[3d]))
      - record: job:http_errors:ratio_rate6h
        expr: sum(rate(http_server_requests_total{route="/checkout",status_class="5xx"}[6h]))
              / sum(rate(http_server_requests_total{route="/checkout"}[6h]))

      - alert: CheckoutErrorBudgetBurnFast
        expr: job:http_errors:ratio_rate1h > (14.4 * 0.001) and job:http_errors:ratio_rate5m > (14.4 * 0.001)
        labels: { severity: page, team: payments }
        annotations:
          summary: "Checkout errors are consuming the error budget 14 times faster than allowed"
          description: "Current 1h error ratio: {{ $value | humanizePercentage }}. Users are failing to check out."
          runbook_url: "https://runbooks.example.com/payments/checkout#error-budget-burn"

      - alert: CheckoutErrorBudgetBurnSlow
        expr: job:http_errors:ratio_rate6h > (6 * 0.001) and job:http_errors:ratio_rate30m > (6 * 0.001)
        labels: { severity: ticket, team: payments }
        annotations:
          summary: "Checkout errors are consuming the error budget 6 times faster than allowed"
          runbook_url: "https://runbooks.example.com/payments/checkout#error-budget-burn"

      - alert: CheckoutErrorBudgetBurnGradual   # burn rate 1 for 3 days: about 10% of a 28-day budget
        expr: job:http_errors:ratio_rate3d > (1 * 0.001) and job:http_errors:ratio_rate6h > (1 * 0.001)
        labels: { severity: ticket, team: payments }
        annotations:
          summary: "Checkout errors are slowly consuming the error budget"
          runbook_url: "https://runbooks.example.com/payments/checkout#error-budget-burn"
```

Use the same pattern (long and short window, threshold = burn rate x error budget) for any other SLO; the short window is one twelfth of the long one.

Runbook prompts: recent deploys (roll back first if correlated), dependency dashboards, error logs by `error.type`, traces of failed requests.

## Latency SLO (95% of requests under 400 ms)

```yaml
- alert: CheckoutLatencyBudgetBurnFast
  expr: |
    (1 - (sum(rate(http_server_request_duration_seconds_bucket{route="/checkout",le="0.4"}[1h]))
          / sum(rate(http_server_request_duration_seconds_count{route="/checkout"}[1h])))) > (14.4 * 0.05)
    and
    (1 - (sum(rate(http_server_request_duration_seconds_bucket{route="/checkout",le="0.4"}[5m]))
          / sum(rate(http_server_request_duration_seconds_count{route="/checkout"}[5m])))) > (14.4 * 0.05)
  for: 2m
  labels: { severity: page, team: payments }
  annotations:
    summary: "Checkout is too slow for many users"
    runbook_url: "https://runbooks.example.com/payments/checkout#latency"
```

This rule requires a histogram bucket at exactly the SLO threshold. OpenTelemetry's default HTTP duration buckets jump from 0.25 s to 0.5 s, so configure a 0.4 s boundary (SDK View or client bucket settings) and confirm the `le="0.4"` series exists before relying on the alert.

## Meta-monitoring

```yaml
- alert: Watchdog                      # always firing; route to an external dead man's switch
  expr: vector(1)
  labels: { severity: none }
  annotations:
    summary: "Heartbeat proving rule evaluation and notification delivery work"

- alert: CriticalTargetDown
  expr: up{job="checkout",tier="1"} == 0 or absent(up{job="checkout",tier="1"})
  for: 5m
  labels: { severity: page, team: payments }
  annotations:
    summary: "Metrics for the checkout service are missing, so its alerts cannot fire"
    runbook_url: "https://runbooks.example.com/platform#target-down"
```

The external receiver pages when the heartbeat stops arriving; this catches a dead Prometheus, Alertmanager or notification path.

## Async processing

```yaml
- alert: InvoiceConsumerLagHigh
  expr: max(kafka_consumergroup_group_max_lag_seconds{group="notifications-invoice-mailer"}) > 600   # kafka-lag-exporter metric (project archived March 2024; pin the last release or use an exporter that reports time-based lag)
  for: 10m
  labels: { severity: ticket, team: notifications }
  annotations:
    summary: "Invoice emails are more than 10 minutes behind"
    runbook_url: "https://runbooks.example.com/notifications#consumer-lag"

- alert: DeadLetterQueueNotEmpty
  expr: max(queue_messages{queue=~".*\\.dlq"}) > 0
  for: 15m
  labels: { severity: ticket }
  annotations:
    summary: "Messages are waiting in dead-letter queue {{ $labels.queue }}"
    runbook_url: "https://runbooks.example.com/messaging#dlq-triage"
```

## Batch jobs and data freshness

```yaml
- alert: NightlyExportMissed
  expr: time() - max(job_last_success_timestamp_seconds{job_name="nightly-export"}) > 26 * 3600
  labels: { severity: ticket, team: data }
  annotations:
    summary: "Nightly export has not succeeded in over 26 hours"
    runbook_url: "https://runbooks.example.com/data/nightly-export"

- alert: DatasetFreshnessBreached
  expr: time() - max by (dataset) (dataset_last_updated_timestamp_seconds{tier="1"}) > 2 * 3600
  labels: { severity: page, team: data }
  annotations:
    summary: "Tier 1 dataset {{ $labels.dataset }} is older than its 2 hour freshness SLA"
    runbook_url: "https://runbooks.example.com/data/freshness"
```

## Kubernetes and infrastructure

```yaml
- alert: PodCrashLooping
  expr: increase(kube_pod_container_status_restarts_total[15m]) > 3
  labels: { severity: ticket }
  annotations:
    summary: "{{ $labels.namespace }}/{{ $labels.pod }} restarted more than 3 times in 15 minutes"

- alert: ContainerOOMKilled
  expr: increase(kube_pod_container_status_restarts_total[10m]) > 0
        and on (namespace, pod, container) kube_pod_container_status_last_terminated_reason{reason="OOMKilled"} == 1
  labels: { severity: ticket }
  annotations:
    summary: "{{ $labels.container }} in {{ $labels.namespace }}/{{ $labels.pod }} was killed for exceeding its memory limit"
    runbook_url: "https://runbooks.example.com/platform#oomkilled"

- alert: DiskWillFillIn24Hours
  expr: predict_linear(node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"}[6h], 24 * 3600) < 0
  for: 30m
  labels: { severity: ticket }
  annotations:
    summary: "Filesystem {{ $labels.mountpoint }} on {{ $labels.instance }} is predicted to fill within 24 hours"

- alert: TLSCertificateExpiringSoon
  expr: (probe_ssl_earliest_cert_expiry - time()) / 86400 < 21
  labels: { severity: ticket }
  annotations:
    summary: "TLS certificate for {{ $labels.instance }} expires in less than 21 days"

- alert: TLSCertificateExpiryImminent
  expr: (probe_ssl_earliest_cert_expiry - time()) / 86400 < 7
  labels: { severity: page }
  annotations:
    summary: "TLS certificate for {{ $labels.instance }} expires in less than 7 days"
    runbook_url: "https://runbooks.example.com/platform#certificate-renewal"
```

## Databases

```yaml
- alert: PostgresConnectionsNearLimit
  expr: sum by (instance) (pg_stat_activity_count) / max by (instance) (pg_settings_max_connections) > 0.85
  for: 10m
  labels: { severity: ticket }
  annotations:
    summary: "PostgreSQL {{ $labels.instance }} is using over 85% of max connections"
    runbook_url: "https://runbooks.example.com/databases/postgres#connections"

- alert: PostgresReplicationLagHigh
  expr: max by (instance) (pg_replication_lag_seconds) > 60
  for: 5m
  labels: { severity: page }
  annotations:
    summary: "Replica {{ $labels.instance }} is more than 60 seconds behind the primary"
    runbook_url: "https://runbooks.example.com/databases/postgres#replication-lag"
```

## LLM features

```yaml
- alert: LLMSpendAboveBudget
  expr: sum(increase(llm_cost_usd_total[1d])) * 30 > 5000
  labels: { severity: ticket, team: ai-platform }
  annotations:
    summary: "Projected monthly LLM spend exceeds the 5000 USD budget"

- alert: LLMOutputValidationFailures
  expr: sum(rate(llm_output_validation_failures_total[15m])) / sum(rate(llm_requests_total[15m])) > 0.05
  for: 15m
  labels: { severity: ticket, team: ai-platform }
  annotations:
    summary: "More than 5% of model outputs fail schema validation"
```

## Writing alert text

- Summary: one plain sentence describing user impact or the symptom, including the affected component.
- Description: current value, threshold, and the first diagnostic step.
- No emojis, em dashes, decorative symbols, or all-caps shouting. Templates render in chat tools, phones and email; keep them clean.
