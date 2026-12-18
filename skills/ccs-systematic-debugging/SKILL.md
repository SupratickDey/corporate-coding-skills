---
name: ccs-systematic-debugging
description: Root-cause debugging - reproduce, gather evidence, one hypothesis at a time, fix the cause, prevent recurrence. Use for bugs, failing or flaky tests and incidents.
---

# Systematic Debugging

Guessing is the most expensive way to debug. This skill replaces "try things until it works" with a disciplined loop that finds the root cause and keeps it fixed.

## When to use

- A test fails, a build breaks, or behaviour differs from expectation.
- A production error, alert or customer report.
- Intermittent (flaky) failures.
- Performance regressions (measure first with `ccs-profiling`; races and deadlocks also see `ccs-concurrency-parallelism`).

## The iron rule

**No fix without a root cause.** If you cannot explain *why* the bug happens, any change you make is a guess, and guesses create new bugs. If time pressure forces a mitigation (rollback, feature flag off, restart), label it a mitigation and keep investigating.

## Phase 1: Stabilize (production incidents only)

1. Assess impact: who is affected, how badly, since when.
2. Mitigate first if users are harmed: roll back the last deploy, disable the feature flag, scale up, fail over. Mitigation beats diagnosis during an outage.
3. Communicate status in the incident channel at a regular cadence (for example every 30 minutes for Sev 1) with one named incident lead.
4. Preserve evidence: logs, traces, metrics snapshots, core dumps, the failing input. Do not restart away the evidence if you can avoid it.

## Phase 2: Reproduce

1. Get the exact symptom: error message, stack trace, input, environment, version/commit, time.
2. Reproduce it locally or in a lower environment. Write down the exact steps.
3. Turn the reproduction into an automated failing test as early as possible.
4. If you cannot reproduce it, add targeted instrumentation (structured logs, trace attributes, metrics) and wait for recurrence rather than guessing.

## Phase 3: Gather evidence

Read before you change anything:

- **The full error.** Read the entire stack trace from the bottom-most frame of our code. Read the message literally.
- **Recent changes.** `git log --since="3 days ago"`, deploy history, dependency bumps, config and infrastructure changes, data changes.
- **Logs and traces** around the failure, correlated by request or trace ID. Redact secrets and personal data before pasting logs into a ticket, chat or AI prompt.
- **Differences** between working and failing cases: input, environment, version, data, timing, user, region.
- **Assumptions you can check**: is the config what you think? Is the code deployed what you think? Is the data shaped as you think?

## Phase 4: Hypothesize and test

1. Write down a single, specific, falsifiable hypothesis: "The parser fails because the CSV has a UTF-8 BOM, so the first column name is `\ufeffid`."
2. Design the cheapest experiment that would prove it **wrong**.
3. Change one variable at a time. Record what you tried and the result.
4. If the hypothesis is disproved, discard it fully and form a new one from the evidence. Do not stack speculative fixes.

Techniques:
- **Binary search in history**: `git bisect start`, `git bisect bad`, `git bisect good <sha>`, then `git bisect run <test command>` (exit 0 is good, 1 to 127 except 125 is bad, 125 skips an untestable commit). Finish with `git bisect reset`.
- **Binary search in input**: halve the failing input until you have the minimal reproducer.
- **Binary search in code**: add assertions or logs at the midpoint of the data flow to find where good data turns bad.
- **Debugger over print**: breakpoints, watch expressions, conditional breakpoints (pdb/debugpy, Delve, Chrome DevTools, IntelliJ, lldb/gdb).
- **Rubber duck**: explain the code line by line, out loud or in writing. Contradictions surface.
- **Compare with a known good**: run the same input against the last good version.
- **Treat explanations as hypotheses**: a plausible cause from an LLM, a colleague or a log line is a hypothesis until one experiment confirms it (`ccs-critical-analysis`).

## Phase 5: Fix

1. Fix the root cause at the right layer. A null check at the crash site is often a symptom fix; ask why the value was null.
2. Keep the fix minimal and focused. No refactors mixed in.
3. The failing test from Phase 2 now passes. Run the full suite.
4. Search for the same pattern elsewhere (`grep`, code search) and fix or file it.

## Phase 6: Prevent

- Keep the regression test.
- Add the missing guard: validation, type, assertion, lint rule, alert.
- For incidents, write a blameless postmortem (see `ccs-documentation`): timeline, impact, root cause, contributing factors, what went well, action items with owners and dates.

## Common bug classes and where to look

| Symptom | Usual suspects |
| --- | --- |
| Works locally, fails in CI/prod | Env vars, config, file paths, time zone, locale, dependency versions, permissions, missing migrations, network policies |
| Intermittent failure | Race conditions, shared state between tests, ordering assumptions, timeouts, retries, eventual consistency, clock skew |
| Wrong numbers | Floating point for money (use decimal/integers), integer overflow, unit mismatch, time zone/DST, off-by-one, NULL semantics in SQL |
| Memory growth | Unbounded caches, goroutine/thread leaks, listeners not removed, large objects held in closures, connection pools not closed |
| Slow after deploy | N+1 queries, missing index, cache miss, sync call added in hot path, larger payloads, lock contention |
| Encoding garbage | UTF-8 vs Latin-1, BOM, double encoding, byte vs string confusion |
| Auth failures | Expired tokens, clock skew, wrong audience/issuer, scope missing, cached credentials |
| BigQuery/SQL surprises | NULL comparisons, implicit casts, JOIN fan-out duplicating rows, partition filter missing, timestamp vs datetime |

## Flaky test procedure

1. Run the test many times in isolation and in the full suite: `pytest -p no:randomly --count 50 path::test` (needs `pytest-repeat`), `go test -count=100 -race -run TestX`, `vitest run --repeats 50`.
2. Randomize order to expose shared state and reproduce a failing order: `pytest --randomly-seed=1234` (needs `pytest-randomly`; reuse the seed printed by the failed run), `go test -shuffle=on` (prints the seed), `vitest run --sequence.shuffle.tests --sequence.seed=1234` (reuse the seed of the failing run).
3. Check for real time, sleeps, network calls, unseeded randomness, unawaited promises, and goroutines outliving the test.
4. Fix the cause. Never "fix" with a longer sleep or a retry decorator.

## Reporting

When you finish, report:
- Root cause in one or two sentences.
- Evidence that confirms it.
- The fix and why it is at the right layer.
- The regression test and other prevention added.
- Any related risk you found but did not fix.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Let me just try this quick fix." | Unverified fixes have a high chance of masking the bug or adding a new one. Find the cause first. |
| "It went away after a restart." | It will come back. Restarts destroy evidence. |
| "It is probably a library bug." | It is usually our code. Prove it with a minimal reproducer before blaming a dependency. |
| "I added a retry and it passes now." | Retries hide races and make incidents worse under load. |
| "Too many things changed to bisect." | That is exactly when bisect is most valuable. |

## Verification checklist

- [ ] I can state the root cause and the evidence for it.
- [ ] A test reproduced the bug before the fix and passes after.
- [ ] The full suite passes; the fix contains no unrelated changes.
- [ ] Similar occurrences were searched for.
- [ ] Prevention (test, guard, alert, postmortem action) is in place or filed.
