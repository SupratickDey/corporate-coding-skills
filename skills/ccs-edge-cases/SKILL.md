---
name: ccs-edge-cases
description: Edge-case catalogue - empty and huge inputs, numbers, Unicode, time zones, files, networks, plus property, fuzz and mutation testing. Use when hardening code or tests.
---

# Edge Cases

Most production bugs live at the edges: the empty list, the 31st of the month, the second retry, the emoji in a name, the full disk. Walk this checklist deliberately and use the techniques that find edges automatically. Runnable property-based tests: `references/edge-case-tests.md`. Concurrency edges: `ccs-concurrency-parallelism`.

## When to use

- Designing a function, endpoint, job, schema or screen: list the edges before writing code.
- Writing tests (see `ccs-test-driven-development`): each relevant edge becomes a test case.
- Reviewing code (see `ccs-code-review`): ask which edges the change handles.
- Post-incident: add the edge that caused the bug, and its relatives, as tests.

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
- Missing vs null vs empty vs default: `{"name": null}`, `{}`, `{"name": ""}` usually mean different things; decide and document (in a PATCH, absent means keep and `null` means clear).
- Pagination while data changes: offset paging skips or repeats rows when items are inserted or deleted mid-walk; use keyset cursors with a unique tie-breaker and test an insert between pages.
- Unknown fields and enum values from newer clients (tolerate or reject deliberately).
- Wrong types: string for number, number as string, boolean as `"true"`.

## 2. Numbers

| Edge | Risk | Handling |
| --- | --- | --- |
| Zero, negative, maximum and minimum values | Division by zero, negative quantities, overflow | Validate ranges; checked arithmetic in languages that overflow silently (C, C++, Go, Java, C#, Rust in release mode) |
| Integer overflow | Wraps (undefined behaviour for C/C++ signed types) | 64-bit types for counters and money in minor units; checked or saturating operations |
| Floating point | `0.1 + 0.2 != 0.3`; precision loss above 2^53 | Decimals or integer minor units for money; compare with tolerance |
| `NaN`, `Infinity`, `-0.0` | `NaN != NaN`, sorting and JSON serialisation break | Reject at validation unless required; JSON has no NaN |
| Rounding | Different modes (half-up, half-even), rounding at each step vs at the end | Specify mode and step; banker's rounding for financial aggregates if required |
| Percentages and ratios | Denominator zero; sum of rounded parts not 100% | Guard zero denominators; allocate remainders (largest remainder method) |
| Large IDs in JavaScript | Integers above 2^53 lose precision in `Number` | Send 64-bit IDs as strings |
| Parsing | Locale decimal separators (`1,5`), thousands separators, leading zeros, scientific notation | Locale-aware parsing at the UI only; canonical formats in APIs |

## 3. Money and currency

- Store amounts as integer minor units or decimals with currency; never floats.
- Currencies with 0 (JPY, KRW) or 3 decimals (BHD, KWD, OMR).
- Splitting amounts (instalments, taxes, refunds) so parts add up exactly to the total.
- Multi-currency totals: never add amounts of different currencies; convert with a dated rate.
- Negative amounts for refunds and credits; zero-amount transactions.
- Rounding of taxes per line vs per invoice (follow the jurisdiction's rule).

## 4. Text and Unicode

| Edge | Example | Handling |
| --- | --- | --- |
| Bytes vs code points vs graphemes | A family emoji is several code points; "e" plus a combining accent is one grapheme | Define limits in the unit that matters; grapheme-aware libraries for UI truncation |
| Normalisation | "e with acute" as one code point (NFC) or two (NFD) compare unequal | Normalise to NFC on input for comparison and uniqueness |
| Case folding | Turkish dotted and dotless i; German sharp s uppercases to "SS" | Use full Unicode case folding (Python `casefold()`, ICU); .NET `ToUpperInvariant` and `OrdinalIgnoreCase` do not equate "\u00df" with "SS"; `citext` or collations in databases |
| Invisible and confusable characters | Zero-width spaces, non-breaking spaces, homoglyphs in usernames | Strip or reject in identifiers; confusable detection for security-relevant names |

More text edges (bidi text, surrogate pairs, encodings, whitespace, names, emails) are in `references/extended-edge-catalogue.md`.

## 5. Dates and time

| Edge | Handling |
| --- | --- |
| Time zones | Store instants in UTC; store the IANA zone (`Asia/Kolkata`, not `+05:30`) when local meaning matters |
| DST transitions | Some local times do not exist (spring forward) and some occur twice (fall back); scheduling "every day at 02:30" must define behaviour |
| Non-hour offsets | `+05:30`, `+05:45`, `+12:45` exist; do not assume whole hours |
| Month ends | Adding one month to 31 January; billing on the 29th to 31st; last business day |
| Leap years | 29 February; age and anniversary calculations; 366-day years |
| Date-only values | A birthday is a date, not an instant; never convert it through time zones |
| Clocks | Wall clocks jump (NTP, manual changes); measure durations with monotonic clocks; inject clocks in tests |
| Clock skew between machines | Never order events by timestamps from different hosts |

More date edges (leap seconds, week definitions, fiscal calendars, far past and future, ambiguous formats) are in `references/extended-edge-catalogue.md`. Always use ISO 8601 in APIs.

## 6. Identifiers and keys

- Uniqueness under concurrency: enforce with database constraints, not checks in code.
- Case sensitivity of identifiers (emails, usernames, SKUs); trailing spaces.
- Collisions in generated IDs and hashes; use UUIDv4, UUIDv7 (RFC 9562, time-ordered) or sequences, not timestamps or short random strings.
- Enumerable IDs exposing data (sequential IDs in URLs; see object-level authorization in `ccs-secure-coding`).
- Deleted and re-created entities reusing natural keys.

## 7. Files and paths

- Empty files, huge files, files still being written, partially uploaded files.
- Encodings, BOMs, CRLF line endings, trailing newline missing.
- CSV: quoted fields with commas and newlines, delimiters, header variations, formula injection (cells starting with `=`, `+`, `-`, `@`, tab `0x09` or CR `0x0D` when exported for spreadsheets).
- Paths: spaces, Unicode, very long paths (Windows `MAX_PATH`), case-insensitive file systems (macOS, Windows), reserved names (`CON`, `NUL` on Windows), path traversal (`../`).
- Permissions denied, read-only file systems, disk full, locked files. Concurrent writers: atomic write-to-temp-then-rename.

## 8. Networks and external dependencies

- Timeouts (connect vs read), slow responses that still succeed, partial responses, truncated bodies.
- Connection resets, DNS failures, TLS errors, certificate expiry.
- HTTP 429 with `Retry-After`, 5xx, 3xx redirects, unexpected content types, HTML error pages instead of JSON.
- Responses that succeed but are empty, paginated beyond what you expect, or contain unknown fields.
- Duplicate deliveries, out-of-order events, events for entities that do not exist yet (see `ccs-messaging-queues`).
- The request succeeded on the server but the response was lost: the client must be able to retry safely (idempotency keys).
- Rate limits and quotas reached; credentials rotated mid-operation.

## 9. Concurrency and ordering

- Two users editing one record; double form submission; parallel requests with the same idempotency key.
- Cache stampede after expiry; thundering herd after an outage.
- Process killed mid-operation (crash between database write and event publish: use the outbox pattern).
- Retries after partial success; at-least-once duplicates. See `ccs-concurrency-parallelism`.

## 10 to 14. Resources, distributed systems, security inputs, localisation, model output

Walk these five checklists in `references/extended-edge-catalogue.md`: resource exhaustion (disk, memory, descriptors, pools, quotas, large tenants); distributed systems and deployments (partitions, mixed versions during rolling deploys, replica lag, overlapping jobs); security-relevant inputs (injection payloads, cross-tenant IDs, expired sessions; see `ccs-secure-coding`, `ccs-security-testing`); localisation, accessibility and configuration (locale formats, pluralisation, text expansion, fail-fast config); model-backed features (empty, truncated, malformed or refused output; model version drift).

## Finding edge cases automatically

- **Property-based testing**: state properties that must hold for all inputs (round trips, invariants, idempotence, commutativity, "never negative", "sum of parts equals total") and let the framework generate inputs, including edges, and shrink failures to minimal examples. Tools: Hypothesis, fast-check, jqwik, FsCheck and CsCheck, proptest, Go native fuzzing and `rapid`, ScalaCheck, StreamData, PropEr.
- **Fuzzing**: for parsers, decoders and anything handling untrusted bytes (Go fuzzing, cargo-fuzz, libFuzzer, Atheris, Jazzer).
- **Mutation testing**: checks whether tests detect changed boundaries (`<` vs `<=`): mutmut, Stryker, PIT, cargo-mutants.
- **Boundary value analysis and equivalence partitioning**: for each range, test min, min plus one, a typical value, max minus one, max, and both just outside.
- **Production data shapes**: use anonymised distributions (longest names, largest tenants) to pick realistic extremes; never copy raw personal data into tests.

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
