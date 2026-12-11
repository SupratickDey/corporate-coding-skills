---
name: ccs-edge-cases
description: Systematic edge-case standard - a catalogue of boundary and failure scenarios with the tests that cover them, for inputs and collections, numbers (overflow, floating point, NaN, rounding, division), money and currency, text and Unicode (normalisation, case, grapheme length, encodings, invisible characters), dates and time (time zones, DST, leap years, month ends, clocks), identifiers, null and missing values, files and paths, networks and external dependencies, concurrency and ordering, resource exhaustion, distributed systems, security inputs, localisation and configuration, plus how to use property-based and fuzz testing to find edge cases automatically. Use when designing, implementing, testing or reviewing any function, API, job or UI, when writing test plans, or after a production bug caused by an unexpected input or condition.
---

# Edge Cases

Most production bugs live at the edges: the empty list, the 31st of the month, the second retry, the emoji in a name, the full disk. This skill is a checklist to walk deliberately, plus techniques to find edges automatically. Runnable property-based test examples are in `references/edge-case-tests.md`. Concurrency-specific edges are covered in depth in `ccs-concurrency-parallelism`.

## When to use

- Designing a function, endpoint, job, schema or screen: list the edges before writing code.
- Writing tests (see `ccs-test-driven-development`): each relevant edge becomes a test case.
- Reviewing code (see `ccs-code-review`): ask which edges the change handles.
- Post-incident: add the edge that caused the bug, and its relatives, to the tests.

## How to apply

1. For each input, output and dependency, walk the relevant sections below.
2. Decide the intended behaviour for each edge (reject, clamp, handle, or document as unsupported). An edge with no decision is a bug waiting to happen.
3. Encode the decision in validation and types (see `ccs-secure-coding` for validation at boundaries).
4. Write a test per decision; use property-based tests for whole input spaces and fuzzing for parsers.

## 1. Inputs and collections

- Empty: `""`, `[]`, `{}`, empty file, empty request body, zero rows returned.
- One element; two elements (first pairwise logic); many; exactly at the limit; limit plus one.
- Very large: maximum page size, megabyte strings, deeply nested JSON (recursion limits), million-row files.
- Duplicates: repeated IDs in a batch, the same request twice, duplicate keys in JSON objects.
- Order: unsorted input, reverse order, stable sort requirements, ties in sort keys.
- Missing vs null vs empty vs default: `{"name": null}`, `{}`, `{"name": ""}` usually mean different things; decide and document.
- Unknown fields and enum values from newer clients or providers (tolerate or reject deliberately).
- Wrong types: string where number expected, number as string, boolean as `"true"`.

## 2. Numbers

| Edge | Risk | Handling |
| --- | --- | --- |
| Zero, negative, maximum and minimum values | Division by zero, negative quantities, overflow | Validate ranges; checked arithmetic in languages that overflow silently (C, C++, Go, Java, C#, Rust in release mode) |
| Integer overflow | Wraps around (or is undefined behaviour in C/C++ signed types) | 64-bit types for counters and money in minor units; checked or saturating operations |
| Floating point | `0.1 + 0.2 != 0.3`; precision loss above 2^53 for doubles | Decimal types or integer minor units for money; compare floats with tolerance |
| `NaN`, `Infinity`, `-0.0` | `NaN != NaN`, sorting and JSON serialisation break | Reject at validation unless required; JSON has no NaN |
| Rounding | Different modes (half-up, half-even), rounding at each step vs at the end | Specify mode and step; banker's rounding for financial aggregates if required |
| Percentages and ratios | Denominator zero; sum of rounded parts not 100% | Guard zero denominators; allocate remainders (largest remainder method) |
| Large IDs in JavaScript | Integers above 2^53 lose precision in `Number` | Send 64-bit IDs as strings |
| Parsing | Locale decimal separators (`1,5`), thousands separators, leading zeros, scientific notation | Locale-aware parsing at the UI only; canonical formats in APIs |

## 3. Money and currency

- Store amounts as integer minor units or decimals with currency; never floats.
- Currencies with 0 decimals (JPY, KRW) and 3 decimals (BHD, KWD, OMR).
- Splitting amounts (instalments, taxes, refunds) so parts add up exactly to the total.
- Multi-currency totals: never add amounts of different currencies; convert with a dated rate.
- Negative amounts for refunds and credits; zero-amount transactions.
- Rounding of taxes per line vs per invoice (follow the jurisdiction's rule).

## 4. Text and Unicode

| Edge | Example | Handling |
| --- | --- | --- |
| Length in bytes vs code points vs graphemes | A family emoji is several code points; "e" plus a combining accent is one grapheme | Define limits in the unit that matters (storage bytes vs user-visible characters); use grapheme-aware libraries for UI truncation |
| Normalisation | "e with acute" as one code point (NFC) or two (NFD) compare unequal | Normalise to NFC on input for comparison and uniqueness |
| Case folding | Turkish dotted and dotless i; German sharp s uppercases to "SS" | Use full Unicode case folding for comparisons (Python `casefold()`, ICU case folding); .NET `ToUpperInvariant` and `OrdinalIgnoreCase` map one character to one character and do not equate "\u00df" with "SS"; `citext` or collations in databases |
| Invisible and confusable characters | Zero-width spaces, non-breaking spaces, homoglyphs in usernames | Strip or reject in identifiers; confusable detection for security-relevant names |
| Right-to-left and bidirectional text | Arabic, Hebrew, bidi control characters in filenames | Isolate user text in UIs; reject bidi controls in code and identifiers |
| Surrogate pairs | JavaScript string length counts UTF-16 units; slicing can split a character | Iterate by code points or graphemes |
| Encodings | Latin-1 vs UTF-8, byte order marks, invalid UTF-8 | UTF-8 everywhere; decode explicitly; reject or replace invalid sequences deliberately |
| Whitespace | Leading and trailing spaces, tabs, CRLF vs LF | Trim where meaningful; normalise line endings on input |
| Names and addresses | Single names, very long names, apostrophes (O'Brien), hyphens, non-Latin scripts | Do not over-validate names; one free-text field often beats first and last name |
| Emails | Plus addressing, case of local part, internationalised domains | Validate format loosely, verify by sending; normalise domain case only |

## 5. Dates and time

| Edge | Handling |
| --- | --- |
| Time zones | Store instants in UTC; store the user's IANA time zone (`Asia/Kolkata`, not `+05:30`) when local meaning matters |
| DST transitions | Some local times do not exist (spring forward) and some occur twice (fall back); scheduling "every day at 02:30" must define behaviour |
| Non-hour offsets | `+05:30`, `+05:45`, `+12:45` exist; do not assume whole hours |
| Month ends | Adding one month to 31 January; billing on the 29th to 31st; last business day |
| Leap years | 29 February; age and anniversary calculations; 366-day years |
| Leap seconds | Rare; some platforms smear them (for example large cloud NTP services) while others step the clock; never assume minutes have exactly 60 seconds in astronomy or telemetry contexts |
| Week definitions | ISO weeks (week 1 contains the first Thursday); week 53; locale week start (Sunday vs Monday) |
| Fiscal calendars | Fiscal years not starting in January; 4-4-5 calendars |
| Date-only values | A birthday is a date, not an instant; never convert it through time zones |
| Clocks | Wall clocks jump (NTP, manual changes); measure durations with monotonic clocks; inject clocks in tests |
| Clock skew between machines | Do not compare timestamps from different hosts for ordering |
| Far past and future | Year 1970 defaults, year 2038 for 32-bit `time_t`, `9999-12-31` sentinels |
| Parsing | Ambiguous formats (`03/04/2026`); always use ISO 8601 in APIs |

## 6. Identifiers and keys

- Uniqueness under concurrency: enforce with database constraints, not checks in code.
- Case sensitivity of identifiers (emails, usernames, SKUs); trailing spaces.
- Collisions in generated IDs and hashes; use UUIDv4/v7 or database sequences, not timestamps or short random strings.
- Enumerable IDs exposing data (sequential IDs in URLs; see object-level authorization in `ccs-secure-coding`).
- Deleted and re-created entities reusing natural keys.

## 7. Files and paths

- Empty files, huge files, files still being written, partially uploaded files.
- Encodings, BOMs, CRLF line endings, trailing newline missing.
- CSV: quoted fields with commas and newlines, different delimiters, header variations, formula injection (cells starting with `=`, `+`, `-`, `@`, tab `0x09` or carriage return `0x0D` when exported for spreadsheets).
- Paths: spaces, Unicode, very long paths (Windows `MAX_PATH`), case-insensitive file systems (macOS, Windows), reserved names (`CON`, `NUL` on Windows), path traversal (`../`).
- Permissions denied, read-only file systems (containers), disk full, file locked by another process.
- Concurrent writers: use atomic write-to-temp-then-rename.

## 8. Networks and external dependencies

- Timeouts (connect vs read), slow responses that still succeed, partial responses, truncated bodies.
- Connection resets, DNS failures, TLS errors, certificate expiry.
- HTTP 429 with `Retry-After`, 5xx, 3xx redirects, unexpected content types, HTML error pages instead of JSON.
- Responses that succeed but are empty, paginated beyond what you expect, or contain unknown fields.
- Duplicate deliveries, out-of-order events, events for entities that do not exist yet (see `ccs-messaging-queues`).
- The request succeeded on the server but the response was lost: the client must be able to retry safely (idempotency keys).
- Dependency rate limits and quotas reached; credentials rotated mid-operation.

## 9. Concurrency and ordering

- Two users editing the same record; double submission of a form; parallel requests with the same idempotency key.
- Cache stampede after expiry; thundering herd after an outage.
- Process killed mid-operation (crash between database write and event publish: use the outbox pattern).
- Retries after partial success; at-least-once processing duplicates.
- See `ccs-concurrency-parallelism` for detection and prevention.

## 10. Resource exhaustion

- Disk full (logs, temp files, database volumes), inode exhaustion.
- Memory limits (OOM kill), file descriptor limits, ephemeral port exhaustion, thread limits.
- Connection pool exhausted; database `max_connections` reached.
- Quotas and rate limits in cloud APIs; certificate and token expiry.
- Large tenants: one tenant with 100 times the data of others (pagination, timeouts, hot partitions).

## 11. Distributed systems and deployments

- Network partitions; split brain; leader changes during an operation.
- Mixed versions during a rolling deploy: old and new code reading and writing the same data and messages (expand and contract, see `ccs-database-design`).
- Replica lag: read-your-own-writes failures after a write.
- Region or zone failure; DNS caching of failed endpoints.
- Scheduled jobs overlapping when a run takes longer than its interval.
- Feature flags toggled during a request.

## 12. Security-relevant inputs

- Injection payloads (SQL, shell, template, LDAP), XSS strings, path traversal, oversized headers, JSON with duplicate keys or deep nesting, zip bombs, XML entities.
- Authorization edges: another tenant's ID, a deleted user's token, an expired session mid-workflow, role changes mid-session.
- See `ccs-secure-coding` and `ccs-security-testing`.

## 13. Localisation, accessibility and configuration

- Locales with different number, date and currency formats; pluralisation rules; text expansion (German is often 30% longer); right-to-left layouts.
- Screen readers, keyboard-only users, 200% zoom, reduced motion (see `ccs-html-css`).
- Missing or invalid configuration at startup (fail fast), configuration changed at runtime, feature flags off, environment differences.

## Finding edge cases automatically

- **Property-based testing**: state properties that must hold for all inputs (round trips, invariants, idempotence, commutativity, "never negative", "sum of parts equals total") and let the framework generate inputs, including edges, and shrink failures to minimal examples. Tools: Hypothesis (Python), fast-check (JavaScript/TypeScript), jqwik (Java), FsCheck and CsCheck (.NET), proptest (Rust), Go native fuzzing and `rapid`, ScalaCheck, StreamData (Elixir), PropEr.
- **Fuzzing**: for parsers, decoders and anything handling untrusted bytes (Go fuzzing, cargo-fuzz, libFuzzer, Atheris, Jazzer).
- **Mutation testing**: checks whether tests detect changed boundaries (`<` vs `<=`): mutmut, Stryker, PIT.
- **Boundary value analysis and equivalence partitioning**: for each range, test min, min plus one, a typical value, max minus one, max, and both just outside.
- **Production data shapes**: analyse anonymised distributions (longest names, largest tenants) to choose realistic extremes; never copy raw personal data into tests.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Users will never enter that." | Users, integrations and attackers enter everything eventually. Decide the behaviour now. |
| "We only operate in one time zone." | Servers, users, partners and DST transitions disagree. Store UTC and the zone. |
| "Floats are fine for this amount." | Rounding errors accumulate and reconciliation fails. Use decimals or minor units. |
| "The happy path test covers it." | Edges are where the bugs are. Add the empty, maximum and failure cases. |
| "Property-based tests are overkill." | They find the edges you did not think of, in seconds, and shrink them to readable examples. |

## Verification checklist

- [ ] Each input and dependency was walked against the relevant sections, with a decided behaviour per edge.
- [ ] Validation and types encode those decisions at the boundary.
- [ ] Tests cover empty, one, many, limit, limit plus one, invalid, duplicate and failure cases.
- [ ] Money, time, text and identifier edges handled with the specific rules above.
- [ ] Property-based tests for core logic; fuzzing for parsers; mutation testing for critical boundaries.
- [ ] External failures (timeouts, 429, 5xx, duplicates, out-of-order) and resource exhaustion are tested or explicitly handled.
