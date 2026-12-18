---
name: ccs-profiling
description: CPU and memory profiling - flame graphs, heap and allocation profiles, leak hunting, memory-efficient code per language. Use for CPU, memory or leak issues.
---

# CPU and Memory Profiling

Optimisation without profiling is guessing. This skill covers how to find where CPU time and memory actually go, how to fix it, and how to write code that is memory-efficient by default. For broader performance strategy (budgets, caching, load testing, cost) see `ccs-performance`; for thread, goroutine and task leaks and CPU busy loops caused by concurrency bugs see `ccs-concurrency-parallelism`. Commands per language are in `references/profiling-commands.md`.

## When to use

- A request, job or function is slower than its budget.
- Memory grows over time, the process is OOMKilled, or GC pauses hurt latency.
- Sizing CPU and memory requests and limits for containers.
- Reviewing code that processes large data, runs in hot paths, or holds caches.

## Methodology

1. **Reproduce with realistic input**: production-like data sizes and traffic shape. Profiling a toy input finds toy problems.
2. **Measure the baseline**: wall time, CPU time, peak and steady-state memory (RSS and heap), allocation rate, GC time. Record the environment.
3. **Choose the right profile**:
   - Slow but CPU busy: **CPU profile** (sampling).
   - Slow but CPU idle: **wall-clock or off-CPU profile**, traces, lock and I/O profiles (waiting on DB, network, locks).
   - Memory grows: **heap profile** over time and **heap snapshot diffs**.
   - High GC or allocation churn: **allocation profile**.
   - Too many goroutines, threads or tasks: **goroutine/thread dump**.
4. **Read the flame graph**: width is time (or bytes); find the widest frames in your code, not in the runtime.
5. **Fix one thing**, re-measure with the same method, keep the change only if the improvement is significant and correctness holds.
6. **Guard it**: add a benchmark or memory test so the regression cannot return silently.

Use sampling profilers in production-like environments; instrumenting profilers distort timings. Profile optimised builds (release mode), not debug builds.

## CPU: common causes and fixes

| Symptom in profile | Likely cause | Fix |
| --- | --- | --- |
| Wide frames in JSON/XML encode or decode | Serialising large payloads repeatedly | Smaller payloads, streaming, faster codecs, cache serialised output |
| Regex compilation inside loops | Compiling per call | Compile once at module level |
| Nested loops over collections | O(n^2) algorithm | Hash maps/sets, sorting, indexes |
| Logging and string formatting in hot paths | Eager formatting | Lazy/structured logging, lower level, sampling |
| Reflection or dynamic dispatch dominating | Generic frameworks in hot path | Code generation, concrete types |
| Hash/compare functions dominating | Poor keys or large keys | Smaller keys, interned IDs |
| Crypto or compression | Expected work | Hardware-accelerated libraries, batching, appropriate levels |
| Lock functions or mutex waits | Contention | Narrower critical sections, sharding, lock-free structures |

## Memory: common causes and fixes

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Heap grows steadily, never drops | Leak: unbounded cache or map, listeners not removed, global collections, closures retaining large objects | Bounded caches with TTL/LRU, weak references where appropriate, remove listeners, scope lifetimes |
| Spikes then OOM | Loading entire files or result sets into memory | Stream, paginate, chunk, process iteratively |
| High allocation rate and GC time | Many short-lived objects, string concatenation, boxing | Reuse buffers, builders, preallocate, value types, avoid boxing |
| Goroutine/thread/task count grows | Leaked workers blocked forever | Contexts with cancellation and timeouts, bounded pools, owners for every task |
| RSS much larger than heap | Native memory, fragmentation, memory-mapped files, many threads (stacks) | Native memory tracking, allocator tuning (jemalloc), fewer threads |
| Large heap with many duplicate strings | Repeated values loaded per row | Interning, categorical types, dictionary encoding |

## Memory-efficient coding rules

- **Stream, do not load**: iterate over files, query results and API pages with generators, iterators, cursors and streams; never `read()` an unbounded file or `fetchall()` an unbounded query.
- **Bound everything**: caches (max size and TTL), queues and channels (capacity), batch sizes, request bodies, in-flight concurrency.
- **Choose compact representations**: arrays of primitives over arrays of objects, columnar formats (Arrow, Parquet, Polars, NumPy) for tabular data, `__slots__`/dataclass `slots=True` in Python, structs in Go and C#, `LowCardinality` or categoricals for repeated strings.
- **Avoid needless copies**: pass references, slices, views and spans; avoid converting between representations repeatedly (bytes to string to bytes); beware hidden copies (Go slices of large arrays retaining memory, pandas chained operations, `substring` behaviour).
- **Preallocate** when sizes are known (`make([]T, 0, n)`, `ArrayList(n)`, `Vec::with_capacity`, `List<T>(n)`).
- **Release references** to large objects as soon as they are no longer needed in long-running scopes.
- **Close resources** deterministically (`with`, `defer`, `using`, try-with-resources, RAII).
- **Pool carefully**: object pools only for measured hot spots; pools add complexity and can leak.

## Containers and runtimes

- Set container memory requests from measured steady-state usage and limits from measured peaks plus headroom (for example 20 to 30%). OOMKilled means the limit was exceeded; investigate before raising it.
- Make the runtime aware of the container limit:
  - JVM: `-XX:MaxRAMPercentage=70` (not a fixed `-Xmx` unrelated to the limit); choose G1 or ZGC by latency needs.
  - Go: `GOMEMLIMIT` set to about 90% of the container limit; tune `GOGC` only with evidence. Go 1.25+ sets `GOMAXPROCS` from the container CPU limit (not the request) automatically; without a CPU limit it uses all node CPUs, so set `GOMAXPROCS` from the CPU request (Downward API `resourceFieldRef: { resource: requests.cpu }`, rounded up). On older toolchains use `go.uber.org/automaxprocs` or set it explicitly.
  - Node.js: `--max-old-space-size` below the limit (leave room for native memory and buffers).
  - .NET: container-aware by default (GC heap hard limit 75% of the container limit); override with `DOTNET_GCHeapHardLimitPercent`, whose value is hexadecimal (for example `0x46` for 70%).
  - Python: memory is mostly native; limit worker counts and per-worker memory; recycle workers (`max_requests`) only as a temporary mitigation for leaks.
- CPU limits cause throttling; watch `container_cpu_cfs_throttled_seconds_total` and prefer requests without tight limits for latency-sensitive services (see `ccs-containers-kubernetes`).

## Continuous profiling in production

- Enable low-overhead continuous profiling (Grafana Pyroscope, Parca, Google Cloud Profiler, Datadog Continuous Profiler, Elastic Universal Profiling, async-profiler in JFR mode) for Tier 1 and Tier 2 services.
- Tag profiles with service, version and environment; compare versions after deploys to catch regressions.
- Profiling endpoints (`/debug/pprof`, JMX, diagnostic ports) are never exposed publicly; restrict them to internal networks and authenticated access.
- Go 1.21+ profile-guided optimization: commit a representative production CPU profile as `default.pgo` in the main package directory; it is applied automatically and typically gives a 2 to 14% CPU improvement per the Go documentation. Re-capture it after large changes.

## Benchmarking

- Use benchmark harnesses with warm-up and statistics (pytest-benchmark, Go `testing.B` with `benchstat`, JMH, BenchmarkDotNet, criterion, Google Benchmark, tinybench).
- Compare distributions, not single runs; report median and variance; run on quiet, consistent machines.
- Benchmark realistic inputs and include memory allocation metrics (`-benchmem`, BenchmarkDotNet `MemoryDiagnoser`).

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "I know where the bottleneck is." | Profiles routinely prove intuition wrong. Measure first. |
| "Just raise the memory limit." | A leak will fill any limit. Find the growth with heap diffs first. |
| "Profiling in staging is good enough." | Only with production-like data and traffic. Continuous profiling shows reality. |
| "Micro-optimise everything." | Only the widest frames matter. Fix those and stop when the budget is met. |
| "Restarting workers every N requests fixes the memory issue." | It hides a leak that will grow with traffic. Use it only as a temporary mitigation with a work item. |

## Verification checklist

- [ ] Baseline and after measurements (CPU time, wall time, peak and steady memory) recorded with the same method and realistic input.
- [ ] The fixed bottleneck is visible in a profile or heap diff before, and gone after.
- [ ] Caches, queues, pools and batch sizes are bounded; large data is streamed.
- [ ] Runtime memory settings match container limits; no unexplained OOMKills or CPU throttling.
- [ ] Benchmarks or memory tests guard the critical path; continuous profiling enabled for Tier 1 and 2.
- [ ] Profiling endpoints are not publicly exposed.
