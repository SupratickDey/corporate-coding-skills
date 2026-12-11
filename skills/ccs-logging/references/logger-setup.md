# Logger Setup per Language

Production-ready structured logging configuration with redaction and trace correlation.

## Python (structlog)

```python
import logging
import sys

import structlog

REDACT_KEYS = {"password", "secret", "token", "api_key", "authorization", "cookie", "set_cookie", "card_number", "cvv"}


def redact(_, __, event_dict: dict) -> dict:
    for key in list(event_dict):
        if key.lower() in REDACT_KEYS:
            event_dict[key] = "[REDACTED]"
    return event_dict


def configure_logging(level: str, service: str, version: str, environment: str) -> None:
    def static_fields(_, __, event_dict: dict) -> dict:
        # Static metadata is added here, not bound with contextvars, because per-request
        # clear_contextvars() would wipe it and new threads would not inherit it.
        event_dict["level"] = event_dict["level"].upper()
        event_dict.update(service=service, version=version, environment=environment)
        return event_dict

    logging.basicConfig(stream=sys.stdout, level=level, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,            # request_id, tenant_id bound per request
            structlog.processors.add_log_level,
            static_fields,                                      # uppercase level, service metadata on every line
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
            redact,
            structlog.processors.dict_tracebacks,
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

Add trace IDs with `opentelemetry-instrumentation-logging` or a processor that reads the current span context.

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
				return slog.String("timestamp", a.Value.Time().UTC().Format(time.RFC3339Nano))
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

Use the `otelslog` bridge to inject `trace_id` and `span_id` from the context.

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

logger.LogInformation("Order {OrderId} placed with {LineCount} lines", order.Id, order.Lines.Count);
```

Classify sensitive properties with data classification attributes so the redactor masks them. OpenTelemetry adds `TraceId` and `SpanId` to scopes.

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
