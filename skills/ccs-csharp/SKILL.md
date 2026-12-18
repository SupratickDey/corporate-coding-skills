---
name: ccs-csharp
description: C# and .NET standard - SDK projects, nullable types, analyzers, async, DI, EF Core, testing. Use when writing or reviewing C# or .NET code.
---

# C# and .NET Standard

Modern, nullable-safe, async-correct C#. Microsoft's .NET coding conventions and Framework Design Guidelines are the foundation. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Runtime | .NET 10 LTS (supported to 2028-11-14); .NET 11 STS only if the team upgrades every release. .NET 8 and 9 left support on 2026-11-10, so migrate remaining services; `global.json` pins the SDK |
| Projects | SDK-style; `Directory.Build.props` for shared settings; `Directory.Packages.props` for central package management |
| Settings | `<Nullable>enable</Nullable>`, `<TreatWarningsAsErrors>true</TreatWarningsAsErrors>`, `<AnalysisLevel>latest-recommended</AnalysisLevel>`, `<EnforceCodeStyleInBuild>true</EnforceCodeStyleInBuild>`, `<ImplicitUsings>enable</ImplicitUsings>` |
| Style | `.editorconfig` with naming and formatting rules; `dotnet format` in CI |
| Analyzers | Built-in .NET analyzers, StyleCop.Analyzers or Roslynator (team choice), SonarAnalyzer, security analyzers |
| Tests | xUnit v3 (`xunit.v3`; test projects are executables; `dotnet test` uses VSTest unless you opt in to Microsoft Testing Platform with `"test": { "runner": "Microsoft.Testing.Platform" }` in `global.json` on SDK 10) or NUnit consistently, Shouldly or AwesomeAssertions (FluentAssertions v8+ needs a commercial licence; see `ccs-test-driven-development`), NSubstitute or Moq, Testcontainers, `WebApplicationFactory` |
| Vulnerabilities | `dotnet list package --vulnerable --include-transitive` in CI; NuGet audit is on by default (`NuGetAuditMode` defaults to `all` on net10.0, `direct` otherwise), set `<NuGetAuditMode>all</NuGetAuditMode>` explicitly and keep `NuGetAuditLevel` at its default `low`; with `TreatWarningsAsErrors` the NU1901 to NU1904 findings fail the build, so never add them to `WarningsNotAsErrors`; suppress a reviewed advisory with `<NuGetAuditSuppress Include="advisory URL" />`, never by raising the level |

## Naming

- `PascalCase` for types, methods, properties, events, constants, public fields, namespaces.
- `camelCase` for locals and parameters; `_camelCase` for private fields; `s_camelCase` for private static fields (or as `.editorconfig` defines).
- Interfaces prefixed with `I` (`IInvoiceRepository`) - this is the .NET convention.
- Async methods end with `Async`.
- Namespaces match folder structure; file-scoped namespaces.

## Language features

- Nullable reference types everywhere; fix warnings rather than suppressing with `!` (null-forgiving only with a comment).
- `record` (or `record struct`) for immutable data and DTOs; `required` and `init` properties for construction.
- Pattern matching (`switch` expressions, property and list patterns) for clear branching.
- Primary constructors for DI-heavy classes; collection expressions; `using` declarations.
- `sealed` classes by default unless designed for inheritance.
- `readonly` fields, `IReadOnlyList<T>`/`IReadOnlyDictionary` in public APIs.
- Avoid `dynamic` and reflection-heavy magic in business code.
- C# 14 (.NET 10): the `field` keyword works inside property accessors (rename or `@field` any existing member called `field`); null-conditional assignment `customer?.Order = x` is allowed; extension members need a team rule on where they may live.

```csharp
public sealed record Money
{
    public decimal Amount { get; }
    public string Currency { get; }

    public Money(decimal amount, string currency)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(amount);
        if (currency.Length != 3) throw new ArgumentException("ISO 4217 code required", nameof(currency));
        (Amount, Currency) = (amount, currency);
    }
}

public static string Describe(PaymentResult result) => result switch
{
    Captured c => $"Captured {c.Amount}",
    Declined { Reason: var reason } => $"Declined: {reason}",
    _ => throw new UnreachableException()
};
```

## Exceptions

- Throw specific exceptions; use guard helpers (`ArgumentNullException.ThrowIfNull`, `ArgumentException.ThrowIfNullOrEmpty`).
- Preserve stack traces: `throw;` not `throw ex;`; wrap with inner exception when adding context.
- Do not catch `Exception` except at boundaries (middleware, background service loops) where you log and translate.
- Expected domain outcomes may use result types (`OneOf`, a custom `Result<T>`) if consistent in the codebase.
- Map exceptions to RFC 9457 responses with `IExceptionHandler` and `AddProblemDetails()`.

## Async/await rules

- Async all the way: never `.Result`, `.Wait()`, or `GetAwaiter().GetResult()` on tasks in application code (deadlocks, thread starvation).
- Accept and pass `CancellationToken` through every async call chain; honour it.
- No `async void` except event handlers.
- `ConfigureAwait(false)` in libraries; unnecessary in ASP.NET Core app code.
- Return `Task`/`ValueTask` directly when there is no `await` logic needed, but keep `await` when `using`/`try` blocks are involved.
- `Task.WhenAll` for independent operations; `Parallel.ForEachAsync` with `MaxDegreeOfParallelism` for bounded fan-out.
- `IAsyncEnumerable<T>` for streaming results.

## Dependency injection and configuration

- Constructor injection via the built-in container; register with correct lifetimes (singleton for stateless thread-safe services, scoped for per-request such as `DbContext`, transient for lightweight). Never inject scoped services into singletons.
- Options pattern: `services.AddOptions<PaymentOptions>().BindConfiguration("Payment").ValidateDataAnnotations().ValidateOnStart();`
- `IHttpClientFactory` (typed clients) with resilience handlers (`Microsoft.Extensions.Http.Resilience`: retry, timeout, circuit breaker; defaults are 3 retries, 10 s per attempt, 30 s total). Call `options.Retry.DisableForUnsafeHttpMethods()` on clients that send POST, PATCH, PUT or DELETE without idempotency keys. Never `new HttpClient()` per request.
- Secrets from Key Vault, user-secrets locally, or environment; never in `appsettings.json`.
- Inject `TimeProvider` for time.

## ASP.NET Core

- Minimal APIs grouped by feature with `MapGroup` (or controllers if the codebase uses them consistently).
- Validate input: `AddValidation()` on .NET 10 validates data annotations on query, header and body (it does not reject unknown JSON properties; set `UnmappedMemberHandling = Disallow` for that), or FluentValidation or an endpoint filter on .NET 8/9; bind to request DTOs, never EF entities.
- Authentication with JWT bearer or OIDC; authorization policies and resource-based authorization for object-level checks.
- Health checks (`/healthz/live`, `/healthz/ready`), OpenAPI generation, output caching where appropriate, rate limiting middleware, HTTPS and HSTS, CORS policy allow-list.
- OpenTelemetry for traces, metrics and logs.

## EF Core

- `DbContext` scoped per request; never shared across threads.
- `AsNoTracking()` for read-only queries; project to DTOs with `Select`.
- Avoid N+1: `Include` deliberately or projection; enable query logging in development; consider split queries for large graphs.
- Migrations reviewed and applied by the pipeline as a one-shot job (`dotnet ef migrations bundle` or `script --idempotent`), not `Database.Migrate()` on startup in production. EF Core 9+ locks during `Migrate()`, but the docs still prefer a separate step for review, least-privilege credentials and rollback.
- Raw SQL only with `FromSql` interpolation (parameterized) or `FromSqlRaw` with parameters; never concatenate.
- Optimistic concurrency with row versions.

## Logging

- `ILogger<T>` with message templates: `logger.LogInformation("Invoice {InvoiceId} issued", invoiceId);` never string interpolation.
- Use `LoggerMessage` source generators for hot paths.
- Scopes for correlation; JSON console formatter or Serilog with structured sinks; redact sensitive data.

## Testing

- xUnit facts and theories (`[Theory]` + `[InlineData]`/`[MemberData]`), test names `Method_Condition_ExpectedResult`.
- Integration tests with `WebApplicationFactory<Program>` and Testcontainers for SQL Server/Postgres.
- Fakes over mocks for repositories; `FakeTimeProvider` for time.
- Architecture tests (NetArchTest/ArchUnitNET) for layer rules.

## Performance

- Measure with BenchmarkDotNet, `dotnet-counters`, `dotnet-trace`.
- Use `Span<T>`, `ArrayPool<T>`, `StringBuilder` in hot paths; avoid LINQ in tight loops if profiling shows allocations.
- `System.Text.Json` with source generation; reuse `JsonSerializerOptions`.
- Avoid sync-over-async and excessive allocations in request paths.

## Security

- No `BinaryFormatter` (removed), no `TypeNameHandling.All` in Newtonsoft; prefer `System.Text.Json`.
- Parameterized queries everywhere; anti-forgery tokens for cookie-authenticated forms.
- Data Protection API for cookies and tokens; `RandomNumberGenerator` for secrets; passwords via ASP.NET Core Identity hasher or Argon2.
- Keep `DeveloperExceptionPage` to Development only.

## Review checklist

- [ ] Builds with nullable enabled and warnings as errors; `dotnet format` clean.
- [ ] No sync-over-async; `CancellationToken` passed through.
- [ ] DI lifetimes correct; options validated on start; `IHttpClientFactory` with resilience.
- [ ] DTOs validated; no entity binding; object-level authorization.
- [ ] EF Core queries projected, no N+1, migrations via pipeline.
- [ ] Structured logging with templates; tests cover behaviour with xUnit.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "`.Result` is fine here." | It blocks threads and can deadlock under load. Make the chain async. |
| "Suppress the nullable warning, it is never null." | Then express it in the type. Suppressions hide future bugs. |
| "`new HttpClient()` in a using block is clean." | It exhausts sockets. Use `IHttpClientFactory`. |
| "Migrate the database on app startup." | Multiple instances race and failures take the app down. Migrate in the pipeline. |
