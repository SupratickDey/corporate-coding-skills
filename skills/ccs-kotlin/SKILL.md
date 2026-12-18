---
name: ccs-kotlin
description: Kotlin standard for JVM and Android - Gradle KTS, ktlint, detekt, null safety, coroutines, testing. Use when writing or reviewing Kotlin.
---

# Kotlin Standard

Idiomatic, null-safe, immutable Kotlin. Kotlin coding conventions and Android Kotlin style guide are the foundation. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Latest stable Kotlin (2.5.0 as of 2026-12; K2 compiler); JVM toolchain 25 or 21 for backends, matching `ccs-java` |
| Build | Gradle Kotlin DSL, version catalogs, configuration cache |
| Format | ktlint (official style) or ktfmt; enforced via Spotless |
| Static analysis | detekt with type resolution; Android Lint for Android |
| Compiler | `allWarningsAsErrors = true` in CI (Kotlin 2.5 enables the unused return value checker in `check` mode by default, so ignored results of standard-library and `@MustUseReturnValues` functions now warn); `kotlin { explicitApi() }` for libraries; the 2.5 compiler needs JDK 17+ (mandatory from 2.5.20) and is fully compatible with Gradle 8.14 to 9.8.1 |
| Tests | JUnit 5 or 6 (6 needs Java 17 and Kotlin 2.2+) or Kotest, MockK, kotlinx-coroutines-test, Turbine for Flows, Testcontainers |

## Naming and style

- Packages lowercase; classes `PascalCase`; functions and properties `camelCase`; constants (`const val`, top-level or `companion object` immutable values) `UPPER_SNAKE_CASE`.
- Backing properties prefixed with underscore (`_state` private, `state` public).
- File names match the single top-level class, or describe contents (`StringExtensions.kt`).
- Prefer expression bodies for single-expression functions; named arguments for booleans and multiple same-typed parameters; trailing commas.

## Null safety

- Non-null types by default. Make nullability a deliberate part of the model.
- Never use `!!` in production code; use `?.`, `?:`, `requireNotNull(x) { "message" }`, `checkNotNull`, or early returns.
- Treat Java platform types (`String!`) as nullable at boundaries; annotate Java APIs with JSpecify where you own them.
- `lateinit` only for dependency injection or test setup, never for business state.

## Data modelling

- `data class` for values with `val` properties; avoid `var` in data classes.
- `@JvmInline value class` for type-safe IDs and units (`value class OrderId(val value: String)`).
- `sealed interface`/`sealed class` for closed state hierarchies; exhaustive `when` without `else`.
- Immutable collections (`List`, `Map`) in APIs; `MutableList` only locally.
- `enum class` for fixed sets with behaviour; sealed types when variants carry different data.

```kotlin
sealed interface RefundResult {
    data class Approved(val refundId: RefundId, val amount: Money) : RefundResult
    data class Rejected(val reason: RejectionReason) : RefundResult
}

fun RefundResult.message(): String = when (this) {
    is RefundResult.Approved -> "Refund ${refundId.value} approved"
    is RefundResult.Rejected -> "Refund rejected: ${reason.name}"
}
```

## Functions and idioms

- Extension functions for readability on types you do not own; keep them close to where they are used; do not use them to hide significant behaviour or side effects.
- Scope functions with intent: `let` (nullable transform), `apply` (configure an object), `also` (side effects such as logging), `run`/`with` (compute with a receiver). Avoid nesting scope functions.
- Default and named parameters instead of overload chains or builders.
- `require` for argument validation, `check` for state validation.
- Avoid `object` singletons with mutable state; inject dependencies.

## Errors

- Exceptions for unexpected failures; never catch `Throwable` broadly in coroutines because it swallows `CancellationException` (rethrow it).
- For expected domain failures, model results explicitly with sealed types (as above) or `Result<T>`/Arrow `Either` if the codebase standardizes on it. Do not mix styles within a module.
- `runCatching` only when you handle both outcomes and rethrow `CancellationException`.

## Coroutines

- Structured concurrency: launch coroutines in a scope tied to a lifecycle (`viewModelScope`, request scope, application `CoroutineScope` with `SupervisorJob`). Never `GlobalScope`.
- Inject `CoroutineDispatcher`s (do not hardcode `Dispatchers.IO`) for testability.
- Make suspend functions main-safe: switch to IO dispatcher inside the function that blocks.
- Use `coroutineScope`/`supervisorScope` for parallel decomposition with `async`/`await`; use `withTimeout` for deadlines.
- Respect cancellation: avoid blocking calls inside coroutines; check `isActive` or call suspending functions in long loops.
- `Flow` for streams: cold by default; `StateFlow` for observable state, `SharedFlow` for events; collect with lifecycle awareness on Android (`repeatOnLifecycle`).
- Tests with `runTest` and `StandardTestDispatcher`; Turbine for Flow assertions.

## Backend (Spring Boot or Ktor)

- Spring: constructor injection via primary constructor; `@ConfigurationProperties` data classes; enable the `kotlin-spring` and `kotlin-jpa` plugins; suspend controller functions with WebFlux or virtual threads with MVC; same layering rules as `ccs-java`.
- Ktor: plugins for content negotiation (kotlinx.serialization), status pages for error mapping to problem details, call logging with MDC, authentication; routes grouped per feature.
- Serialization with kotlinx.serialization or Jackson Kotlin module; validate input DTOs.
- Exposed, jOOQ or Spring Data for persistence; parameterized queries always.

## Android

- Architecture: UI (Jetpack Compose) to ViewModel (state holder, `StateFlow<UiState>`) to domain (use cases, optional) to data (repositories, data sources). Unidirectional data flow.
- Compose: stateless composables with state hoisting; `remember`/`rememberSaveable` correctly; stable parameters; previews for key states; avoid heavy work in composition.
- Dependency injection with Hilt (or Koin, consistently). Kotlin 2.5 deprecates the direct `kotlin-android` plugin integration and recommends AGP 9.0+ with built-in Kotlin support (minimum AGP 8.8.2).
- No secrets in the APK (they are extractable); use backend tokens. Use DataStore with values encrypted by an Android Keystore-backed key (for example via Tink) for sensitive local data; do not adopt the deprecated EncryptedSharedPreferences (the `security-crypto` release notes deprecate all its APIs in favour of platform APIs and direct Android Keystore use); network security config disallowing cleartext.
- Handle configuration changes and process death; test with UI tests (Compose testing, Espresso) and screenshot tests where valuable.
- Target API 36 for new apps and updates on Google Play from 2026-08-31 (35 for existing apps to stay visible to new users on newer devices).
- Strict mode in debug builds; R8 shrinking and obfuscation in release.

## Testing

- Kotest or JUnit 5/6 with backtick-named tests: ``fun `rejects refund after 30 days`()``.
- MockK for mocks (`coEvery` for suspend functions); prefer fakes for repositories.
- Property-based testing with Kotest property testing for parsers and calculations.

## Review checklist

- [ ] ktlint/ktfmt and detekt clean; warnings as errors.
- [ ] No `!!`; nullability deliberate; platform types handled.
- [ ] Immutable data classes, value classes for IDs, sealed types with exhaustive `when`.
- [ ] Coroutines scoped to lifecycles; dispatchers injected; cancellation respected.
- [ ] Expected failures modelled explicitly; `CancellationException` never swallowed.
- [ ] Tests use `runTest`; Flows tested with Turbine.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "`!!` is fine, it is never null." | Then prove it with the type system. `!!` crashes in production when assumptions change. |
| "GlobalScope is simpler." | It leaks work beyond lifecycles and ignores cancellation. Use a structured scope. |
| "`catch (e: Exception)` in a coroutine is safe." | It swallows cancellation. Rethrow `CancellationException`. |
