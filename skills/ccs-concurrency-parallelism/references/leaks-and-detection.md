# Leaks and Detection Tools

Detail moved from the main skill.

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
| `python -m asyncio ps PID` and `pstree PID` (Python 3.14) | Python | Live task table and await tree of a running process: stuck or leaked tasks without restarting |
| `testing/synctest` (Go 1.25) | Go | Deterministic tests of timers, retries and timeouts using a fake clock; `go vet` also flags misplaced `WaitGroup.Add` |
| `jdk.VirtualThreadPinned` JFR event | Java | Virtual threads pinned to a carrier by native frames or monitors |
| `goleak` | Go | Leaked goroutines after tests |
| Thread dumps (`jcmd Thread.print`, `py-spy dump`, `dotnet-dump`, goroutine profile) | All | Deadlocks, blocked threads, leaks |

Testing practices:
- Run concurrency-sensitive tests many times and in parallel (`go test -race -count=100`, `pytest -p xdist -n auto` with repetition, `@RepeatedTest`).
- Use barriers and latches to force interleavings deterministically instead of sleeps.
- Inject clocks and schedulers so timing is controlled (Go `testing/synctest`, virtual time in `kotlinx-coroutines-test`, `FakeTimeProvider`, Tokio `time::pause`).
- Test invariants under concurrency: final counts, no duplicates, no lost updates, no deadlock within a timeout.
- Load and soak tests reveal leaks and contention that unit tests cannot (see `ccs-quality-assurance`).


### Memory visibility and safe publication

- Without synchronisation, a write in one thread may never be seen by another, or be seen out of order. Publish shared objects through locks, atomics, `volatile`/`final` fields (Java), thread-safe queues, or channels.
- Immutable objects (all fields final or read-only, constructed fully before sharing) are safe to share without locks.
- Do not let `this` escape from a constructor (registering listeners or starting threads in constructors).
- Double-checked locking is correct only with the language's memory model rules (for example `volatile` in Java); prefer the language's lazy-initialisation primitive.


## More race patterns

| Pattern | Broken | Fixed |
| --- | --- | --- |
| Lazy initialisation | Unsynchronised `if instance is None: instance = Create()` | Language-provided once primitives (`sync.Once`, `Lazy<T>`, `lazy` in Kotlin, holder idiom); in Python, a `threading.Lock` around the check (`functools.cache` can call the function more than once on concurrent first calls) |
| Collection modified while iterating | Another thread appends while one iterates | Copy-on-write snapshot, concurrent collections, or lock both sides |
| File TOCTOU | `if not exists(path): open(path, "w")` | Open with exclusive create (`O_CREAT|O_EXCL`, mode `"x"`), atomic rename for replacement |

## Distributed concurrency details

- Scheduled jobs on multiple replicas: ensure one runner (leader election, `SELECT ... FOR UPDATE SKIP LOCKED` job claims, or the scheduler's concurrency policy such as Kubernetes `CronJob` `concurrencyPolicy: Forbid`, which skips overlapping runs but can still occasionally create two Jobs, so the job must also be idempotent).
- Caches across instances: stampede protection (single-flight per instance, request coalescing, early probabilistic refresh) and versioned invalidation.
- Clocks differ between machines: never rely on wall-clock ordering across hosts; use sequence numbers, versions, or database time.


## Extra rationalization

| Excuse | Reality |
| --- | --- |
| "It works in all my tests." | Races appear under production load and hardware. Use race detectors and stress tests. |
