---
name: ccs-concurrency-parallelism
description: Concurrency and parallelism standard - choosing threads, async, processes, actors or channels; data races vs race conditions; atomicity, check-then-act and TOCTOU; locks, lock ordering and deadlock, livelock and starvation; memory visibility and safe publication; thread and connection pool sizing; bounded queues and backpressure; cancellation, timeouts and structured concurrency; idempotency and retries; distributed concurrency (optimistic locking, leases, fencing tokens); goroutine, thread, task, timer and CPU leaks (busy loops, retry storms, runaway timers); resource leaks; and detection and testing with race detectors, sanitizers, stress and deterministic tests. Use when writing or reviewing concurrent, parallel, async or multi-instance code, shared state, caches, schedulers, workers, locks, or when diagnosing hangs, deadlocks, intermittent failures, CPU spikes or growing thread and goroutine counts.
---

# Concurrency and Parallelism

Concurrency bugs are rare in tests and common in production. They depend on timing, load and hardware, so they must be prevented by design and caught by tools, not by hoping tests hit the bad interleaving. Language patterns with runnable examples are in `references/concurrency-patterns.md`. For memory leaks and profiling see `ccs-profiling`; for distributed messaging see `ccs-messaging-queues`.

## When to use

- Code that runs on multiple threads, goroutines, async tasks, processes, or service instances.
- Shared mutable state: caches, counters, connection pools, singletons, in-memory queues.
- Workers, schedulers, consumers, background jobs, fan-out and fan-in.
- Hangs, deadlocks, flaky tests, intermittent wrong results, CPU spikes, or growing thread, goroutine or task counts.

## Choose the model first

| Workload | Model | Examples |
| --- | --- | --- |
| Many waiting I/O operations (HTTP, DB, queues) | Async I/O or lightweight threads | Python `asyncio`, Node.js event loop, Go goroutines, Java virtual threads, .NET `async`, Rust Tokio, Kotlin coroutines |
| CPU-bound computation | Parallelism across cores | Processes (Python `ProcessPoolExecutor`), thread pools sized to cores (Java, .NET, C++), Rayon (Rust), goroutines with `GOMAXPROCS` |
| Independent stateful entities | Actors or one owner per state | Akka/Pekko, Erlang/Elixir processes, Orleans, a goroutine owning a map |
| Pipelines | Channels or queues with bounded buffers | Go channels, `asyncio.Queue(maxsize)`, `BlockingQueue`, Kafka between services |
| Work across machines | Distributed queues and idempotent consumers | See `ccs-messaging-queues` |

Principle: **share nothing by default.** Prefer immutable data, message passing and single ownership. Shared mutable state is the exception, kept small, encapsulated, and protected by one clear mechanism.

## Race conditions

- A **data race** is unsynchronised concurrent access to the same memory where at least one access is a write. It is undefined behaviour in C, C++ and unsafe Rust. In Go it is a bug with limited outcomes: word-sized reads see some written value, but races on multi-word values (slices, strings, interfaces) can corrupt memory. In Java and C# it produces stale or torn values.
- A **race condition** is a correctness bug caused by timing, even without data races: check-then-act, read-modify-write, and time-of-check to time-of-use (TOCTOU).

| Pattern | Broken | Fixed |
| --- | --- | --- |
| Read-modify-write counter | `count += 1` from many threads | Atomic increment, lock, or single-owner goroutine |
| Check-then-act on a map or cache | `if key not in cache: cache[key] = load()` | Atomic `computeIfAbsent` / `LoadOrStore` / `setdefault` with single-flight loading |
| Check-then-act in the database | `SELECT` balance, then `UPDATE` | Conditional `UPDATE ... WHERE balance >= :x`, unique constraints, `SELECT ... FOR UPDATE`, or optimistic version check (see `ccs-database-design`) |
| File TOCTOU | `if not exists(path): open(path, "w")` | Open with exclusive create (`O_CREAT|O_EXCL`, mode `"x"`), atomic rename for replacement |
| Lazy initialisation | Unsynchronised `if instance is None: instance = Create()` | Language-provided once primitives (`sync.Once`, `Lazy<T>`, `lazy` in Kotlin, holder idiom); in Python, a `threading.Lock` around the check (`functools.cache` can call the function more than once on concurrent first calls) |
| Collection modified while iterating | Another thread appends while one iterates | Copy-on-write snapshot, concurrent collections, or lock both sides |
| Async interleaving | `await` between read and write of shared state in an event loop | Keep read-modify-write free of `await`, or use `asyncio.Lock` |

**Async code is concurrent too**: every `await` is a point where other tasks run. Single-threaded event loops avoid data races but not race conditions.

## Locks and synchronisation

- Keep critical sections small: no I/O, no network calls, no callbacks into unknown code while holding a lock.
- One lock protects one clearly documented set of fields (`// guarded by mu`). Never protect the same data with different locks.
- Prefer higher-level primitives: concurrent maps, atomics, channels, `ConcurrentHashMap.compute`, `Interlocked`, `std::atomic`, `ReentrantReadWriteLock` or `RWMutex` for read-heavy data (only after measuring).
- Release locks on every path: `with`, `defer`, `try/finally`, `using`, RAII guards.
- Never hold a blocking lock across an `await` (use async-aware locks), and do not call blocking code from async code.
- Do not use `volatile` (Java, C#) or atomics as a substitute for locking when an invariant spans several fields.

### Deadlock, livelock and starvation

- Deadlock needs four conditions together: mutual exclusion, hold and wait, no preemption, circular wait. Break circular wait with a **global lock order** (for example by account ID), and document it.
- Use timeouts on lock acquisition where the language allows (`tryLock(timeout)`, `asyncio.wait_for`), and report rather than retry forever.
- Avoid nested locks; when needed, acquire all at once in a defined order (`std::scoped_lock` in C++).
- Thread-pool deadlock: a task waiting on another task submitted to the same bounded pool. Use separate pools or structured concurrency.
- Database deadlocks: update rows in a consistent order and retry the transaction on deadlock errors.
- Livelock: retries in lockstep. Add jitter. Starvation: unfair locks or priority scheduling; use fair queues where latency matters.

### Memory visibility and safe publication

- Without synchronisation, a write in one thread may never be seen by another, or be seen out of order. Publish shared objects through locks, atomics, `volatile`/`final` fields (Java), thread-safe queues, or channels.
- Immutable objects (all fields final or read-only, constructed fully before sharing) are safe to share without locks.
- Do not let `this` escape from a constructor (registering listeners or starting threads in constructors).
- Double-checked locking is correct only with the language's memory model rules (for example `volatile` in Java); prefer the language's lazy-initialisation primitive.

## Pools, queues and backpressure

- **Bound everything**: thread pools, task queues, channels, in-flight requests, connection pools, and fan-out width. Unbounded queues turn overload into memory exhaustion.
- Pool sizing starting points (then measure):
  - CPU-bound: number of cores (or cores plus one).
  - I/O-bound with blocking threads: `cores x (1 + wait time / compute time)`, capped by downstream limits.
  - Connection pools: sized to what the database or service can handle across all instances, not per-thread.
- Apply backpressure: when a queue is full, block the producer with a timeout, shed load with a clear error (429/503), or slow intake; never silently drop work unless that is the documented policy.
- Limit concurrency per downstream dependency with semaphores or bulkheads so one slow dependency cannot exhaust all workers.

## Cancellation, timeouts and structured concurrency

- Every blocking or remote operation has a timeout. Every long operation is cancellable (context, `CancellationToken`, `AbortSignal`, `stop_token`, task cancellation).
- **Structured concurrency**: child tasks are started inside a scope that waits for them and cancels siblings on failure (`asyncio.TaskGroup`, `errgroup.WithContext`, Kotlin `coroutineScope`, `StructuredTaskScope` (preview until JDK 28), Trio nurseries; Tokio `JoinSet` aborts its tasks when dropped but does not wait for them, so await `join_all` or call `abort_all` explicitly). No fire-and-forget tasks without an owner.
- Propagate cancellation; do not swallow it (`CancellationException` in Kotlin, `asyncio.CancelledError`, `OperationCanceledException`).
- Graceful shutdown: stop intake, finish or checkpoint in-flight work within a deadline, then close resources.

## Idempotency and retries

- Assume any operation can run twice (retries, redelivery, double clicks, failovers). Make side effects idempotent with idempotency keys, unique constraints, upserts and dedupe tables (see `ccs-api-design`, `ccs-messaging-queues`).
- Retries: only for transient errors, with exponential backoff, jitter, a maximum attempt count and an overall deadline. Retrying non-idempotent operations without a key causes duplicates.
- Avoid retry storms: retry budgets, circuit breakers, and no retries at multiple layers for the same call.

## Distributed concurrency

Multiple instances of a service are concurrent processes without shared memory:

- In-process locks do not protect shared resources across instances. Use the database (constraints, row locks, optimistic version columns), or a lease-based lock service.
- Distributed locks need **leases with expiry** and **fencing tokens**: the protected resource rejects writes with an older token, so a paused process that lost its lease cannot corrupt data.
- Leader election through the platform (Kubernetes Lease objects, etcd, ZooKeeper, cloud-native locks) rather than ad hoc.
- Scheduled jobs on multiple replicas: ensure one runner (leader election, `SELECT ... FOR UPDATE SKIP LOCKED` job claims, or the scheduler's concurrency policy such as Kubernetes `CronJob` `concurrencyPolicy: Forbid`, which skips overlapping runs but can still occasionally create two Jobs, so the job must also be idempotent).
- Caches across instances: stampede protection (single-flight per instance, request coalescing, early probabilistic refresh) and versioned invalidation.
- Clocks differ between machines: never rely on wall-clock ordering across hosts; use sequence numbers, versions, or database time.

## Leaks: goroutines, threads, tasks, timers and CPU

| Leak | Typical cause | Prevention and detection |
| --- | --- | --- |
| Goroutine, thread or task leak | Blocked forever on a channel, lock or I/O without timeout; tasks without an owner | Contexts and timeouts; structured concurrency; `goleak` in tests; monitor goroutine/thread/task counts |
| Timer and scheduler leak | Timers, intervals and scheduled futures never cancelled; listeners never removed | Cancel in `finally`/`defer`/`dispose`; use the framework's lifecycle hooks |
| CPU leak (busy loop) | Polling without sleep, `while (!ready) {}`, spinning retries, event handlers that re-trigger themselves | Blocking waits, condition variables, channels, backoff; CPU profile shows the loop |
| Retry storm | Immediate retries on failure across many clients | Backoff with jitter, retry budgets, circuit breakers |
| Catastrophic backtracking | Regex with nested quantifiers on untrusted input | Linear-time regex engines, input length limits (see `ccs-secure-coding`) |
| Resource leak | Connections, file handles, sockets, cursors not closed on error paths | Context managers and RAII; pool metrics; `lsof` and file descriptor counts |
| Unbounded growth | Queues, caches, maps keyed by request or user | Bounds, TTL, LRU; memory profiling (see `ccs-profiling`) |

Monitor in production: thread/goroutine/task counts, open file descriptors, connection pool usage and wait time, event loop lag, CPU per instance, queue depths. Alert on sustained growth (see `ccs-monitoring-alerting`).

## Detection and testing

| Tool | Language | Finds |
| --- | --- | --- |
| `go test -race` | Go | Data races at runtime |
| ThreadSanitizer (`-fsanitize=thread` in Clang and GCC, `-Zsanitizer=thread` on Rust nightly; Go's `-race` is built on it) | C, C++, Rust (nightly), Go | Data races |
| Helgrind, DRD (Valgrind) | C, C++ | Data races and POSIX threads API misuse; Helgrind also lock order violations, DRD also lock contention |
| jcstress | Java | Memory model and atomicity violations in small concurrent units |
| `loom` | Rust | Exhaustive interleaving tests of concurrent code |
| Miri | Rust | Undefined behaviour, including some data races in unsafe code |
| `asyncio` debug mode (`PYTHONASYNCIODEBUG=1`) | Python | Slow callbacks, unawaited coroutines, blocking calls in the loop |
| `goleak` | Go | Leaked goroutines after tests |
| Thread dumps (`jcmd Thread.print`, `py-spy dump`, `dotnet-dump`, goroutine profile) | All | Deadlocks, blocked threads, leaks |

Testing practices:
- Run concurrency-sensitive tests many times and in parallel (`go test -race -count=100`, `pytest -p xdist -n auto` with repetition, `@RepeatedTest`).
- Use barriers and latches to force interleavings deterministically instead of sleeps.
- Inject clocks and schedulers so timing is controlled (virtual time in `kotlinx-coroutines-test`, `FakeTimeProvider`, Tokio `time::pause`).
- Test invariants under concurrency: final counts, no duplicates, no lost updates, no deadlock within a timeout.
- Load and soak tests reveal leaks and contention that unit tests cannot (see `ccs-quality-assurance`).

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It is only read concurrently." | Until someone adds a write. Make the type immutable or document and enforce the synchronisation. |
| "Python has the GIL, so no races." | The GIL does not make `count += 1` or check-then-act atomic, and free-threaded builds remove it. |
| "It works in all my tests." | Races appear under production load and hardware. Use race detectors and stress tests. |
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
