---
name: ccs-concurrency-parallelism
description: Concurrency standard - threads vs async vs processes, races, deadlocks, cancellation, backpressure, leaks, distributed locks. Use for concurrent or parallel code.
---

# Concurrency and Parallelism

Concurrency bugs are rare in tests and common in production. They depend on timing, load and hardware, so prevent them by design and catch them with tools. Runnable language patterns: `references/concurrency-patterns.md`. For memory leaks and profiling see `ccs-profiling`; for distributed messaging see `ccs-messaging-queues`.

## When to use

- Code that runs on multiple threads, goroutines, async tasks, processes, or service instances.
- Shared mutable state: caches, counters, connection pools, singletons, in-memory queues.
- Workers, schedulers, consumers, background jobs, fan-out and fan-in.
- Hangs, deadlocks, flaky tests, intermittent wrong results, CPU spikes, or growing thread/goroutine/task counts.

## Choose the model first

| Workload | Model | Examples |
| --- | --- | --- |
| Many waiting I/O operations (HTTP, DB, queues) | Async I/O or lightweight threads | `asyncio`, Node.js, goroutines, Java virtual threads, .NET `async`, Tokio, Kotlin coroutines |
| CPU-bound computation | Parallelism across cores | `ProcessPoolExecutor`, core-sized thread pools, Rayon, goroutines with `GOMAXPROCS` |
| Independent stateful entities | Actors or one owner per state | Akka/Pekko, Erlang/Elixir, Orleans, a goroutine owning a map |
| Pipelines | Channels or queues with bounded buffers | Go channels, `asyncio.Queue(maxsize)`, `BlockingQueue`, Kafka between services |
| Work across machines | Distributed queues and idempotent consumers | See `ccs-messaging-queues` |

Principle: **share nothing by default.** Prefer immutable data, message passing and single ownership. Shared mutable state is the exception, kept small, encapsulated, and protected by one clear mechanism.

## Race conditions

- A **data race** is unsynchronised concurrent access to the same memory where at least one access is a write. It is undefined behaviour in C, C++ and unsafe Rust; in Go, races on multi-word values (slices, strings, interfaces) can corrupt memory; in Java and C# it yields stale or torn values.
- A **race condition** is a correctness bug caused by timing, even without data races: check-then-act, read-modify-write, and time-of-check to time-of-use (TOCTOU).

| Pattern | Broken | Fixed |
| --- | --- | --- |
| Read-modify-write counter | `count += 1` from many threads | Atomic increment, lock, or single-owner goroutine |
| Check-then-act on a map or cache | `if key not in cache: cache[key] = load()` | Atomic `computeIfAbsent` / `LoadOrStore` / `setdefault` with single-flight loading |
| Check-then-act in the database | `SELECT` balance, then `UPDATE` | Conditional `UPDATE ... WHERE balance >= :x`, unique constraints, `SELECT ... FOR UPDATE`, or optimistic version check (see `ccs-database-design`) |
| Async interleaving | `await` between read and write of shared state in an event loop | Keep read-modify-write free of `await`, or use `asyncio.Lock` |

Further patterns (file TOCTOU, lazy initialisation, collection modified while iterating) are in `references/leaks-and-detection.md`.

**Async code is concurrent too**: every `await` is a point where other tasks run. Single-threaded event loops avoid data races but not race conditions.

## Locks and synchronisation

- Keep critical sections small: no I/O, network calls or callbacks into unknown code while holding a lock.
- One lock protects one clearly documented set of fields (`// guarded by mu`). Never protect the same data with different locks.
- Prefer higher-level primitives: concurrent maps, atomics, channels, `ConcurrentHashMap.compute`, `Interlocked`, `std::atomic`, `ReentrantReadWriteLock` or `RWMutex` for read-heavy data (only after measuring).
- Release locks on every path: `with`, `defer`, `try/finally`, `using`, RAII.
- Never hold a blocking lock across an `await` (use async-aware locks), and do not call blocking code from async code.
- Do not use `volatile` or atomics instead of a lock when an invariant spans several fields.

### Deadlock, livelock and starvation

- Deadlock needs four conditions together: mutual exclusion, hold and wait, no preemption, circular wait. Break circular wait with a **global lock order** (for example by account ID), and document it.
- Use timeouts on lock acquisition where the language allows (`tryLock(timeout)`, `asyncio.wait_for`), and report rather than retry forever.
- Avoid nested locks; otherwise acquire all at once in a defined order (`std::scoped_lock`).
- Thread-pool deadlock: a task waiting on another task submitted to the same bounded pool. Use separate pools or structured concurrency.
- Database deadlocks: update rows in a consistent order; retry the transaction on deadlock.
- Livelock: retries in lockstep; add jitter. Starvation: use fair queues where latency matters.

### Memory visibility and safe publication

Publish shared objects only through locks, atomics, `volatile`/`final` fields, thread-safe queues or channels; prefer immutable objects; never let `this` escape a constructor; use the language's lazy-initialisation primitive, not hand-rolled double-checked locking. Detail in `references/leaks-and-detection.md`.

## Pools, queues and backpressure

- **Bound everything**: thread pools, task queues, channels, in-flight requests, connection pools, and fan-out width. Unbounded queues turn overload into memory exhaustion.
- Pool sizing starting points (then measure): CPU-bound = cores (or plus one); I/O-bound blocking threads = `cores x (1 + wait time / compute time)` capped by downstream limits; connection pools sized to what the database can handle across all instances, not per thread.
- Apply backpressure: when full, block the producer with a timeout or shed load with a clear error (429/503); never silently drop work unless documented.
- Limit concurrency per downstream dependency with semaphores or bulkheads so one slow dependency cannot exhaust all workers.

## Cancellation, timeouts and structured concurrency

- Every blocking or remote operation has a timeout. Every long operation is cancellable (context, `CancellationToken`, `AbortSignal`, `stop_token`, task cancellation).
- **Structured concurrency**: child tasks are started inside a scope that waits for them and cancels siblings on failure (`asyncio.TaskGroup`, `errgroup.WithContext`, Kotlin `coroutineScope`, `StructuredTaskScope` (preview until JDK 28), Trio nurseries; Tokio `JoinSet` aborts its tasks when dropped but does not wait for them, so await `join_all` or call `abort_all` explicitly). No fire-and-forget tasks without an owner.
- Propagate cancellation; do not swallow it (`CancellationException` in Kotlin, `asyncio.CancelledError`, `OperationCanceledException`).
- Graceful shutdown: stop intake, finish or checkpoint in-flight work within a deadline, then close resources.

## Idempotency and retries

- Assume any operation can run twice (retries, redelivery, double clicks, failovers). Make side effects idempotent with idempotency keys, unique constraints, upserts and dedupe tables (see `ccs-api-design`, `ccs-messaging-queues`).
- Retry only transient errors, with exponential backoff, jitter, a maximum attempt count and an overall deadline. Retrying non-idempotent operations without a key causes duplicates.
- Avoid retry storms: retry budgets, circuit breakers, and no retries at multiple layers for the same call.

## Distributed concurrency

Multiple instances of a service are concurrent processes without shared memory:

- In-process locks do not protect shared resources across instances. Use the database (constraints, row locks, optimistic version columns), or a lease-based lock service.
- Distributed locks need **leases with expiry** and **fencing tokens**: the protected resource rejects writes with an older token, so a paused process that lost its lease cannot corrupt data.
- Leader election through the platform (Kubernetes Lease, etcd, ZooKeeper), not ad hoc.
- Scheduled jobs on multiple replicas need one runner (leader election, `SELECT ... FOR UPDATE SKIP LOCKED` claims, or `concurrencyPolicy: Forbid`) and idempotent jobs. Never order events across hosts by wall clock; use sequence numbers, versions or database time. Cache stampede protection and clock details are in `references/leaks-and-detection.md`.

## Leaks and detection

Common leaks: goroutines, threads or tasks blocked forever; timers and listeners never cancelled; busy loops; retry storms; unclosed handles on error paths; unbounded queues and caches. Prevent with contexts, timeouts, structured concurrency, `finally`/`defer`/context managers, and TTL or LRU bounds. Run a race detector (`go test -race`, ThreadSanitizer, `loom`, jcstress) and a leak check (`goleak`) in CI where available. Monitor goroutine/thread/task counts, file descriptors, pool wait time, event loop lag and queue depths, and alert on sustained growth (see `ccs-monitoring-alerting`, `ccs-profiling`).

Testing practices:
- Run concurrency-sensitive tests many times and in parallel (`go test -race -count=100`).
- Force interleavings with barriers and latches, not sleeps; inject clocks and schedulers.
- Assert invariants: final counts, no duplicates, no lost updates, no deadlock within a timeout.
- Load and soak tests reveal leaks (see `ccs-quality-assurance`).

The full leak table and the detection tool table (per language) are in `references/leaks-and-detection.md`.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It is only read concurrently." | Until someone adds a write. Make the type immutable or document and enforce the synchronisation. |
| "Python has the GIL, so no races." | The GIL does not make `count += 1` or check-then-act atomic, and free-threaded builds remove it. |
| "An unbounded queue never loses work." | It loses everything when the process runs out of memory. Bound it and apply backpressure. |
| "A distributed lock with a TTL is enough." | Without fencing tokens, a paused holder can still write after its lease expired. |
| "Just add a sleep to fix the flaky test." | Sleeps hide races and slow the suite. Synchronise explicitly. |

## Verification checklist

- [ ] Concurrency model chosen deliberately; shared mutable state minimised, documented and protected by one mechanism.
- [ ] No check-then-act or read-modify-write without atomicity; database invariants enforced by constraints or conditional updates.
- [ ] Locks are short, ordered, released on all paths, and never held across I/O or `await`.
- [ ] All pools, queues, channels and fan-outs are bounded with backpressure.
- [ ] Every blocking or remote call has a timeout; tasks are owned by a structured scope and cancellable; shutdown is graceful.
- [ ] Retried operations are idempotent; retries use backoff, jitter and limits.
- [ ] Multi-instance safety: database-level guarantees, leases with fencing tokens, single runner for scheduled jobs.
- [ ] Race detector or sanitizer runs in CI where available; leak checks (goroutine, thread, fd) in tests; production metrics for counts and lag.
