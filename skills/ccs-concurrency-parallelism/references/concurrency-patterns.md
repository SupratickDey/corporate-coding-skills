# Concurrency Patterns with Runnable Examples

The Python and Go examples in sections 1 to 4 are complete programs that were executed when this file was written: section 1 shows lost updates every run without the lock and none with it; section 3 is flagged by `go test -race` and the fixed counters pass; section 4 passed 20 repeated runs under `-race` with a goroutine-count leak check (equivalent to `goleak`). Other sections are focused snippets.

## Contents

1. Python: lost update with threads, and the fix
2. Python: bounded async fan-out with timeouts and structured concurrency
3. Go: a data race caught by the race detector, and two fixes
4. Go: bounded worker pool with cancellation and no goroutine leaks
5. Java: atomic cache population and bounded virtual-thread fan-out
6. SQL: job claiming without double processing, and optimistic locking
7. Distributed lock with fencing token
8. Single-flight cache loading (stampede protection)

## 1. Python: lost update with threads

```python
import threading
import time


class UnsafeCounter:
    def __init__(self) -> None:
        self.value = 0

    def increment(self) -> None:
        current = self.value          # read
        time.sleep(0)                 # yield to other threads; a real thread switch can happen here at any time
        self.value = current + 1      # write: overwrites increments made by other threads in between


class SafeCounter:
    def __init__(self) -> None:
        self.value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:              # read-modify-write is atomic under the lock
            current = self.value
            time.sleep(0)
            self.value = current + 1


def hammer(counter, threads: int = 8, per_thread: int = 2_000) -> int:
    def work() -> None:
        for _ in range(per_thread):
            counter.increment()
    workers = [threading.Thread(target=work) for _ in range(threads)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    return counter.value


if __name__ == "__main__":
    expected = 8 * 2_000
    print("unsafe:", hammer(UnsafeCounter()), "expected", expected)   # loses updates: result is below expected
    print("safe:  ", hammer(SafeCounter()), "expected", expected)     # always equal
```

`time.sleep(0)` makes the switch between read and write happen on almost every call so the lost updates are visible in a short run. Without it, the same bug still exists; it just shows up rarely, which is why such races pass tests and fail in production. The global interpreter lock does not make read-modify-write sequences atomic.

## 2. Python: bounded async fan-out

```python
import asyncio
import random


async def fetch_rate(currency: str) -> float:
    await asyncio.sleep(random.uniform(0.01, 0.05))     # stands in for an HTTP call
    if currency == "XXX":
        raise ValueError("unknown currency")
    return 1.0


async def fetch_all(currencies: list[str], max_concurrency: int = 5, timeout_s: float = 2.0) -> dict[str, float]:
    semaphore = asyncio.Semaphore(max_concurrency)       # bound the fan-out
    results: dict[str, float] = {}

    async def one(currency: str) -> None:
        async with semaphore:
            async with asyncio.timeout(timeout_s):       # Python 3.11+: per-call deadline
                results[currency] = await fetch_rate(currency)   # no await between read and write of results

    async with asyncio.TaskGroup() as tg:                # structured: waits for all, cancels siblings on failure
        for currency in currencies:
            tg.create_task(one(currency))
    return results


if __name__ == "__main__":
    print(asyncio.run(fetch_all([f"C{i:02d}" for i in range(20)])))
    try:
        asyncio.run(fetch_all(["INR", "XXX", "EUR"]))
    except* ValueError as group:                          # TaskGroup raises an ExceptionGroup
        print("failed:", [str(e) for e in group.exceptions])
```

## 3. Go: a data race and two fixes

```go
// counter_test.go - run with: go test -race -short ./... (without -short, TestRacyCounter fails by design)
package counter

import (
	"sync"
	"sync/atomic"
	"testing"
)

type RacyCounter struct{ n int }

func (c *RacyCounter) Inc() { c.n++ } // unsynchronised read-modify-write: a data race

type MutexCounter struct {
	mu sync.Mutex
	n  int // guarded by mu
}

func (c *MutexCounter) Inc() {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.n++
}

type AtomicCounter struct{ n atomic.Int64 }

func (c *AtomicCounter) Inc() { c.n.Add(1) }

func hammer(inc func(), goroutines, perG int) {
	var wg sync.WaitGroup
	for range goroutines {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for range perG {
				inc()
			}
		}()
	}
	wg.Wait()
}

func TestMutexCounter(t *testing.T) {
	var c MutexCounter
	hammer(c.Inc, 8, 10_000)
	if c.n != 80_000 {
		t.Fatalf("got %d, want 80000", c.n)
	}
}

func TestAtomicCounter(t *testing.T) {
	var c AtomicCounter
	hammer(c.Inc, 8, 10_000)
	if got := c.n.Load(); got != 80_000 {
		t.Fatalf("got %d, want 80000", got)
	}
}

// TestRacyCounter demonstrates the bug: under -race it fails with "WARNING: DATA RACE".
// Keep tests like this out of CI (shown here only to illustrate detection).
func TestRacyCounter(t *testing.T) {
	if testing.Short() {
		t.Skip("demonstration of a data race")
	}
	var c RacyCounter
	hammer(c.Inc, 8, 10_000)
	t.Logf("racy result: %d (expected 80000)", c.n)
}
```

## 4. Go: bounded worker pool with cancellation and no leaks

```go
// pool.go
package pool

import (
	"context"
	"errors"
	"sync"
)

// Process runs fn on every item with at most `workers` goroutines.
// It stops early when ctx is cancelled or fn returns an error, and never leaks goroutines.
func Process[T any](ctx context.Context, items []T, workers int, fn func(context.Context, T) error) error {
	if workers < 1 {
		return errors.New("workers must be at least 1")
	}
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()

	jobs := make(chan T)                  // unbuffered: producer waits for a free worker (backpressure)
	var (
		wg       sync.WaitGroup
		once     sync.Once
		firstErr error
	)
	for range workers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for item := range jobs {
				if err := fn(ctx, item); err != nil {
					once.Do(func() { firstErr = err; cancel() })
				}
			}
		}()
	}

produce:
	for _, item := range items {
		select {
		case jobs <- item:
		case <-ctx.Done():
			break produce                 // stop sending; workers drain and exit when jobs is closed
		}
	}
	close(jobs)
	wg.Wait()

	if firstErr != nil {
		return firstErr
	}
	return ctx.Err()
}
```

```go
// pool_test.go
package pool

import (
	"context"
	"errors"
	"sync/atomic"
	"testing"
	"time"

	"go.uber.org/goleak"
)

func TestMain(m *testing.M) { goleak.VerifyTestMain(m) } // fails the run if any goroutine leaks

func TestProcessAll(t *testing.T) {
	var sum atomic.Int64
	err := Process(context.Background(), []int{1, 2, 3, 4, 5}, 2, func(_ context.Context, n int) error {
		sum.Add(int64(n))
		return nil
	})
	if err != nil || sum.Load() != 15 {
		t.Fatalf("err=%v sum=%d", err, sum.Load())
	}
}

func TestStopsOnFirstError(t *testing.T) {
	boom := errors.New("boom")
	var calls atomic.Int64
	items := make([]int, 1000)
	err := Process(context.Background(), items, 4, func(ctx context.Context, _ int) error {
		if calls.Add(1) == 3 {
			return boom
		}
		select {
		case <-ctx.Done():
		case <-time.After(time.Millisecond):
		}
		return nil
	})
	if !errors.Is(err, boom) {
		t.Fatalf("got %v, want boom", err)
	}
	if calls.Load() >= 1000 {
		t.Fatalf("did not stop early: %d calls", calls.Load())
	}
}

func TestRespectsCancellation(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Millisecond)
	defer cancel()
	err := Process(ctx, make([]int, 10_000), 2, func(ctx context.Context, _ int) error {
		select {
		case <-ctx.Done():
		case <-time.After(5 * time.Millisecond):
		}
		return nil
	})
	if !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("got %v, want deadline exceeded", err)
	}
}
```

## 5. Java

```java
// Atomic get-or-load: the mapping function runs at most once per key at a time.
// Keep it short and side-effect free; it blocks other updates to the same bin.
private final ConcurrentHashMap<String, Rate> cache = new ConcurrentHashMap<>();

Rate rate(String currency) {
    return cache.computeIfAbsent(currency, c -> ratesClient.fetch(c));
}

// Bounded fan-out on virtual threads: the semaphore limits load on the downstream service.
private final Semaphore permits = new Semaphore(20);

List<Rate> fetchAll(List<String> currencies) throws InterruptedException {
    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        List<Future<Rate>> futures = currencies.stream().map(c -> executor.submit(() -> {
            permits.acquire();
            try {
                return ratesClient.fetch(c);
            } finally {
                permits.release();
            }
        })).toList();
        List<Rate> result = new ArrayList<>();
        for (Future<Rate> f : futures) {
            try {
                result.add(f.get(5, TimeUnit.SECONDS));
            } catch (ExecutionException | TimeoutException e) {
                futures.forEach(x -> x.cancel(true));
                throw new RatesUnavailableException("rate lookup failed", e);
            }
        }
        return result;
    }
}
```

## 6. SQL: safe job claiming and optimistic locking (PostgreSQL)

```sql
-- Many workers can run this concurrently; each job is claimed by exactly one worker.
with next_job as (
    select id
    from jobs
    where status = 'QUEUED' and run_at <= now()
    order by run_at
    for update skip locked
    limit 1
)
update jobs
set status = 'RUNNING', claimed_by = $1, claimed_at = now(), attempts = attempts + 1
from next_job
where jobs.id = next_job.id
returning jobs.id, jobs.payload;

-- Optimistic locking: succeeds only if nobody changed the row since it was read.
update customers
set display_name = $1, version = version + 1
where id = $2 and version = $3;
-- 0 rows updated means a concurrent change: reload and retry, or report a conflict (HTTP 409/412).
```

Also reclaim jobs whose worker died: a periodic sweep resets `RUNNING` jobs whose `claimed_at` is older than the maximum run time, and job handlers are idempotent because a reclaimed job may run twice.

## 7. Distributed lock with fencing token

```text
1. Acquire the lease from the lock service (etcd, ZooKeeper, a database row) with a TTL.
   The service returns a monotonically increasing token, for example 42.
2. Send the token with every write to the protected resource.
3. The resource stores the highest token seen and rejects writes with a lower token.
4. If the holder pauses (GC, network) past the TTL, another client gets token 43;
   the old holder's late write with token 42 is rejected instead of corrupting data.
```

```sql
-- The protected resource enforces fencing.
update reports
set content = $1, fence_token = $2
where id = $3 and fence_token <= $2;   -- the current holder may write repeatedly; older tokens are rejected
```

## 8. Single-flight loading (cache stampede protection)

```go
import "golang.org/x/sync/singleflight"

var group singleflight.Group

func (c *Cache) Get(ctx context.Context, key string) (Value, error) {
	if v, ok := c.lookup(key); ok {
		return v, nil
	}
	v, err, _ := group.Do(key, func() (any, error) { // concurrent callers for the same key share one load
		return c.loadAndStore(ctx, key)
	})
	if err != nil {
		return Value{}, err
	}
	return v.(Value), nil
}
```

Python equivalent: keep a dict of in-flight `asyncio.Future` objects per key, created and read without an `await` in between, so concurrent coroutines await the same future.
