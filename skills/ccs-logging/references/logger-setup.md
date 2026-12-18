# Logger Setup per Language

Production-ready structured logging configuration with redaction and trace correlation.

## Python (structlog)

```python
import logging
import sys
from datetime import datetime, timezone

import structlog

REDACT_KEYS = {"password", "secret", "token", "api_key", "authorization", "cookie", "set_cookie", "card_number", "cvv"}


def redact(_, __, event_dict: dict) -> dict:
    for key in list(event_dict):
        if key.lower() in REDACT_KEYS:
            event_dict[key] = "[REDACTED]"
    return event_dict


def timestamp(_, __, event_dict: dict) -> dict:
    # Millisecond precision, as the logging standard requires (TimeStamper(fmt="iso") emits microseconds)
    event_dict["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return event_dict


def configure_logging(level: str, service: str, version: str, environment: str) -> None:
    def static_fields(_, __, event_dict: dict) -> dict:
        # Static metadata is added here, not bound with contextvars, because per-request
        # clear_contextvars() would wipe it and new threads would not inherit it.
        name = event_dict["level"].upper()
        event_dict["level"] = {"WARNING": "WARN", "CRITICAL": "FATAL"}.get(name, name)   # standard level names
        event_dict.update(service=service, version=version, environment=environment)
        return event_dict

    logging.basicConfig(stream=sys.stdout, level=level, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,            # request_id, tenant_id bound per request
            structlog.processors.add_log_level,
            static_fields,                                      # uppercase level, service metadata on every line
            timestamp,
            redact,
            # show_locals=False: the default would copy every local variable (secrets included) into the log
            structlog.processors.ExceptionRenderer(structlog.tracebacks.ExceptionDictTransformer(show_locals=False)),
            structlog.processors.EventRenamer("message"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
        cache_logger_on_first_use=True,
    )


configure_logging("INFO", service="billing-api", version="1.14.2", environment="prod")   # once, at startup
log = structlog.get_logger()
log.info("order placed", order_id="ord_123", line_count=3)
```

Add trace IDs with a processor that reads the current span context. (`opentelemetry-instrumentation-logging` only affects the standard `logging` module, so it applies only if structlog is routed through `structlog.stdlib.LoggerFactory()`.)

```python
from opentelemetry import trace


def add_trace_context(_, __, event_dict: dict) -> dict:
    ctx = trace.get_current_span().get_span_context()
    if ctx.is_valid:
        event_dict["trace_id"] = format(ctx.trace_id, "032x")
        event_dict["span_id"] = format(ctx.span_id, "016x")
    return event_dict
```

Register it in the processor list right after `structlog.contextvars.merge_contextvars`.

## Go (log/slog)

```go
func NewLogger(service, version, env string, level slog.Level) *slog.Logger {
	handler := slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
		Level: level,
		ReplaceAttr: func(_ []string, a slog.Attr) slog.Attr {
			switch strings.ToLower(a.Key) {
			case "password", "secret", "token", "api_key", "authorization", "cookie":
				return slog.String(a.Key, "[REDACTED]")
			case slog.TimeKey:
				return slog.String("timestamp", a.Value.Time().UTC().Format("2006-01-02T15:04:05.000Z"))
			case slog.MessageKey:
				return slog.Attr{Key: "message", Value: a.Value}
			}
			return a
		},
	})
	return slog.New(handler).With("service", service, "version", version, "environment", env)
}

// In handlers, enrich with request-scoped attributes:
logger.InfoContext(ctx, "order placed", "order_id", order.ID, "tenant_id", order.TenantID)
```

To add `trace_id` and `span_id` to the JSON output, wrap the handler so it reads the span context:

```go
type traceHandler struct{ slog.Handler }

func (h traceHandler) Handle(ctx context.Context, r slog.Record) error {
	if sc := trace.SpanContextFromContext(ctx); sc.IsValid() {
		r.AddAttrs(slog.String("trace_id", sc.TraceID().String()), slog.String("span_id", sc.SpanID().String()))
	}
	return h.Handler.Handle(ctx, r)
}

func (h traceHandler) WithAttrs(a []slog.Attr) slog.Handler { return traceHandler{h.Handler.WithAttrs(a)} }
func (h traceHandler) WithGroup(n string) slog.Handler      { return traceHandler{h.Handler.WithGroup(n)} }
```

If logs are exported over OTLP instead of stdout, use the `otelslog` bridge, which sends records to an OpenTelemetry LoggerProvider that records the trace context.

## Node.js (pino)

```typescript
import pino from "pino";

export const logger = pino({
  level: process.env.LOG_LEVEL ?? "info",
  base: { service: "billing-api", version: process.env.APP_VERSION, environment: process.env.APP_ENV },
  timestamp: pino.stdTimeFunctions.isoTime,
  messageKey: "message",
  formatters: { level: (label) => ({ level: label.toUpperCase() }) },
  redact: {
    paths: ["req.headers.authorization", "req.headers.cookie", "*.password", "*.token", "*.apiKey", "*.cardNumber"],
    censor: "[REDACTED]",
  },
});

logger.info({ orderId: "ord_123", lineCount: 3 }, "order placed");
```

Use `pino-http` for request logs with a request ID generator, and `@opentelemetry/instrumentation-pino` for trace correlation.

## Java (Logback with logstash encoder)

```xml
<configuration>
  <appender name="JSON" class="ch.qos.logback.core.ConsoleAppender">
    <encoder class="net.logstash.logback.encoder.LogstashEncoder">
      <fieldNames><timestamp>timestamp</timestamp><message>message</message></fieldNames>
      <customFields>{"service":"billing-api","environment":"${APP_ENV}"}</customFields>
      <jsonGeneratorDecorator class="net.logstash.logback.mask.MaskingJsonGeneratorDecorator">
        <defaultMask>[REDACTED]</defaultMask>
        <path>password</path><path>token</path><path>authorization</path>
      </jsonGeneratorDecorator>
    </encoder>
  </appender>
  <root level="INFO"><appender-ref ref="JSON"/></root>
</configuration>
```

```java
import static net.logstash.logback.argument.StructuredArguments.kv;

log.info("order placed", kv("order_id", order.id()), kv("line_count", order.lines().size()));
```

Put `request_id` and trace IDs in the MDC via a servlet filter or the OpenTelemetry Java agent (which injects `trace_id` and `span_id` into the MDC automatically).

## .NET (built-in JSON console)

```csharp
builder.Logging.ClearProviders();
builder.Logging.AddJsonConsole(o =>
{
    o.IncludeScopes = true;
    o.TimestampFormat = "yyyy-MM-ddTHH:mm:ss.fffZ";
    o.UseUtcTimestamp = true;
});
builder.Services.AddRedaction();                    // Microsoft.Extensions.Compliance.Redaction
builder.Logging.EnableRedaction();

logger.LogInformation("order placed {OrderId} {LineCount}", order.Id, order.Lines.Count);
```

The JSON console writes `Timestamp`, `LogLevel` (`Information`, `Warning`, `Critical`), `Message` (rendered, values included) and `State` (holes plus `{OriginalFormat}`). Map them in the log pipeline: rename to `timestamp`, `level` (`INFO`, `WARN`, `ERROR`, `FATAL`) and `message` taken from `State.{OriginalFormat}`, and add `service`, `version` and `environment`; or use a formatter that writes the standard fields directly.

Classify sensitive properties with data classification attributes so the redactor masks them. With `IncludeScopes = true`, the logging infrastructure adds `TraceId` and `SpanId` from the current `Activity` to scopes, controlled by `ActivityTrackingOptions` (set it explicitly with `builder.Logging.Configure(o => o.ActivityTrackingOptions = ActivityTrackingOptions.TraceId | ActivityTrackingOptions.SpanId);`).

## Rust (tracing)

```rust
tracing_subscriber::fmt()
    .json()
    .with_current_span(true)
    .with_span_list(false)
    .with_env_filter(tracing_subscriber::EnvFilter::from_default_env())
    .init();

tracing::info!(order_id = %order.id, line_count = order.lines.len(), "order placed");
```

Use `secrecy::SecretString` for secrets (its `Debug` output is redacted) and `tracing-opentelemetry` for trace correlation.

## Redaction test (Python example)

```python
def test_tokens_are_redacted(capsys):
    configure_logging("INFO", "svc", "1.0.0", "test")
    structlog.get_logger().info("login succeeded", token="abc.def.ghi", user_id="u_1")
    out = capsys.readouterr().out
    assert "abc.def.ghi" not in out
    assert '"token": "[REDACTED]"' in out
    assert '"level": "INFO"' in out
```
