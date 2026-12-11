# Go Patterns and Examples

## 1. main.go wiring with graceful shutdown

```go
func main() {
    if err := run(); err != nil {
        slog.Error("fatal", "err", err)
        os.Exit(1)
    }
}

func run() error {
    ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
    defer stop()

    cfg, err := config.Load()
    if err != nil {
        return fmt.Errorf("load config: %w", err)
    }
    logger := slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: cfg.LogLevel}))

    pool, err := pgxpool.New(ctx, cfg.DatabaseURL)
    if err != nil {
        return fmt.Errorf("connect db: %w", err)
    }
    defer pool.Close()

    svc := order.NewService(order.NewPostgresRepo(pool), time.Now)
    mux := http.NewServeMux()
    order.RegisterRoutes(mux, svc, logger)

    srv := &http.Server{
        Addr:              ":" + cfg.Port,
        Handler:           middleware.Chain(mux, middleware.Recover(logger), middleware.RequestID, middleware.Log(logger)),
        ReadHeaderTimeout: 5 * time.Second,
        ReadTimeout:       15 * time.Second,
        WriteTimeout:      30 * time.Second,
        IdleTimeout:       60 * time.Second,
    }

    errCh := make(chan error, 1)
    go func() {
        logger.Info("listening", "addr", srv.Addr)
        if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
            errCh <- err
        }
        close(errCh)
    }()

    select {
    case err := <-errCh:
        return err
    case <-ctx.Done():
    }
    shutdownCtx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
    defer cancel()
    return srv.Shutdown(shutdownCtx)
}
```

## 2. Handler with validation and error mapping

```go
func (h *Handler) createRefund(w http.ResponseWriter, r *http.Request) {
    r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
    var req createRefundRequest
    dec := json.NewDecoder(r.Body)
    dec.DisallowUnknownFields()
    if err := dec.Decode(&req); err != nil {
        writeProblem(w, http.StatusBadRequest, "INVALID_JSON", "Malformed request body")
        return
    }
    if err := req.Validate(); err != nil {
        writeProblem(w, http.StatusUnprocessableEntity, "VALIDATION_FAILED", err.Error())
        return
    }
    p := auth.PrincipalFrom(r.Context())
    refund, err := h.svc.Refund(r.Context(), p.TenantID, r.PathValue("id"))
    switch {
    case errors.Is(err, order.ErrNotFound):
        writeProblem(w, http.StatusNotFound, "ORDER_NOT_FOUND", "Order not found")
    case errors.Is(err, order.ErrRefundWindowExpired):
        writeProblem(w, http.StatusConflict, "REFUND_WINDOW_EXPIRED", "Refund window has expired")
    case err != nil:
        h.log.ErrorContext(r.Context(), "refund failed", "err", err)
        writeProblem(w, http.StatusInternalServerError, "INTERNAL", "Unexpected error")
    default:
        writeJSON(w, http.StatusCreated, refund)
    }
}
```

## 3. Transaction helper

```go
func WithTx(ctx context.Context, pool *pgxpool.Pool, fn func(pgx.Tx) error) (err error) {
    tx, err := pool.BeginTx(ctx, pgx.TxOptions{})
    if err != nil {
        return fmt.Errorf("begin tx: %w", err)
    }
    defer func() {
        if p := recover(); p != nil {
            _ = tx.Rollback(ctx)
            panic(p)
        }
        if err != nil {
            if rbErr := tx.Rollback(ctx); rbErr != nil {
                err = errors.Join(err, fmt.Errorf("rollback: %w", rbErr))
            }
            return
        }
        err = tx.Commit(ctx)
    }()
    return fn(tx)
}
```

## 4. Table-driven test

```go
func TestRefundWindow(t *testing.T) {
    t.Parallel()
    now := time.Date(2026, 12, 11, 0, 0, 0, 0, time.UTC)
    tests := []struct {
        name    string
        placed  time.Time
        wantErr error
    }{
        {"same day", now, nil},
        {"day 30", now.AddDate(0, 0, -30), nil},
        {"day 31", now.AddDate(0, 0, -31), order.ErrRefundWindowExpired},
    }
    for _, tc := range tests {
        t.Run(tc.name, func(t *testing.T) {
            t.Parallel()
            repo := order.NewMemoryRepo(order.Order{ID: "o1", TenantID: "t1", PlacedAt: tc.placed})
            svc := order.NewService(repo, func() time.Time { return now })
            _, err := svc.Refund(context.Background(), "t1", "o1")
            if !errors.Is(err, tc.wantErr) {
                t.Fatalf("Refund() error = %v, want %v", err, tc.wantErr)
            }
        })
    }
}
```

## 5. Fuzz test

```go
func FuzzParseAmount(f *testing.F) {
    for _, s := range []string{"0", "12.50", "-1", "1e9", ""} {
        f.Add(s)
    }
    f.Fuzz(func(t *testing.T, s string) {
        a, err := ParseAmount(s)
        if err != nil {
            return
        }
        if back := a.String(); mustParse(t, back) != a {
            t.Fatalf("roundtrip mismatch: %q to %v to %q", s, a, back)
        }
    })
}
```

## 6. Anti-patterns

| Anti-pattern | Fix |
| --- | --- |
| `log.Fatal` in library code | Return the error |
| Returning interfaces from constructors | Return concrete `*Service` |
| `time.Sleep` for synchronization in tests | Channels, `sync.WaitGroup`, polling with deadline |
| Naked returns in long functions | Explicit returns |
| `init()` with side effects (DB connections, flags) | Explicit wiring in `main` |
| Embedding mutex in exported struct | Unexported field `mu sync.Mutex` |
| Ignoring `rows.Err()` | Check after the loop |
| `interface{}`/`any` parameters for convenience | Concrete types or generics |
| Global mutable state | Inject dependencies |
| Copying structs containing `sync.Mutex` | Pass pointers; `go vet` copylocks |
