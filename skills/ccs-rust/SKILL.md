---
name: ccs-rust
description: Rust coding standard - Cargo workspaces, rust-toolchain pinning, rustfmt and clippy (pedantic where sensible), naming per RFC 430, ownership and borrowing idioms, error handling with thiserror and anyhow, Result and Option combinators, traits and generics, unsafe code policy, async with Tokio, concurrency, API design per Rust API Guidelines, logging with tracing, testing (unit, integration, doc tests, proptest, insta), cargo audit and cargo deny, and performance. Use when writing, reviewing, refactoring or setting up Rust crates, services, CLIs or Rust CI.
---

# Rust Standard

Safe, explicit, idiomatic Rust. The Rust API Guidelines, the Rust Book and Clippy are the foundation. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Toolchain | Stable, pinned in `rust-toolchain.toml` with `rustfmt` and `clippy` components; MSRV declared via `rust-version` in `Cargo.toml` for libraries |
| Edition | Latest (2024) for new crates |
| Format | `cargo fmt --check` |
| Lint | `cargo clippy --all-targets --all-features -- -D warnings`; enable `clippy::pedantic` selectively for libraries; workspace `[lints]` table |
| Tests | `cargo test` (or `cargo nextest`), doc tests, `proptest`, `insta` snapshots |
| Supply chain | `cargo audit`, `cargo deny check` (licences, advisories, duplicate versions, sources) |
| Docs | `cargo doc --no-deps` with `#![warn(missing_docs)]` for public crates |

Workspace lints example:

```toml
[workspace.lints.rust]
unsafe_code = "forbid"   # use "deny" in crates that need a reviewed #[allow(unsafe_code)] module
missing_docs = "warn"

[workspace.lints.clippy]
unwrap_used = "deny"
expect_used = "warn"
panic = "warn"
todo = "deny"
dbg_macro = "deny"
```

Each member crate opts in with `[lints] workspace = true` in its own `Cargo.toml`.

## Naming (RFC 430)

- `snake_case` for crates, modules, functions, variables; `PascalCase` for types, traits, enum variants; `SCREAMING_SNAKE_CASE` for constants and statics.
- Conversions: `as_` (cheap borrow), `to_` (expensive or owned conversion), `into_` (consumes self).
- Getters without `get_` prefix (`fn name(&self) -> &str`).
- Iterator methods `iter`, `iter_mut`, `into_iter`.
- Crate names without `-rs` suffix.

## Ownership and borrowing

- Accept borrowed types in parameters (`&str`, `&[T]`, `&Path`, `impl AsRef<Path>`); return owned types when creating new data.
- Clone deliberately, not to silence the borrow checker; restructure code (smaller scopes, splitting structs) first.
- Prefer iterators and slices over index loops.
- Use `Cow<'_, str>` when a function sometimes needs to allocate.
- Use `Arc` for shared ownership across threads, `Rc` only single-threaded; `Arc<Mutex<T>>` sparingly; prefer message passing or ownership transfer.

## Error handling

- Libraries: define error enums with `thiserror`; variants carry context; implement `std::error::Error` with sources.
- Applications and binaries: `anyhow::Result` with `.context("loading config")` / `.with_context(|| format!(...))` for rich chains.
- Never `unwrap()`/`expect()` on fallible operations in production paths. `expect` is acceptable for true invariants with a message explaining why it cannot fail, or in tests and examples.
- Use `?` to propagate; combinators (`map_err`, `ok_or_else`, `and_then`) for transformation.
- `panic!` only for unrecoverable programmer errors; document panics in a `# Panics` doc section.

```rust
#[derive(Debug, thiserror::Error)]
pub enum RefundError {
    #[error("order {0} not found")]
    NotFound(OrderId),
    #[error("refund window expired for order {0}")]
    WindowExpired(OrderId),
    #[error("storage error")]
    Storage(#[from] sqlx::Error),
}

pub async fn request_refund(repo: &impl OrderRepo, clock: &impl Clock, tenant: &TenantId, id: OrderId) -> Result<Refund, RefundError> {
    let order = repo.get(tenant, &id).await?.ok_or_else(|| RefundError::NotFound(id.clone()))?;
    if clock.now() - order.placed_at > chrono::Duration::days(30) {
        return Err(RefundError::WindowExpired(id));
    }
    Ok(order.new_refund())
}
```

## Types and API design

- Newtypes for IDs and units (`struct OrderId(String);`), with validation in constructors (`TryFrom`).
- Make invalid states unrepresentable with enums.
- Implement standard traits where meaningful: `Debug` (always), `Clone`, `PartialEq`/`Eq`, `Hash`, `Default`, `Display` for user-facing types, `From`/`TryFrom` for conversions, `serde::Serialize/Deserialize` behind a feature flag in libraries.
- Builder pattern for complex construction; `#[non_exhaustive]` on public enums and structs that may grow.
- Generics with trait bounds for zero-cost abstraction; `dyn Trait` when you need heterogeneity or smaller binaries. Avoid over-generic APIs.
- Keep public API minimal; `pub(crate)` by default.

## Unsafe code policy

- `#![forbid(unsafe_code)]` in application crates.
- Where `unsafe` is required (FFI, performance-critical code with evidence), isolate it in a small module with a safe API; every `unsafe` block has a `// SAFETY:` comment explaining the upheld invariants; run Miri and sanitizers in CI; require two reviewers.

## Async (Tokio)

- One runtime per process (`#[tokio::main]`); do not create runtimes inside libraries.
- Never block in async code: no `std::thread::sleep`, blocking I/O or heavy CPU; use `tokio::task::spawn_blocking` or `rayon` for CPU work.
- Timeouts with `tokio::time::timeout`; cancellation-safe `select!` branches (know which futures are cancel-safe).
- Bounded channels (`tokio::sync::mpsc::channel(n)`) for backpressure; `JoinSet` for structured task groups; propagate shutdown with `CancellationToken` (tokio-util).
- Do not hold a `std::sync::Mutex` guard across `.await`; use `tokio::sync::Mutex` only when you must hold across awaits.
- Web: axum (preferred) or actix-web; `tower` middleware for timeouts, rate limits, tracing; `sqlx` with compile-time checked queries or `sea-orm`/`diesel`; `reqwest` with timeouts.

## Logging and observability

- `tracing` with `tracing-subscriber` JSON output; `#[instrument(skip(secret_args))]` on important functions; OpenTelemetry via `tracing-opentelemetry`.
- Never log secrets; derive `Debug` manually or use `secrecy::SecretString` for sensitive fields.

## Testing

- Unit tests in a `#[cfg(test)] mod tests` in the same file; integration tests in `tests/`.
- Doc tests for public API examples (they are compiled and run).
- `proptest` for invariants; `insta` for snapshot tests of complex output; `rstest` for fixtures and parametrization.
- `tokio::test` for async; `wiremock` for HTTP; Testcontainers for databases.
- Fuzz parsers with `cargo fuzz`.

## Performance

- Measure with `criterion` benchmarks and `cargo flamegraph`.
- Release profile tuning (`lto = "thin"`, `codegen-units = 1` for final builds) only with measurements.
- Avoid unnecessary allocations (`with_capacity`, reuse buffers, `&str` over `String`), and unnecessary `clone`s of large data.
- Prefer iterators (they optimize well) and avoid premature `unsafe`.

## Security

- `cargo audit` and `cargo deny` gates; minimize dependencies and features (`default-features = false`).
- Validate all external input (serde with `deny_unknown_fields` where strict); bound sizes when deserializing.
- Use vetted crypto crates (`ring`, `rustls`, RustCrypto) and `rand::rng()` (a CSPRNG) or `getrandom::fill` for secrets; constant-time comparisons with `subtle`.
- Avoid integer overflow surprises: use `checked_*`/`saturating_*` for untrusted arithmetic; enable `overflow-checks` in release for safety-critical code.

## Review checklist

- [ ] `cargo fmt`, `clippy -D warnings`, tests, `cargo audit`, `cargo deny` clean.
- [ ] No `unwrap`/`expect` on fallible production paths; errors carry context.
- [ ] Borrowed parameters, owned returns; no clone-to-silence-borrowck.
- [ ] No `unsafe` or every block justified with `SAFETY` and tests under Miri.
- [ ] Async code never blocks; channels bounded; timeouts set.
- [ ] Public API documented with examples; traits implemented appropriately.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "`unwrap` is fine, it cannot fail." | Then use `expect` with the reason, or better, encode it in types. Unwraps are production panics. |
| "Clone it to make the borrow checker happy." | It hides design problems and costs performance. Restructure ownership first. |
| "A little unsafe for speed." | Prove the speedup with benchmarks, isolate it, document invariants, and test with Miri. |
