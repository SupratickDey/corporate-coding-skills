---
name: ccs-go
description: Go standard - modules, gofmt, golangci-lint, errors, context, goroutines, testing, race detector. Use when writing or reviewing Go.
---

# Go Standard

Simple, explicit, concurrent-safe Go. Effective Go, Go Code Review Comments and the Google and Uber style guides are the foundation. More patterns are in `references/go-patterns.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | One of the two supported releases (1.27 and 1.26 as of 2026-12; each is supported until two newer ones exist); `go` and `toolchain` directives in `go.mod`; CI pins the same version so `gofmt` output (1.27 changed alignment logic) does not drift |
| Format | `gofmt` (via `goimports` or `gofumpt`); non-negotiable |
| Lint | `golangci-lint` v2 (v2 config format; v2.16.0 is current and supports Go 1.27; `gosimple` and `stylecheck` are merged into `staticcheck`) with: `govet`, `staticcheck`, `errcheck`, `ineffassign`, `unused`, `gosec`, `revive`, `errorlint`, `bodyclose`, `noctx`, `sqlclosecheck`, `contextcheck`, `gocritic`, `misspell`, `nilerr`, `prealloc` |
| Vulnerabilities | `govulncheck ./...` in CI |
| Tests | `go test -race -shuffle=on -count=1 ./...` |
| Build | `CGO_ENABLED=0 go build -trimpath` for static binaries |

## Project layout

```
service/
  go.mod
  cmd/
    api/main.go          # wiring only: config, logger, dependencies, server
    worker/main.go
  internal/              # not importable by other modules
    order/               # package by domain, not by layer
      order.go           # types and business rules
      service.go
      postgres.go        # repository implementation
      http.go            # handlers
      order_test.go
    platform/            # cross-cutting: config, logging, db, httpserver
  migrations/
  api/openapi.yaml
```

- Package by domain feature, not by technical layer (`internal/order`, not `internal/models`, `internal/controllers`).
- `pkg/` only for code genuinely intended for external import.
- No `util`, `common`, `helpers`, `base` packages.
- Keep `main` thin; everything testable lives in `internal`.

## Naming

- `MixedCaps`/`mixedCaps`; no underscores. Exported names start uppercase.
- Initialisms keep case: `ID`, `URL`, `HTTP`, `JSON` (`userID`, `ServeHTTP`, `parseURL`).
- Package names: short, lowercase, singular, no stutter (`order.Service`, not `order.OrderService`).
- Short names for short scopes (`i`, `r`, `w`, `ctx`); descriptive for package-level identifiers.
- Receivers: one or two letters, consistent across methods (`func (s *Service)`).
- Interfaces describing one method end in `-er` (`Reader`, `Notifier`).
- Getters without `Get` prefix (`Owner()`, `SetOwner()`).

## Interfaces

- Define interfaces in the **consumer** package, small (one to three methods), only when you need abstraction (testing, multiple implementations).
- Accept interfaces, return concrete types.
- Do not create an interface for every struct "for mocking".
- Compile-time assertion when implementing an important interface: `var _ http.Handler = (*Server)(nil)`.

## Errors

- Errors are values; return them as the last result. Check every error. Never `_ =` an error without a comment explaining why.
- Wrap with context using `%w`: `return fmt.Errorf("load order %s: %w", id, err)`. Message is lowercase, no punctuation, describes the operation.
- Inspect with `errors.Is` (sentinels) and `errors.As` (types; Go 1.26 adds the generic `errors.AsType`). Never compare error strings.
- Sentinel errors for expected conditions: `var ErrNotFound = errors.New("order: not found")`.
- Custom error types when callers need structured data.
- Handle each error once: either log it or return it, not both.
- `panic` only for programmer errors that cannot be handled (impossible states, init failures in `main`). Never panic across package boundaries for expected errors. Recover in HTTP middleware to return 500 and log.

```go
func (s *Service) Refund(ctx context.Context, tenantID, orderID string) (Refund, error) {
    o, err := s.orders.Get(ctx, tenantID, orderID)
    if errors.Is(err, ErrNotFound) {
        return Refund{}, ErrNotFound
    }
    if err != nil {
        return Refund{}, fmt.Errorf("get order %s: %w", orderID, err)
    }
    if s.now().Sub(o.PlacedAt) > s.refundWindow {
        return Refund{}, ErrRefundWindowExpired
    }
    return o.NewRefund(), nil
}
```

## Context

- `ctx context.Context` is the first parameter of every function that does I/O or may block. Never store it in a struct.
- Propagate the request context; derive timeouts with `context.WithTimeout` and always `defer cancel()`.
- Respect cancellation in loops and long operations (`select` on `ctx.Done()`).
- Context values only for request-scoped metadata (trace IDs, auth principal), with unexported key types. Never for optional parameters.

## Concurrency

- Do not start a goroutine without knowing how it stops. Every goroutine has an owner responsible for its lifetime.
- Prefer `golang.org/x/sync/errgroup` with context for fan-out; set limits with `g.SetLimit(n)`.
- Protect shared state with `sync.Mutex` (keep critical sections small) or confine it to one goroutine and communicate with channels.
- Channels: the sender closes; never close from the receiver; document buffering decisions.
- Use `sync.Once`, `sync.WaitGroup`, `atomic` types appropriately; `sync.Map` only for its specific use cases. Go 1.25 adds `wg.Go(func() {...})`, which pairs Add and Done for you (`f` must not panic), and a `go vet` check for misplaced `wg.Add`.
- Always run tests with `-race`.
- Graceful shutdown: listen for `SIGINT`/`SIGTERM` via `signal.NotifyContext`, call `server.Shutdown(ctx)` with a deadline, drain workers.

```go
g, ctx := errgroup.WithContext(ctx)
g.SetLimit(8)
results := make([]Rate, len(currencies))
for i, c := range currencies {
    g.Go(func() error {
        r, err := client.Rate(ctx, c)
        if err != nil {
            return fmt.Errorf("rate %s: %w", c, err)
        }
        results[i] = r
        return nil
    })
}
if err := g.Wait(); err != nil {
    return nil, err
}
```

(Go 1.22+ gives each loop iteration its own variable, so capturing `i` and `c` is safe, but only when the `go` directive in `go.mod` is 1.22 or higher.)

## HTTP

- Servers: set `ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout`, and `MaxHeaderBytes`. Use `http.MaxBytesReader` for bodies.
- Use the Go 1.22+ `http.ServeMux` patterns (`mux.HandleFunc("GET /orders/{id}", h)`) or a light router (chi). Avoid heavy frameworks unless already standard in the repo.
- Clients: never use `http.DefaultClient` for production calls; create a client with `Timeout` and a tuned `Transport`; always `defer resp.Body.Close()` and drain bodies you do not read.
- Middleware for recovery, request IDs, logging, tracing (otelhttp), auth. For browser-facing state-changing endpoints use `http.CrossOriginProtection` (Go 1.25), which rejects cross-origin non-safe requests via Fetch metadata. Reverse proxies use `httputil.ReverseProxy.Rewrite`; `Director` is deprecated since 1.26. Build dial addresses with `net.JoinHostPort`, not `Sprintf("%s:%d")` (vet `hostport`).
- Decode JSON with `json.NewDecoder(r.Body)`, `DisallowUnknownFields()` where strictness matters, then validate. Since Go 1.27 `encoding/json` is backed by v2, which rejects invalid UTF-8 and duplicate object names; keep a test with such inputs when upgrading.

## Logging

- `log/slog` with a JSON handler in production. Pass `*slog.Logger` as a dependency; add attributes with `logger.With(...)`.
- `logger.ErrorContext(ctx, "capture payment", "order_id", id, "err", err)`.
- No `log.Fatal` outside `main`; no `fmt.Println` for logs.

## Database

- `database/sql` with `pgx` stdlib or `pgxpool` directly; `sqlc` for type-safe queries is recommended; ORMs (GORM, ent) only if already standard.
- Always `QueryContext`/`ExecContext`; parameterized (`$1`); `defer rows.Close()` and check `rows.Err()`.
- Configure pool limits (`SetMaxOpenConns`, `SetMaxIdleConns`, `SetConnMaxLifetime`).
- Transactions with a helper that commits or rolls back on all paths.

## Generics

Use type parameters when they remove real duplication across types (collections, algorithms). Do not use them to emulate inheritance or for single-use code. Prefer interfaces for behaviour.

## Testing

- Table-driven tests with `t.Run(tc.name, ...)`, `t.Parallel()` where safe.
- Standard library `testing` plus `go-cmp` (`cmp.Diff`) for comparisons; testify is acceptable if the repo already uses it.
- `httptest.NewServer` / `httptest.NewRecorder` for HTTP; Testcontainers for Postgres/Redis.
- `t.Helper()` in helpers, `t.Cleanup()` for teardown, `t.Setenv()` for env.
- Native fuzzing (`func FuzzParse(f *testing.F)`) for parsers and decoders.
- Benchmarks with `b.Loop()` (Go 1.24+) or `b.N`, compare with `benchstat`.
- Golden files under `testdata/` with an `-update` flag.

## Performance

- Profile with `pprof` before optimizing.
- Preallocate slices and maps when the size is known (`make([]T, 0, n)`).
- Avoid unnecessary allocations in hot paths (`strings.Builder`, reuse buffers, `sync.Pool` only with evidence).
- Pass large structs by pointer; small ones by value.
- Beware of `defer` in tight loops and of goroutine-per-item without limits.

## Security

- `gosec` and `govulncheck` clean.
- `crypto/rand` for secrets; `crypto/subtle` for comparisons; never `math/rand` for security.
- `html/template` (auto-escaping) for HTML, never `text/template`.
- `exec.CommandContext(ctx, name, args...)` without a shell.
- `os.Root` (1.24+) or careful `filepath` checks for user-controlled paths.
- TLS: never `InsecureSkipVerify: true`; set `MinVersion: tls.VersionTLS12`.

## Review checklist

- [ ] `gofmt`, `golangci-lint`, `govulncheck` clean; `go test -race` passes.
- [ ] Every error checked, wrapped with context, handled once.
- [ ] `context.Context` first parameter for I/O; timeouts and cancellation respected.
- [ ] Every goroutine has a clear owner and exit path; shared state protected.
- [ ] HTTP servers and clients have timeouts; bodies closed.
- [ ] Interfaces small and consumer-defined; no stutter in names.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "`if err != nil` is verbose, I will skip this one." | Unchecked errors are silent corruption. errcheck will block it anyway. |
| "I will just spawn a goroutine for it." | Unowned goroutines leak and race. Use errgroup with a limit and a context. |
| "`http.DefaultClient` is fine." | It has no timeout; one slow upstream will exhaust your service. |
| "An interface for every struct helps testing." | It adds indirection everywhere. Define small interfaces where they are consumed. |
