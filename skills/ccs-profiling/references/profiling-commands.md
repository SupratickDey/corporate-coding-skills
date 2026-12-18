# Profiling Commands per Language

## Python

```bash
# CPU: sampling profiler, attach to a running process or run a script (low overhead, production-safe)
py-spy record -o cpu.svg --pid 12345 --duration 60
py-spy record -o cpu.svg -- python -m app.jobs.export
py-spy dump --pid 12345                      # current stack of every thread (find hangs)

# Python 3.15+: built-in sampling profiler (no third-party install; attach needs the same permissions as py-spy)
python -m profiling.sampling run --flamegraph -o profile.html script.py
python -m profiling.sampling attach --flamegraph -d 30 -o profile.html 12345

# CPU and memory together, line-level
scalene run -o profile.json app/jobs/export.py && scalene view --html profile.json   # CPU and memory by default; writes scalene-profile.html

# Deterministic profiling for small scripts
python -m cProfile -o out.prof script.py && snakeviz out.prof

# Memory: allocations including native (C/C++) frames, flame graph of peak memory
memray run --native -o export.bin -m app.jobs.export
memray flamegraph export.bin

# Memory growth: compare snapshots in code
python - <<'PY'
import tracemalloc
tracemalloc.start(25)
before = tracemalloc.take_snapshot()
run_workload()
after = tracemalloc.take_snapshot()
for stat in after.compare_to(before, "traceback")[:10]:
    print(stat)
PY
```

Async code: use `py-spy` with `--idle` to include waiting threads, and `asyncio` debug mode to find slow callbacks.

## Go

```go
import _ "net/http/pprof" // register on an internal-only admin listener, never the public one

go func() { _ = http.ListenAndServe("127.0.0.1:6060", nil) }()
```

```bash
go tool pprof -http=:8081 "http://127.0.0.1:6060/debug/pprof/profile?seconds=30"   # CPU
go tool pprof -http=:8081 "http://127.0.0.1:6060/debug/pprof/heap"                 # in-use memory
go tool pprof -sample_index=alloc_space -http=:8081 "http://127.0.0.1:6060/debug/pprof/heap"   # allocations
curl -s "http://127.0.0.1:6060/debug/pprof/goroutine?debug=2" > goroutines.txt     # goroutine leaks
go tool pprof -base heap1.pb.gz heap2.pb.gz                                       # heap diff over time
curl -o trace.out "http://127.0.0.1:6060/debug/pprof/trace?seconds=5" && go tool trace trace.out   # scheduler, GC, blocking

# Benchmarks with allocations, compared statistically
go test -run=^$ -bench=BenchmarkParse -benchmem -count=10 ./... > new.txt
benchstat old.txt new.txt

# Leak checks in tests
go test ./... # with go.uber.org/goleak in TestMain: goleak.VerifyTestMain(m)
```

## Node.js

```bash
node --cpu-prof --cpu-prof-dir=./profiles app.js            # CPU profile (open in Chrome DevTools)
node --heap-prof app.js                                     # sampling heap profile
node --inspect app.js                                       # attach Chrome DevTools: heap snapshots, allocation timeline
npx 0x app.js                                               # flame graph
```

Heap leak workflow: take snapshot A, run the workload, force GC, take snapshot B, compare "Objects allocated between snapshots", inspect retainers. Monitor event loop delay (`perf_hooks.monitorEventLoopDelay`).

## Java and Kotlin (JVM)

```bash
# Flight recorder: low overhead, production-safe
jcmd <pid> JFR.start name=prof duration=120s filename=/tmp/app.jfr settings=profile
jfr print --events jdk.ExecutionSample /tmp/app.jfr | head        # or open in JDK Mission Control

# async-profiler: CPU, allocation, lock and wall-clock flame graphs
asprof -d 30 -e cpu   -f cpu.html   <pid>
asprof -d 30 -e alloc -f alloc.html <pid>
asprof -d 30 -e lock  -f lock.html  <pid>
asprof -d 30 -e wall  -t -f wall.html <pid>

# Memory
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram | head -30
jcmd <pid> GC.heap_dump /tmp/heap.hprof                            # analyse in Eclipse MAT (leak suspects, dominator tree)
java -XX:NativeMemoryTracking=summary ...; jcmd <pid> VM.native_memory summary   # RSS vs heap gap

# Threads
jcmd <pid> Thread.print > threads.txt
```

## .NET

```bash
dotnet-counters monitor -p <pid> --counters System.Runtime           # CPU, GC, allocation rate, thread pool
dotnet-trace collect -p <pid> --profile dotnet-sampled-thread-time,dotnet-common -o cpu.nettrace   # open in PerfView or Visual Studio, or dotnet-trace convert --format Speedscope
dotnet-gcdump collect -p <pid> -o before.gcdump                      # heap snapshots; compare before and after
dotnet-dump collect -p <pid> && dotnet-dump analyze <dump>           # dumpheap -stat, gcroot <addr>
```

Benchmarks: BenchmarkDotNet with `[MemoryDiagnoser]` to report allocated bytes per operation.

## Rust

```bash
cargo flamegraph --bin app -- --input big.csv                        # CPU flame graph (perf-based)
perf record -g --call-graph dwarf ./target/release/app && perf report
heaptrack ./target/release/app && heaptrack_gui heaptrack.app.*.zst  # allocations and leaks
valgrind --tool=massif ./target/release/app && ms_print massif.out.*  # heap over time
cargo bench                                                           # criterion benchmarks with statistics
```

Use the `dhat` crate for allocation counts in tests; build with `debug = true` in the release profile for readable symbols.

## C and C++

```bash
perf record -F 999 -g ./app && perf script | stackcollapse-perf.pl | flamegraph.pl > cpu.svg
valgrind --tool=callgrind ./app && kcachegrind callgrind.out.*
valgrind --leak-check=full --show-leak-kinds=all ./app
heaptrack ./app
clang -fsanitize=address -fno-omit-frame-pointer -g app.c -o app && ./app   # leaks and memory errors
```

Intel VTune and AMD uProf for microarchitecture analysis (cache misses, branch mispredictions).

## Containers and Kubernetes

```bash
kubectl top pod -n prod --containers
kubectl describe pod <pod> -n prod | grep -A5 "Last State"           # OOMKilled reason and exit code 137
kubectl debug -it <pod> -n prod --image=busybox --target=<container> # ephemeral debug container sharing the process namespace
```

Metrics to compare: `container_memory_working_set_bytes` (used by kubelet eviction and the best proxy for OOM kills; the kernel OOM killer acts on the cgroup memory charge) vs the limit, and `container_cpu_cfs_throttled_periods_total` for CPU throttling.
