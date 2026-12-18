---
name: ccs-logging
description: Logging standard - structured JSON, levels, message wording, correlation IDs, redaction, audit logs. Use when adding log statements or configuring loggers.
---

# Logging

Logs are the record of what a system did. They must be structured, consistent, safe to share with operators, and useful at 3 a.m. This skill defines how we log; `ccs-monitoring-alerting` defines what we watch and alert on, and `ccs-observability` ties logs, metrics and traces together. Logger configuration examples per language are in `references/logger-setup.md`.

## When to use

- Writing any log statement.
- Setting up logging for a new service, job, CLI or library.
- Designing audit or security event logs.
- Reviewing logs that are noisy, missing context, leaking data, or too expensive.

## Format

- **Structured JSON**, one event per line, written to stdout (or stderr). The platform collects it. Never write log files inside containers; never rotate logs in the app.
- Human-readable console format only in local development (configuration switch). UTF-8, no ANSI colour codes in production.

### Required fields

| Field | Example | Notes |
| --- | --- | --- |
| `timestamp` | `2026-12-11T08:15:30.120Z` | RFC 3339, UTC, millisecond precision |
| `level` | `INFO` | `DEBUG`, `INFO`, `WARN`, `ERROR` (and `FATAL` only at process exit) |
| `message` | `payment capture failed` | Constant event description; see wording rules |
| `service` | `billing-api` | From configuration |
| `version` | `1.14.2` | Build version or git SHA |
| `environment` | `prod` | `dev`, `staging`, `prod` |
| `trace_id`, `span_id` | W3C trace context | Injected by the logging integration |
| `request_id` or `job_id` | `req_7f3c` | Correlates all logs of one unit of work |

Recommended context fields: `tenant_id`, `user_id` (internal ID, never email), `operation`, `duration_ms`, `http.request.method`, `http.route`, `http.response.status_code`, `error.type`, `exception.message`, `exception.stacktrace` (for `ERROR`). Use OpenTelemetry semantic convention names where they exist and `snake_case` otherwise; keep field types stable (a field is always a number or always a string).

## Levels: decision rules

| Level | Use when | Production default | Examples |
| --- | --- | --- | --- |
| `ERROR` | An operation failed and the system could not fulfil a request or job; someone may need to act | On | Payment capture failed after retries; message moved to DLQ; unhandled exception |
| `WARN` | Something unexpected happened but was handled; frequent occurrences need attention | On | Retrying after upstream timeout; deprecated API version used; config value out of recommended range; fallback used |
| `INFO` | Significant lifecycle and business events | On | Service started (with version and non-secret config summary); order placed; batch completed with counts; scheduled job started and finished |
| `DEBUG` | Diagnostic detail for developers | Off (enable per service or per request temporarily) | Cache decisions, parsed inputs (masked), branch choices |
| `FATAL` | The process cannot continue and is about to exit | At exit only | Invalid configuration at startup |

Rules:
- Expected client errors (validation failures, 404s, auth failures) are not `ERROR`: log at `INFO` or `WARN` (or count them as metrics), otherwise error logs drown in user mistakes.
- A handled, retried transient failure is `WARN`; the final failure after retries is `ERROR`.
- Do not use `INFO` for per-item progress in loops; log summaries.
- Changing a log level is a behaviour change; review it.

## Message wording

- The `message` is a short, constant description of the event in lowercase, without a trailing period: `order placed`, `payment capture failed`, `cache refresh completed`.
- Variable data goes into fields, never into the message. Constant messages make logs searchable and groupable.
- Past tense for completed events, present participle for in-progress (`retrying payment capture`).
- No emojis, em dashes, decorative symbols, ASCII art, exclamation marks, or repeated punctuation. No jokes or informal language. See `ccs-code-comments-and-style`.
- Be specific: `inventory reservation failed`, not `something went wrong`.

```python
# Bad: interpolated data, personal data in the message, shouting punctuation
logger.info(f"Order {order.id} placed by {customer.email}!!!")
logger.error("Oops, failed")

# Good
logger.info("order placed", extra={"order_id": order.id, "tenant_id": order.tenant_id, "line_count": len(order.lines)})
logger.error("payment capture failed", extra={"order_id": order.id, "provider": "acme-pay", "error_code": err.code}, exc_info=err)
```

## What to log

- Service lifecycle: start (version, environment, enabled features, non-secret config summary), ready, shutdown (reason), configuration reloads.
- Request summaries: one access log line per request (method, route template, status, duration, response size, request ID), usually from middleware or the load balancer; do not duplicate.
- Business events that matter to operations (order placed, payment captured, export generated) with IDs, not full payloads.
- Every handled error with its context and cause chain, once, at the boundary that handles it.
- Failed or slow external calls (dependency, operation, duration, status).
- Batch and job summaries: start, end, records read, written, skipped, failed, duration.
- Security and audit events (see below).

## What never to log

- Passwords, secrets, API keys, tokens (access, refresh, session, CSRF), private keys, cookies, `Authorization` headers, signed URLs.
- Full card numbers, CVV, bank account numbers, government identifiers.
- Unmasked personal data: names with contact details, emails, phone numbers, addresses, dates of birth, health data, precise location. Log internal IDs instead.
- Full request or response bodies by default. If bodies are needed for debugging, log an allow-listed subset with masking, at `DEBUG`, temporarily.
- Large binary data, base64 blobs, entire documents, LLM prompts with user data (unless masked and approved, see `ccs-genai-engineering`).

### Log injection and failure behavior

- Never concatenate untrusted input into a message or a text-format line: CR/LF in a value forges log entries (CWE-117). JSON encoding escapes newlines, so log untrusted data only as field values and truncate long values (for example 1,024 characters).
- Logging must never take the service down or block requests: write to a bounded buffer, drop with a counter metric (`log_records_dropped_total`) when full, and never retry synchronously.
- Stack traces, exception locals and framework debug dumps can contain secrets; disable local-variable capture in production (for example structlog `ExceptionDictTransformer(show_locals=False)`).

### Redaction

- Redact centrally in logging middleware or processors (before exception and stack-trace rendering) with a deny-list of keys (`password`, `passwd`, `secret`, `token`, `api_key`, `apikey`, `authorization`, `cookie`, `set-cookie`, `session`, `card_number`, `cvv`, `ssn`) and patterns (JWTs, bearer tokens, card numbers by Luhn check, emails).
- Prefer allow-listing fields for request and response logging.
- Wrap secrets in types that redact themselves (`SecretStr`, `secrecy::SecretString`, custom `toString()`/`String()` returning `[REDACTED]`).
- Test redaction: a unit test logs a payload with secrets and asserts they are absent from output.

## Correlation

- Generate or accept a request ID at the edge (`Request-Id`/`X-Request-ID` header, validated and length-limited); propagate it to downstream calls and messages.
- Use OpenTelemetry so `trace_id` and `span_id` are injected into every log line automatically; logs and traces must link both ways.
- Put correlation context in the logger context (contextvars, MDC, `slog` attributes, `tracing` spans), not by passing IDs to every log call manually.

## Audit and security event logs

Audit logs answer "who did what, to which resource, when, from where, and was it allowed". They are separate from diagnostic logs:

- Events: authentication (success, failure, MFA, lockout), authorization failures, permission and role changes, admin actions, data exports, personal data access in restricted systems, configuration and secret changes, API key creation and revocation.
- Fields: `event_type`, `actor_id`, `actor_type` (user, service), `tenant_id`, `target_type`, `target_id`, `action`, `outcome` (`success`, `failure`, `denied`), `reason`, `source_ip`, `user_agent`, `request_id`, `timestamp`.
- Write to a dedicated, append-only sink (separate log stream, audit table, or SIEM) with restricted access and longer retention; tamper-evident where required (write-once storage, hash chaining).
- Never allow application code paths that skip audit logging for privileged actions.

## Libraries vs applications

- Libraries never configure logging, never write to stdout directly, and never log at `ERROR` for conditions they return to the caller. They use the language's standard logging facade (`logging.getLogger(__name__)`, SLF4J, `ILogger<T>`, `log/slog` injected logger, `tracing`) so the application controls output.
- Applications configure handlers, format, level and redaction once at startup.

## Volume, sampling and cost

- Do not log in hot loops; aggregate counts into metrics or a summary log.
- Sample high-volume success logs (for example 1% of access logs) if cost requires; never sample `WARN` or `ERROR` or audit events.
- Rate-limit repeated identical warnings (log the first, then a periodic summary with a count).
- Set per-service log budgets; review top producers monthly.

## Retention and access

| Log type | Typical retention | Access |
| --- | --- | --- |
| Diagnostic application logs | 30 days hot, up to 90 days archived | Engineering on-call and team |
| Access logs | 90 days (or as required by policy) | Engineering, security |
| Audit and security logs | 1 year or more (per policy, contract, regulation) | Security, compliance; read-only |

Logs containing personal data follow the same retention and deletion rules as the data (see `ccs-secure-coding` references). Access to production logs is role-based and itself audited.

## Testing logs

- Assert important log events in tests (captured logs): emitted, at the right level, with required fields, without sensitive data. Assert on stable fields, not full formatted strings.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "I will log the whole request, just in case." | It leaks personal data and tokens and costs money. Log IDs and allow-listed fields. |
| "f-strings are easier than fields." | Interpolated messages cannot be grouped, searched or alerted on reliably. Use fields. |
| "Log the error at every layer so nothing is missed." | It creates duplicate noise. Log once where it is handled; wrap and return elsewhere. |
| "Validation errors are errors." | They are user input problems. Log at INFO or count them; keep ERROR for system failures. |
| "An emoji makes the important log stand out." | Levels, fields and alerts do that. Emojis break parsers and look unprofessional. |

## Verification checklist

- [ ] JSON structured logs to stdout with all required fields and trace correlation.
- [ ] Levels follow the decision rules; client errors are not logged as ERROR.
- [ ] Messages are constant, lowercase, specific, with data in fields; no emojis or em dashes.
- [ ] No secrets, tokens or unmasked personal data; central redaction with a test.
- [ ] Each error logged once with its cause chain at the handling boundary.
- [ ] Audit events for security-relevant actions go to the audit sink.
- [ ] No logging in hot loops; volume and retention within budget and policy.
