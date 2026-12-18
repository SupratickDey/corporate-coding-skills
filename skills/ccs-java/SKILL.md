---
name: ccs-java
description: Java 21+ standard - Gradle or Maven, formatting, Error Prone, records, exceptions, concurrency, testing. Use when writing or reviewing Java.
---

# Java Standard

Modern, immutable-by-default Java. Google Java Style and Effective Java (3rd ed.) are the foundation. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| JDK | Java 25 LTS for new services, 21 LTS minimum (17 premier support ended 2026-09); toolchains configured in the build (`java { toolchain { languageVersion = JavaLanguageVersion.of(25) } }`) |
| Build | Gradle 9.x Kotlin DSL with `libs.versions.toml` (preferred) or Maven with dependency management BOMs; wrapper committed |
| Format | Spotless with google-java-format (or palantir-java-format); enforced in CI |
| Static analysis | Error Prone (runs on JDK 21 or newer, needs the JEP 396 `--add-exports`/`--add-opens` flags; compile older targets with `--release`) + NullAway (JDK 17+, accepts JSpecify `@Nullable`), SpotBugs with FindSecBugs, Checkstyle (only rules the formatter does not own), PMD optional |
| Tests | JUnit 5 or 6 (6 needs Java 17+), AssertJ, Mockito, Testcontainers, ArchUnit for architecture rules |
| Coverage | JaCoCo with thresholds on changed code |
| Dependencies | OWASP Dependency-Check or OSV-Scanner; Renovate/Dependabot; Gradle dependency locking |

## Naming and style

- Packages: lowercase reverse domain, by feature: `com.example.billing.invoice`.
- Classes and records `PascalCase` nouns; interfaces without `I` prefix; methods `camelCase` verbs; constants `UPPER_SNAKE_CASE` (`static final` immutable values only).
- One top-level type per file. Keep classes focused; prefer composition over inheritance.
- `final` for fields by default; local `var` when the type is obvious from the right-hand side.
- No wildcard imports; no unused imports.

## Modern language features

- **Records** for immutable data carriers (DTOs, value objects, events). Validate in the compact constructor.
- **Sealed interfaces** plus records for closed hierarchies (domain states, results), with exhaustive `switch` pattern matching.
- **Pattern matching** for `instanceof` and `switch`; text blocks for multi-line strings; `List.of`/`Map.of` for immutable collections.

```java
public sealed interface PaymentResult permits Captured, Declined, Pending {}
public record Captured(String paymentId, Money amount, Instant at) implements PaymentResult {}
public record Declined(String reason) implements PaymentResult {}
public record Pending() implements PaymentResult {}

String describe(PaymentResult r) {
    return switch (r) {
        case Captured c -> "Captured " + c.amount();
        case Declined d -> "Declined: " + d.reason();
        case Pending p -> "Pending";
    };
}

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.scale() > currency.getDefaultFractionDigits()) {
            throw new IllegalArgumentException("too many decimals for " + currency);
        }
    }
}
```

## Null handling

- Do not return `null` from public methods for collections (return empty) or for "not found" (return `Optional<T>`).
- `Optional` only as a return type; never as a field, parameter, or collection element. Never call `Optional.get()` without a check; prefer `orElseThrow`, `map`, `orElse`.
- Annotate nullability (`@Nullable` from JSpecify) and enforce with NullAway.
- `Objects.requireNonNull` at public API boundaries.

## Exceptions

- Unchecked exceptions for programming errors and most domain failures in application code; checked exceptions only when callers can reasonably recover and must be forced to handle.
- Domain exception hierarchy with meaningful names (`InvoiceNotFoundException`), carrying identifiers, not sensitive data.
- Always preserve the cause: `throw new PaymentException("capture failed for " + orderId, e);`.
- Never catch `Throwable`/`Error`; never catch and ignore; never use exceptions for control flow.
- try-with-resources for every `AutoCloseable`.
- Map exceptions to HTTP responses centrally (`@RestControllerAdvice` returning `ProblemDetail`).

## Collections and streams

- Program to interfaces (`List`, `Map`); return unmodifiable collections.
- Streams for clear transformations; loops when there are side effects, checked exceptions, or complex control flow. No streams with side effects in `map`/`filter`.
- Avoid `parallelStream()` unless measured; it uses the common pool.
- `equals`/`hashCode` consistent (records do this for you); `Comparable` consistent with equals.

## Concurrency

- Java 21 **virtual threads** for blocking I/O workloads (`Executors.newVirtualThreadPerTaskExecutor()`, Spring Boot `spring.threads.virtual.enabled=true`). On JDK 24+ (JEP 491) `synchronized` no longer pins virtual threads; native frames that call back into blocking Java still do, so watch the `jdk.VirtualThreadPinned` JFR event. Before JDK 24, prefer `ReentrantLock` around blocking I/O.
- Structured concurrency: `StructuredTaskScope` is still a preview API (needs `--enable-preview` at compile and run time) in JDK 25 (JEP 505) and JDK 26 (JEP 525), and JDK 27 per InfoQ; JEP 543 finalizes it in JDK 28 (GA planned March 2027), and API details changed between previews. Do not use it in production code on 25 LTS; use `CompletableFuture` with explicit executors and timeouts (`orTimeout`) or the virtual-thread executor pattern in `references/examples.md`. `ScopedValue` is final in JDK 25 (JEP 506).
- Immutable objects and `java.util.concurrent` types (`ConcurrentHashMap`, `AtomicLong`) over manual synchronization.
- Never share `SimpleDateFormat` or other non-thread-safe objects; use `java.time`.
- Use `java.time` (`Instant`, `OffsetDateTime`, `ZoneId`) exclusively; inject a `Clock`.

## Spring Boot conventions

- Spring Boot 4.x (Spring Framework 7, JSpecify null-safety, Java 17 minimum, Java 25 supported) for new services; Boot 3.x only while a migration is scheduled. Read the migration guide before upgrading.
- Constructor injection only (no field `@Autowired`); `final` dependencies. Records bind as `@ConfigurationProperties` without `@ConstructorBinding` when they have a single constructor.
- Layers by feature package: controller (HTTP only), service (transactions, use cases), repository (data), domain (logic).
- Configuration with `@ConfigurationProperties` records, validated (`@Validated`), no scattered `@Value`.
- Request DTOs validated with Jakarta Bean Validation (`@Valid`, `@NotNull`, `@Size`); never bind entities directly to requests (mass assignment).
- `@Transactional` on service methods, not controllers or repositories; understand proxy limitations (self-invocation bypasses it); read-only transactions for queries.
- Actuator for health, metrics (Micrometer) and readiness; secure actuator endpoints.
- Spring Security: deny by default, method security for object-level checks, CSRF on for cookie sessions, stateless JWT resource server for APIs.

## JPA / Hibernate pitfalls

- N+1 queries: use fetch joins, entity graphs or DTO projections; enable Hibernate statistics in tests to assert query counts.
- `FetchType.LAZY` for associations by default; never `EAGER` on collections.
- No Open Session in View (`spring.jpa.open-in-view=false`).
- Equals/hashCode on entities based on a stable business key or ID with care; never on mutable collections.
- Use Flyway or Liquibase for schema; `ddl-auto=validate` in all non-local environments.
- Bulk operations with JDBC/`@Modifying` queries, not entity loops.

## Logging

- SLF4J API with Logback (JSON encoder) or Log4j2; parameterized messages: `log.info("invoice issued invoiceId={}", id)`.
- Never log secrets, tokens or unmasked personal data; MDC for request and trace IDs.
- Do not log and rethrow.

## Testing

- JUnit 5 with descriptive `@DisplayName` or method names; `@ParameterizedTest` with `@MethodSource`/`@CsvSource`.
- AssertJ fluent assertions; Mockito only at boundaries (`@ExtendWith(MockitoExtension.class)`), strict stubs.
- Slice tests (`@WebMvcTest`, `@DataJpaTest`) for focused integration; `@SpringBootTest` sparingly.
- Testcontainers for Postgres, Kafka, Redis; reuse containers across tests for speed.
- ArchUnit tests for layer dependencies and package cycles.

## Performance

- Profile with JFR and async-profiler; benchmark with JMH.
- Avoid boxing in hot loops; size collections; reuse `ObjectMapper`/`HttpClient` instances (thread-safe).
- Tune JVM in containers with `-XX:MaxRAMPercentage` rather than fixed `-Xmx`; choose G1 or ZGC for latency-sensitive services.

## Security

- Parameterized queries (JPA parameters, `JdbcTemplate` with `?`), never string concatenation into JPQL/SQL.
- No Java native deserialization of untrusted data; Jackson without default typing; `FAIL_ON_UNKNOWN_PROPERTIES` deliberate.
- XML parsers with DTDs disabled.
- `SecureRandom` for tokens; `MessageDigest` SHA-256+; passwords with Spring Security `Argon2PasswordEncoder` or `BCryptPasswordEncoder`.
- Keep Spring Boot and dependencies patched (Log4Shell-class risks); scan in CI.

## Review checklist

- [ ] Spotless, Error Prone/NullAway, SpotBugs, Checkstyle clean; tests pass.
- [ ] Records/sealed types used for data and closed hierarchies; immutability by default.
- [ ] No `null` returns for collections or not-found; `Optional` used correctly.
- [ ] Exceptions preserve causes; centralized error mapping to `ProblemDetail`.
- [ ] Constructor injection; transactions at service layer; no entity binding from requests.
- [ ] No N+1 queries; `open-in-view` off; migrations via Flyway/Liquibase.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Field injection is shorter." | It hides dependencies and blocks immutability and testing. Use constructors. |
| "EAGER fetching avoids LazyInitializationException." | It loads half the database. Fetch what each use case needs. |
| "Catching Exception is safer." | It swallows bugs. Catch specific exceptions you can handle. |
| "Lombok everywhere saves time." | Records cover most cases now; limit Lombok to what records cannot do. |
