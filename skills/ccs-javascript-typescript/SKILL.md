---
name: ccs-javascript-typescript
description: JavaScript and TypeScript coding standard for Node.js and browsers - strict tsconfig, ESM, package managers and lockfiles, ESLint and Prettier or Biome, naming, types vs interfaces, narrowing and discriminated unions, runtime validation with Zod, error handling, async/await and promises, Node.js services (Express, Fastify, NestJS), logging, testing with Vitest or Jest, security pitfalls and performance. Use when writing, reviewing, refactoring or setting up JavaScript or TypeScript code, Node.js services, libraries, scripts or JS/TS CI.
---

# JavaScript and TypeScript Standard

Write TypeScript by default; plain JavaScript only for tiny scripts or where the platform requires it, and then with `// @ts-check` and JSDoc types. For React-specific rules load `ccs-react`. Patterns are in `references/ts-patterns.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Runtime | Node.js active LTS (pin in `.nvmrc`/`.node-version` and `engines`); Bun or Deno only with an ADR |
| Package manager | pnpm (preferred) or npm; one per repo; lockfile committed; `packageManager` field set; CI uses `pnpm install --frozen-lockfile` / `npm ci` |
| Modules | ESM (`"type": "module"`); CommonJS only for legacy |
| Compiler | TypeScript latest stable, `strict` plus the flags below |
| Lint | ESLint flat config with `typescript-eslint` (type-checked rules), `eslint-plugin-import`/`import-x`, `eslint-plugin-security`; or Biome for lint and format |
| Format | Prettier (or Biome); no style debates |
| Tests | Vitest (preferred) or Jest; Playwright for E2E |
| Security | `npm audit`/`pnpm audit`, OSV-Scanner, Socket or Snyk for supply chain |

```jsonc
// tsconfig.json essentials
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true,
    "noFallthroughCasesInSwitch": true,
    "noPropertyAccessFromIndexSignature": true,
    "useUnknownInCatchVariables": true,
    "verbatimModuleSyntax": true,
    "isolatedModules": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true
  }
}
```

## Naming and style

- `camelCase` variables and functions; `PascalCase` types, interfaces, classes, enums and React components; `UPPER_SNAKE_CASE` for true constants; `kebab-case` file names (or match the framework convention).
- No `I` prefix on interfaces; no `T` prefix on types except generic parameters (`T`, `TKey`).
- `const` by default, `let` when reassigned, never `var`.
- Strict equality `===`/`!==` only.
- Named exports over default exports (better refactoring and imports); default exports only where frameworks require them.
- No barrel files (`index.ts` re-exporting everything) in applications; they slow builds and create cycles.
- Prefer `async`/`await` over `.then()` chains; prefer array methods (`map`, `filter`, `some`) for transforms, `for...of` for side effects. Never `forEach` with async callbacks.
- Optional chaining `?.` and nullish coalescing `??` (not `||` when `0` or `""` are valid).

## Types

- **No `any`.** Use `unknown` and narrow. If unavoidable, `// eslint-disable-next-line @typescript-eslint/no-explicit-any -- reason`.
- `type` for unions, intersections and mapped types; `interface` for object shapes that may be extended. Be consistent within a codebase.
- Model states with **discriminated unions** and exhaustive `switch` with a `never` check:

```typescript
type PaymentState =
  | { status: "pending" }
  | { status: "captured"; capturedAt: Date; amountMinor: number }
  | { status: "failed"; reason: string };

function label(s: PaymentState): string {
  switch (s.status) {
    case "pending": return "Pending";
    case "captured": return `Captured ${s.amountMinor}`;
    case "failed": return `Failed: ${s.reason}`;
    default: {
      const unreachable: never = s;
      throw new Error(`unhandled state ${JSON.stringify(unreachable)}`);
    }
  }
}
```

- Avoid TypeScript `enum`; use string literal unions or `as const` objects.
- Avoid type assertions (`as`), non-null assertions (`!`) and `@ts-ignore`. Use `satisfies` to check literals against types without widening. `@ts-expect-error` with a reason only in tests.
- Branded types for IDs and units: `type OrderId = string & { readonly __brand: "OrderId" }`.
- `readonly` arrays and properties for data that should not mutate.
- Types do not exist at runtime: **validate all external data** (HTTP bodies, env vars, JSON files, queue messages, LLM output) with Zod, Valibot or ArkType, and infer the static type from the schema.

```typescript
import { z } from "zod";

export const CreateRefund = z.object({
  orderId: z.string().regex(/^ord_[0-9A-Z]{26}$/),
  reason: z.enum(["DAMAGED", "LATE", "OTHER"]),
  note: z.string().max(500).optional(),
});
export type CreateRefund = z.infer<typeof CreateRefund>;
```

## Errors

- Throw `Error` instances (or subclasses), never strings or plain objects. Use `cause` to chain: `throw new PaymentError("capture failed", { cause: err })`.
- Define domain error classes with a stable `code`.
- In `catch (err)`, `err` is `unknown`: narrow with `instanceof` before use.
- Never leave promises floating: every promise is awaited, returned, or explicitly handled (`void` plus `.catch`). Enable `@typescript-eslint/no-floating-promises` and `no-misused-promises`.
- Install `process.on("unhandledRejection")` and `uncaughtException` handlers that log and exit; let the orchestrator restart.
- For expected failures in domain logic, a `Result` type is acceptable if used consistently in that module.

## Async and concurrency

- `Promise.all` for independent work; `Promise.allSettled` when partial failure is acceptable; bound concurrency with `p-limit` or a queue for large fan-outs.
- Always set timeouts: `AbortSignal.timeout(ms)` with `fetch`; client-specific timeouts for DB and SDKs.
- Never block the event loop: no sync file or crypto APIs in request paths (`readFileSync`, `pbkdf2Sync`), no heavy CPU loops; offload to worker threads or a queue.
- Use streams for large payloads and files.

## Node.js services

- Frameworks: Fastify or NestJS for new services; Express is acceptable in existing code (use v5, with `helmet`, body size limits, async error handling).
- Configuration validated at startup from env with Zod; fail fast.
- Structure: routes/controllers (HTTP only), services (use cases), repositories (data access), domain (pure logic).
- Graceful shutdown on `SIGTERM`: stop accepting connections, finish in-flight requests, close DB pools.
- Database: Prisma, Drizzle or Kysely, or `pg` with parameterized queries. Never template literals into SQL (except tagged templates that parameterize, such as Drizzle or `sql` from postgres.js).
- Logging: `pino` with JSON output, request IDs, redaction paths (`req.headers.authorization`, `*.password`); never `console.log` in services.

## Testing

- Vitest with `describe`/`it` named by behaviour; `vi.useFakeTimers()` for time; MSW for HTTP mocking; Testcontainers for databases; supertest or Fastify `inject` for HTTP handlers.
- Type-level tests for complex generic types (`expectTypeOf`).
- No snapshot tests for logic; snapshots only for stable serialized output, reviewed on change.
- Coverage via `@vitest/coverage-v8`.

## Security pitfalls

| Avoid | Use |
| --- | --- |
| `eval`, `new Function`, `setTimeout(string)` | Real functions |
| `child_process.exec` with input | `execFile`/`spawn` with argument arrays |
| `innerHTML`, `document.write` | `textContent`, framework templating, DOMPurify for required HTML |
| `Math.random()` for tokens | `crypto.randomUUID()`, `crypto.getRandomValues`, `crypto.randomBytes` |
| Merging untrusted objects (`Object.assign`, deep merge) | Schema validation; guard against `__proto__`, `constructor`, `prototype` keys (prototype pollution) |
| Regex from user input | Escape, or use linear-time matching; limit input length |
| JWTs in `localStorage` | `HttpOnly` secure cookies |
| `npm install` of unvetted packages | Check maintainers, downloads, install scripts; `--ignore-scripts` in CI where possible |
| Path joins with user input | `const rel = path.relative(base, path.resolve(base, input))`, then reject if `rel.startsWith('..')` or `path.isAbsolute(rel)` (a plain prefix check lets `/data2` pass for `/data`) |

## Performance

- Measure with `--cpu-prof`, `--heap-prof`, `0x`, or Chrome DevTools (Clinic.js is no longer actively maintained).
- Avoid repeated JSON parse/stringify of large objects; avoid creating closures in hot loops.
- Use `Map`/`Set` for lookups instead of arrays.
- Cache compiled regexes and schema parsers at module level.
- Enable HTTP keep-alive (`undici` agent) for outbound calls.

## Review checklist

- [ ] `tsc --noEmit`, ESLint (type-aware) and Prettier/Biome clean.
- [ ] No `any`, unchecked `as`, `!`, or `@ts-ignore` without justification.
- [ ] All external data validated with a schema; types inferred from schemas.
- [ ] No floating promises; errors are `Error` instances with `cause`.
- [ ] Timeouts on all network calls; no blocking sync APIs in request paths.
- [ ] Lockfile committed; audit clean; new dependencies justified.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "`any` just to get it compiling." | `any` disables checking everywhere it flows. Use `unknown` and narrow. |
| "TypeScript types validate the API input." | Types vanish at runtime. Validate with a schema. |
| "It is a small package, just install it." | Small packages get hijacked. Check it, pin it, or write the ten lines yourself. |
| "`console.log` is fine for now." | It is unstructured, unredacted and noisy in production. Use the logger. |
