# TypeScript Patterns and Examples

## 1. Validated configuration

```typescript
import { z } from "zod";

const Env = z.object({
  NODE_ENV: z.enum(["development", "test", "production"]),
  PORT: z.coerce.number().int().min(1).max(65535).default(8080),
  DATABASE_URL: z.url(),   // Zod 4 top-level format (z.email(), z.uuid() likewise)
  LOG_LEVEL: z.enum(["debug", "info", "warn", "error"]).default("info"),
});

export const config = Object.freeze(Env.parse(process.env));
```

## 2. Fastify route with schema validation and error mapping

Executed with Fastify, `fastify-type-provider-zod` and Zod 4 using `app.inject`: valid body 201, domain error 404 problem+json, invalid body or malformed JSON 400.

```typescript
import Fastify from "fastify";
import { type ZodTypeProvider, serializerCompiler, validatorCompiler } from "fastify-type-provider-zod";

const app = Fastify({ logger: { level: config.LOG_LEVEL, redact: ["req.headers.authorization"] } });
app.setValidatorCompiler(validatorCompiler);
app.setSerializerCompiler(serializerCompiler);

class DomainError extends Error {
  constructor(message: string, readonly code: string, readonly status: number, options?: ErrorOptions) {
    super(message, options);
    this.name = new.target.name;
  }
}
class OrderNotFound extends DomainError {
  constructor(id: string) { super(`order ${id} not found`, "ORDER_NOT_FOUND", 404); }
}

app.setErrorHandler((err, req, reply) => {
  // Fastify's default handler maps client errors to 4xx; a custom handler must do it itself.
  if (err instanceof DomainError) {
    return reply.status(err.status).type("application/problem+json")
      .send({ title: err.message, status: err.status, code: err.code, instance: req.url });
  }
  // Fastify client errors (schema validation, malformed JSON, body too large) carry a 4xx statusCode.
  const status = typeof err === "object" && err !== null && "statusCode" in err && typeof err.statusCode === "number" ? err.statusCode : 500;
  if (status >= 400 && status < 500) {
    const code = typeof err === "object" && err !== null && "validation" in err ? "VALIDATION_FAILED" : "BAD_REQUEST";
    return reply.status(status).type("application/problem+json")
      .send({ title: "Invalid request", status, code, instance: req.url });
  }
  req.log.error({ err }, "unhandled error");
  return reply.status(500).type("application/problem+json")
    .send({ title: "Unexpected error", status: 500, code: "INTERNAL" });
});

app.withTypeProvider<ZodTypeProvider>().post("/v1/refunds", {
  schema: { body: CreateRefund },
}, async (req, reply) => {
  const refund = await refundService.request(req.user.tenantId, req.body);
  return reply.status(201).send(refund);
});
```

## 3. fetch with timeout and retries

```typescript
export async function fetchJson<T>(url: string, schema: z.ZodType<T>, attempts = 3): Promise<T> {
  let lastError: unknown;
  for (let i = 0; i < attempts; i++) {
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(5_000) });
      if (res.status >= 500) throw new Error(`upstream ${res.status}`);
      if (!res.ok) throw new DomainError(`upstream ${res.status}`, "UPSTREAM_REJECTED", 502);
      return schema.parse(await res.json());
    } catch (err) {
      lastError = err;
      if (err instanceof DomainError || err instanceof z.ZodError) throw err;   // not transient
      if (i < attempts - 1) await new Promise((r) => setTimeout(r, 2 ** i * 200 + Math.random() * 100));
    }
  }
  throw new Error(`fetch ${url} failed after ${attempts} attempts`, { cause: lastError });
}
```

## 4. Result type (when used consistently)

```typescript
export type Result<T, E = Error> = { ok: true; value: T } | { ok: false; error: E };
export const ok = <T>(value: T): Result<T, never> => ({ ok: true, value });
export const err = <E>(error: E): Result<never, E> => ({ ok: false, error });
```

## 5. Vitest example

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";

describe("RefundService.request", () => {
  beforeEach(() => vi.useFakeTimers().setSystemTime(new Date("2026-12-11T00:00:00Z")));

  it.each([
    { daysAgo: 0, allowed: true },
    { daysAgo: 30, allowed: true },
    { daysAgo: 31, allowed: false },
  ])("refund after $daysAgo days allowed=$allowed", async ({ daysAgo, allowed }) => {
    const repo = new InMemoryOrders([order({ placedDaysAgo: daysAgo })]);
    const service = new RefundService(repo);
    const attempt = service.request("t1", { orderId: "ord_1", reason: "LATE" });
    if (allowed) await expect(attempt).resolves.toMatchObject({ orderId: "ord_1" });
    else await expect(attempt).rejects.toBeInstanceOf(RefundWindowExpired);
  });
});
```

## 6. Anti-patterns

| Anti-pattern | Fix |
| --- | --- |
| `array.forEach(async x => ...)` | `for (const x of array) await ...` or `Promise.all(array.map(...))` |
| `catch (e) { console.log(e) }` | Log with context via logger, then rethrow or handle |
| `JSON.parse(body) as User` | `User.parse(JSON.parse(body))` |
| `if (value)` when `0`/`""` valid | `if (value !== undefined)` or `??` |
| Default export everywhere | Named exports |
| `new Date()` scattered through logic | Inject a clock |
| Mutating function parameters | Return new objects |
| Deep relative imports `../../../` | Path aliases configured in tsconfig and bundler |
