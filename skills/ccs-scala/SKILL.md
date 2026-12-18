---
name: ccs-scala
description: Scala 3 and 2.13 standard - sbt, scalafmt, scalafix, immutability, ADTs, effects, testing. Use when writing or reviewing Scala.
---

# Scala Standard

Immutable, typed, principled Scala. Prefer clarity over cleverness: code is read by people with varying functional programming experience.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Scala 3: the Next line (3.10.x) for applications, the 3.9 LTS line for published libraries (3.3 LTS still maintained); Scala 3.8+ needs JDK 17+ (use JDK 17, 21 or 25); 2.13 for Spark or legacy dependencies (with `-Xsource:3`); pin `scalaVersion` and check scala-lang.org/download for the current patch |
| Build | sbt 2.x (or Mill) with pinned plugin versions (check each plugin supports your sbt major); `sbt-tpolecat` for strict compiler flags (CI mode adds fatal warnings and is the default) |
| Format | scalafmt with a committed `.scalafmt.conf` |
| Lint/refactor | scalafix (semantic rules need SemanticDB enabled; OrganizeImports, RemoveUnused, DisableSyntax: no `null`, `var`, `return`, `throw` in pure code), WartRemover optional |
| Compiler | `-Werror` (or `-Xfatal-warnings`), unused warnings on, `-deprecation`, `-feature` |
| Tests | MUnit or ScalaTest, ScalaCheck for properties, Testcontainers-scala |
| Dependencies | `sbt-dependency-check` or Scala Steward updates, OSV scanning |

## Naming and style

- Classes, traits, objects, enums `UpperCamelCase`; methods and values `lowerCamelCase`; constants `UpperCamelCase` (Scala convention) in companion objects.
- Packages lowercase; one public top-level definition per file where practical.
- Avoid symbolic method names unless they are well-known operators.
- Explicit return types on all public methods and implicit/given definitions.
- Braces or Scala 3 significant indentation: choose one style per codebase and enforce with scalafmt.

## Immutability and data modelling

- `val` over `var`; immutable collections by default (`List`, `Vector`, `Map`).
- Case classes for data; Scala 3 `enum` (or sealed traits in 2.13) for ADTs; opaque types (Scala 3) or value classes for IDs and units.
- Smart constructors returning `Either` for validated types.
- No `null`: use `Option`. Wrap Java APIs that return null at the boundary (`Option(javaCall())`).

```scala
opaque type OrderId = String
object OrderId:
  def from(raw: String): Either[ValidationError, OrderId] =
    Either.cond(raw.matches("^ord_[0-9A-Z]{26}$"), raw, ValidationError(s"invalid order id: $raw"))

enum RefundError:
  case NotFound(id: OrderId)
  case WindowExpired(id: OrderId)

def requestRefund(id: OrderId, now: Instant): IO[Either[RefundError, Refund]] = ???
```

## Errors

- Expected errors are values: `Either[DomainError, A]` or the effect system's typed error channel (ZIO `ZIO[R, E, A]`, Cats Effect with `EitherT` or error ADTs).
- Exceptions only for truly exceptional, unrecoverable failures, and at Java interop boundaries (wrap with `Try`/`IO.blocking`/`ZIO.attempt`).
- Do not use `Option` to hide errors that callers need to understand.
- Never call `.get` on `Option`, `Try` or `Either` in production code.

## Type classes and givens

- Use `given`/`using` (Scala 3) or implicits (2.13) for type class instances and context passing, not for implicit conversions.
- Avoid implicit conversions (they hide behaviour); if unavoidable, require explicit import.
- Keep type class hierarchies shallow; derive instances (`derives Codec`) where libraries support it.

## Effects and concurrency

- Pick one effect system per codebase: **Cats Effect** (with fs2, http4s, doobie) or **ZIO** (with zio-http, zio-json, Quill). Plain `Future` only in legacy code or Akka/Pekko integrations.
- Keep side effects at the edges; the core is pure functions.
- Blocking calls wrapped as blocking (`IO.blocking`, `ZIO.attemptBlocking`); never block on compute pools.
- Resource safety with `Resource`/`ZIO.scoped` for connections, files, clients.
- Timeouts, retries (with schedules/backoff) and cancellation handled through the effect system.
- With `Future`: explicit `ExecutionContext`s, never the global one for blocking work; never `Await.result` in production paths.

## Akka / Pekko

- Prefer Apache Pekko (Apache-licensed fork) for new code; recent Akka versions use the Business Source License 1.1 (converts to Apache 2.0 after three years; production use needs a commercial licence, free for companies under US$25 million annual revenue, https://akka.io/blog/why-we-are-changing-the-license-for-akka).
- Typed actors; messages are immutable case classes; supervision strategies defined; avoid blocking inside actors; use Streams with backpressure.

## Apache Spark

- Prefer DataFrame/Dataset APIs and Spark SQL over RDDs; use built-in functions over UDFs (UDFs block optimizations).
- Define schemas explicitly; avoid schema inference in production.
- Partition sensibly (target 100 to 200 MB per partition), avoid tiny files, use `repartition`/`coalesce` deliberately.
- Broadcast small dimension tables for joins; watch for skew (salting, AQE skew join).
- Cache only reused datasets and unpersist them.
- Never `collect()` large datasets to the driver.
- Make jobs idempotent with partition overwrite; write Parquet/Delta/Iceberg.
- Unit-test transformations with small local DataFrames (spark-fast-tests or plain assertions).

## Testing

- MUnit or ScalaTest with descriptive test names; ScalaCheck properties for pure logic; effect-aware test frameworks (munit-cats-effect, zio-test).
- Test pure core without effects; integration-test edges with Testcontainers.

## Performance

- Profile with async-profiler/JFR; benchmark with sbt-jmh.
- Choose collections deliberately (`Vector` for indexed access, `List` for prepend/head, `ArrayBuffer` locally for building); avoid repeated `++` on `List` in loops.
- Avoid boxing in hot paths (specialized collections, arrays).

## Review checklist

- [ ] scalafmt and scalafix clean; compiles with warnings as errors.
- [ ] No `null`, `var`, `return`, or `.get` in production code; public types explicit.
- [ ] ADTs and opaque/value types model the domain; errors typed.
- [ ] Effects isolated; blocking marked; resources managed safely.
- [ ] Spark jobs use DataFrames, explicit schemas, sensible partitioning, no driver collects.
- [ ] Tests include properties for core logic.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Implicit conversions make the API nicer." | They make code impossible to read and debug. Use explicit extension methods. |
| "A UDF is easier than built-in functions." | UDFs disable Catalyst optimizations and are slow. Use built-ins or SQL. |
| "`Await.result` here is harmless." | It blocks threads and can deadlock the pool under load. Compose futures or effects. |
