---
name: ccs-performance
description: Performance standard - measure first, budgets, N+1 and indexes, caching, batching, load tests, cloud cost. Use when code is slow or expensive.
---

# Performance Engineering

Fast enough, measured, and cost-aware. Optimize what profiling proves is slow, not what looks slow.

## When to use

- Latency, throughput or memory complaints, or SLO breaches.
- Cloud cost spikes (compute, warehouse scans, egress, LLM tokens).
- Designing a hot path, a batch job over large data, or a high-traffic endpoint.
- Before adding hardware, replicas or caches.

## The process

1. **Define the target.** A budget with a percentile and load: "p95 under 300 ms at 500 rps", "nightly job under 40 minutes for 50M rows", "BigQuery cost under $X per day".
2. **Measure the baseline** in a production-like environment with realistic data volumes. Record it.
3. **Profile** to find where time or memory actually goes.
4. **Form a hypothesis** for the biggest bottleneck; fix only that.
5. **Measure again** with the same method. Keep the change only if it improves the target meaningfully and does not hurt correctness or readability unreasonably.
6. **Repeat** until the target is met. Then stop.
7. **Guard it**: add a benchmark or performance test to CI for critical paths.

## Profiling tools

| Language | CPU / memory profilers | Benchmarks |
| --- | --- | --- |
| Python | `py-spy` (or `python -m profiling.sampling` on 3.15+), `cProfile` + snakeviz, `scalene`, `memray`, `tracemalloc` | `pytest-benchmark` |
| Go | `pprof` (`net/http/pprof`, `go test -cpuprofile -memprofile`), `trace` | `testing.B`, `benchstat` |
| Node/TS | `--cpu-prof`, `--heap-prof`, Chrome DevTools, `0x` | `tinybench`, `vitest bench` |
| Java/Kotlin | JFR + JDK Mission Control, async-profiler | JMH |
| .NET | `dotnet-trace`, `dotnet-counters`, PerfView | BenchmarkDotNet |
| Rust | `cargo flamegraph`, `perf`, `heaptrack`, `dhat` | `criterion` |
| C/C++ | `perf`, Valgrind (callgrind, massif), VTune | Google Benchmark |
| SQL | `EXPLAIN (ANALYZE, BUFFERS)`, query plans, BigQuery execution details | Query timing on production-size data |
| Frontend | Lighthouse, WebPageTest, Chrome Performance panel | Lighthouse CI budgets |

Look at flame graphs: wide bars are where time is spent.

## Common bottlenecks, in order of frequency

### 1. Data access
- **N+1 queries**: a query per item inside a loop. Fix with joins, `IN` batches, ORM eager loading (`select_related`/`prefetch_related`, `JOIN FETCH`, `Include`), or DataLoader. Guard hot endpoints with a test that asserts the query count (for example Django `assertNumQueries`, a SQLAlchemy event counter).
- **Unbounded waits**: every outbound call (HTTP, database, queue) has a timeout shorter than the caller's own deadline, and retries use capped exponential backoff with jitter. Without them one slow dependency exhausts threads and connections everywhere.
- **Missing indexes**: check `EXPLAIN` for sequential scans on large tables; index columns used in `WHERE`, `JOIN` and `ORDER BY`. Composite index column order matters (equality first, then range).
- **Over-fetching**: `SELECT *`, unbounded queries, loading whole objects to read one field. Select needed columns, paginate.
- **Chatty remote calls**: many small calls instead of one batch. Batch, or parallelize independent calls with bounded concurrency.
- **Warehouse scans**: missing partition filters or clustering (see `ccs-bigquery-dataform`).

### 2. Algorithms and data structures
- O(n^2) loops on growing data (nested loops, `list.contains` inside a loop). Use hash maps/sets, sorting plus binary search, or streaming.
- Repeated work: compute once, reuse. Hoist invariants out of loops.
- String concatenation in loops: use builders/join.

### 3. I/O and serialization
- Synchronous blocking I/O on request threads or event loops. Use async I/O or worker pools.
- Large JSON payloads: paginate, compress (gzip/br), use sparse fields, or binary formats (Protobuf) internally.
- Missing connection pooling and keep-alive for HTTP and databases. Size pools from the database limit divided by the number of instances at maximum autoscale (total connections stay under about 80% of `max_connections`); put a pooler (PgBouncer, RDS Proxy, Cloud SQL connector) in front when instances times pool size exceeds it.

### 4. Memory
- Loading entire files or result sets into memory: stream and process in chunks.
- Unbounded caches and queues: set max size and TTL.
- Leaks: goroutines/threads/listeners never released, closures retaining large objects.

### 5. Concurrency
- Lock contention: narrow critical sections, shard locks, use lock-free structures from the standard library.
- Too much parallelism: thread or connection exhaustion. Bound concurrency (semaphores, worker pools) to what downstream can handle.

## Caching rules

- Cache only after measuring that the source is the bottleneck and the data tolerates staleness.
- Define for every cache: key design, TTL, max size, invalidation trigger, and behaviour on miss and on cache failure (the cache is not a source of truth; the system must work, slower, without it).
- Prevent stampedes: request coalescing (singleflight), probabilistic early expiry, or locks.
- Never cache personal or authorization-sensitive data under keys that could be shared across users or tenants.
- Layers: in-process (fastest, per instance), distributed (Redis/Memcached), HTTP (`Cache-Control`, `ETag`, CDN).

## Load and stress testing

- Tools: k6, Locust, Gatling, JMeter, vegeta.
- Test scenarios that mirror production traffic mix, data volume and payload sizes.
- Use an open (arrival-rate) model, not a fixed number of virtual users: closed-loop tests slow down when the system slows down and hide tail latency (coordinated omission). Encode the budget as pass/fail thresholds so CI fails on a regression:

```javascript
// k6: 500 requests/s for 10 minutes; the run fails if the budget is missed
export const options = {
  scenarios: { peak: { executor: 'constant-arrival-rate', rate: 500, timeUnit: '1s',
    duration: '10m', preAllocatedVUs: 200, maxVUs: 1000 } },
  thresholds: { http_req_duration: ['p(95)<300'], http_req_failed: ['rate<0.01'] },
};
```

- Types: load (expected peak), stress (find the breaking point), soak (hours, to find leaks), spike (sudden bursts).
- Record throughput, latency percentiles (p50/p95/p99), error rate and resource saturation. Compare with the budget.
- Run against a production-like environment, never against production without approval.

## Frontend performance

- Core Web Vitals targets (75th percentile of real-user field data, split by mobile and desktop): LCP under 2.5 s, INP under 200 ms, CLS under 0.1. Lighthouse is lab data for regression budgets; it does not replace field data (RUM or CrUX).
- Ship less JavaScript: code-split by route, lazy-load below-the-fold components, remove unused dependencies, analyse bundles.
- Optimize images: modern formats (AVIF/WebP), correct sizes with `srcset`, `loading="lazy"`, explicit width and height.
- Cache static assets with long `max-age` and content hashes; use a CDN.
- Avoid render-blocking resources; preload critical fonts; use `font-display: swap`.
- Enforce budgets with Lighthouse CI.

## Cloud cost

- Treat cost as a performance metric with a budget and alerts.
- Right-size: use utilization data; autoscale on meaningful signals; scale to zero for idle workloads where possible.
- Storage lifecycle policies; delete orphaned disks, snapshots, IPs and old images.
- Warehouse: partitioning, clustering, avoiding `SELECT *`, materialized or incremental models, slot/reservation planning.
- Egress: keep chatty services in the same region; compress; use CDNs.
- LLMs: right-size models per task, cache prompts and responses, cap tokens, batch where latency allows (see `ccs-genai-engineering`).
- Tag every resource with owner, environment, and cost center.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Premature optimization is evil, so ignore performance." | The quote is about micro-optimizing without data. Designing sane data access and algorithms from the start is not premature. |
| "Let us add a cache." | Caches add staleness, invalidation bugs and failure modes. Fix the query first. |
| "Just scale up the instance." | That hides inefficiency and multiplies cost. Profile first. |
| "It is fast on my laptop." | With 100 rows. Test with production-scale data. |

## Verification checklist

- [ ] Target defined with percentile and load.
- [ ] Baseline and after measurements recorded with the same method.
- [ ] Profiling evidence identifies the bottleneck that was fixed.
- [ ] Correctness tests still pass; no new staleness or consistency bugs.
- [ ] Benchmark or performance test added for critical paths.
