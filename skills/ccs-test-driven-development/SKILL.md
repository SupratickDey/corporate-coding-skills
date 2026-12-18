---
name: ccs-test-driven-development
description: Testing standard - TDD red-green-refactor, test pyramid, fixtures, mocking rules, flaky tests, coverage. Use when writing or fixing tests.
---

# Test-Driven Development and Testing Standards

Tests are the executable specification of the system and the safety net that lets us change it. We write them first by default because that forces us to define behaviour before implementation.

## When to use

- Implementing any new behaviour.
- Fixing any bug (the regression test comes first).
- Refactoring (tests must exist and pass before you start).
- Reviewing test code or designing a test suite.

## The TDD cycle

1. **Red.** Write one small test for the next piece of behaviour. Run it. Confirm it fails, and fails for the expected reason (an assertion, not an import error or typo).
2. **Green.** Write the simplest production code that makes it pass. Resist writing code for the next test.
3. **Refactor.** With all tests green, clean up both production and test code: remove duplication, improve names. Run the tests after each small refactor.
4. Repeat. Commit at green.

Hard rules:
- Never write production code without a failing test that requires it, except for spikes, which are thrown away.
- Never weaken or delete an assertion to make a test pass. If the test is wrong, fix the test deliberately and say why.
- Never mark a test skip/xfail to get green without a linked work item.
- A test you never saw fail proves nothing. For tests written after the code (legacy, agent-written), break the code on purpose or run mutation testing once to prove the test can fail.
- Snapshot and approval tests: read the snapshot diff before accepting it; never bulk-update snapshots to get green.

### Bug fixes

1. Reproduce the bug with a failing automated test at the lowest level that exhibits it.
2. Confirm the failure message matches the reported symptom.
3. Fix the code. The test goes green.
4. Ask whether the same bug class exists elsewhere; add tests there if so.

## The test pyramid

| Layer | Share of tests | Speed | What it covers |
| --- | --- | --- | --- |
| Unit | ~70% | ms each | Pure logic, domain rules, edge cases. No network, disk, clock or DB. |
| Integration | ~20% | seconds | Our code against real dependencies: DB, queue, cache, filesystem. Use Testcontainers or emulators. |
| Contract | as needed | seconds | API schema agreements between services (OpenAPI validation, Pact). |
| End-to-end | ~10% | minutes | Critical user journeys only. Few, stable, valuable. |

Push each test down to the lowest layer that can catch the defect.

## What to test

For each unit of behaviour, cover:

- **Happy path**: the typical valid input.
- **Boundaries**: empty, zero, one, max, max+1, negative, unicode, very long strings, leap days, time zones, DST transitions.
- **Invalid input**: wrong type, missing fields, malformed formats, injection strings.
- **Failure of dependencies**: timeout, connection refused, 5xx, partial response, duplicate delivery.
- **Concurrency** where relevant: two requests racing on the same resource.
- **Security-relevant behaviour**: authorization denied for the wrong tenant/user, not just allowed for the right one.

The full catalogue of edges by domain (numbers, money, text, time, files, networks, resources, distributed systems) is in `ccs-edge-cases`; concurrency edges are in `ccs-concurrency-parallelism`.

Do not test: third-party library internals, trivial getters/setters, private functions directly (test through the public interface), or framework behaviour.

## How to write a good test

- **One behaviour per test.** Name it as a sentence of behaviour: `test_refund_rejected_when_order_older_than_30_days`, `TestParse_ReturnsErrorOnEmptyInput`, `it("rejects expired tokens")`.
- **Arrange, Act, Assert**, visually separated. One Act per test.
- **Deterministic.** Inject clocks, random seeds, UUID generators. No `sleep` for synchronization; poll with timeout or use explicit signals. Fake time with the framework (`vi.useFakeTimers()`, `freezegun` or `time-machine`, Go `testing/synctest` from Go 1.25).
- **Independent.** Tests run in any order and in parallel. No shared mutable state; each test creates what it needs.
- **Readable failure messages.** Assert on values, not booleans: `assert result.status == "REJECTED"` beats `assert result.ok is False`.
- **Table-driven/parametrized** for many input/output pairs.
- **Test data builders or factories** instead of giant fixture files. Only specify fields relevant to the test.
- **Synthetic data only.** Never copy production records, real names, phone numbers, emails, national ID or tax numbers or client data into fixtures.

## Test doubles

| Double | Use for |
| --- | --- |
| Fake (in-memory implementation) | Repositories, caches, queues. Preferred: behaves realistically, survives refactors. |
| Stub | Returning canned responses from a dependency. |
| Mock (with interaction assertions) | Verifying a side effect that is the behaviour itself (an email was sent, an event was published). |
| Spy | Recording calls on a real object. |

Rules:
- Mock at architectural boundaries you own (your interfaces), not deep inside third-party libraries.
- Do not mock what you are testing. Do not mock value objects.
- If a test needs more than three mocks, the design probably needs splitting.
- Verify fakes against the real implementation with a shared contract test suite.

## Integration tests

- Use real dependencies in containers (Testcontainers, docker compose) or official emulators (BigQuery emulator, Pub/Sub emulator, LocalStack, Azurite) rather than mocks.
- Isolate data per test (unique schema, transaction rollback, unique key prefix).
- Mark them so they can run separately (`pytest -m integration`, Go build tags, separate Gradle source set).

## Flaky tests

A flaky test is a bug. Policy:
1. Quarantine immediately (tagged, tracked with a work item and owner) so it stops blocking others.
2. Fix within one sprint or delete it and replace with a reliable test.
3. Common causes: time, ordering, shared state, real network, async races, resource leaks. See `ccs-systematic-debugging`.

## Coverage

- Target: 80% line coverage on new and changed code, 90%+ on domain logic, with branch coverage where the tool supports it (`pytest --cov --cov-branch`, Vitest `--coverage`; Go reports statement coverage only with `go test -cover`). Measured in CI, gated on the diff (for example `diff-cover coverage.xml --compare-branch=origin/main --fail-under=80`), not only the total.
- Coverage is a floor, not a goal. 100% coverage with weak assertions is worthless; review the assertions.
- Consider mutation testing (mutmut, Stryker, PIT, go-mutesting) for critical domain modules.

## Language quick reference

| Language | Runner | Notes |
| --- | --- | --- |
| Python | pytest, pytest-cov, hypothesis | Fixtures in `conftest.py`, `@pytest.mark.parametrize`; `pytest-randomly` for order, `pytest-xdist -n auto` for speed |
| Go | `go test -race -shuffle=on`, testify optional | Table-driven tests, `t.Run`, `t.Parallel()`, `httptest`, `t.Context()`, `testing/synctest` for time and goroutines |
| TypeScript | Vitest or Jest, Playwright for E2E | Testing Library for UI, MSW for HTTP |
| Java/Kotlin | JUnit 5 or 6 (6 needs Java 17+), AssertJ, Mockito/MockK, Testcontainers | `@ParameterizedTest` |
| Rust | `cargo test` or `cargo nextest`, `proptest`, `insta` | Unit tests in-module, integration tests in `tests/`; doc tests run only under `cargo test` |
| C# | xUnit, Shouldly or AwesomeAssertions, NSubstitute | `[Theory]` with `[InlineData]`; FluentAssertions 8+ needs a paid licence for commercial use |
| C++ | GoogleTest, Catch2 | Run under ASan/UBSan in CI |
| SQL/BigQuery | Dataform assertions, dbt tests, unit tests on fixtures | See `ccs-bigquery-dataform` |
| Bash | bats-core | ShellCheck first |

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It is too simple to test." | Then the test takes thirty seconds. Simple code changes too. |
| "I will add tests after it works." | You will test the implementation you wrote rather than the behaviour required, and probably skip it under deadline. |
| "Mocking everything makes it a unit test." | It makes it a test of your mocks. Use fakes and test behaviour. |
| "This test is flaky, just rerun." | Retries hide real race conditions that will hit production. Quarantine and fix. |
| "Coverage is 85%, we are fine." | Coverage measures execution, not verification. Check what is asserted. |

## Verification checklist

- [ ] Each new behaviour has a test that I saw fail before the implementation (quote the failing output).
- [ ] Boundaries, invalid input and dependency failures are covered.
- [ ] Tests are deterministic, independent and pass with `-race`/parallel mode where available.
- [ ] No real personal or client data in fixtures.
- [ ] Full suite passes; coverage on changed code meets the target.
