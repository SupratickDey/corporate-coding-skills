# Extended Edge Catalogue

Sections moved from the main skill. Walk them the same way: decide behaviour per edge, encode it, test it.

## Additional text and Unicode edges

| Edge | Example | Handling |
| --- | --- | --- |
| Right-to-left and bidirectional text | Arabic, Hebrew, bidi control characters in filenames | Isolate user text in UIs; reject bidi controls in code and identifiers |
| Surrogate pairs | JavaScript string length counts UTF-16 units; slicing can split a character | Iterate by code points or graphemes |
| Encodings | Latin-1 vs UTF-8, byte order marks, invalid UTF-8 | UTF-8 everywhere; decode explicitly; reject or replace invalid sequences deliberately |
| Whitespace | Leading and trailing spaces, tabs, CRLF vs LF | Trim where meaningful; normalise line endings on input |
| Names and addresses | Single names, very long names, apostrophes (O'Brien), hyphens, non-Latin scripts | Do not over-validate names; one free-text field often beats first and last name |
| Emails | Plus addressing, case of local part, internationalised domains | Validate format loosely, verify by sending; normalise domain case only |

## Additional date and time edges

| Edge | Handling |
| --- | --- |
| Leap seconds | Rare (the last was 31 December 2016, and the CGPM decided in 2022 to stop them by 2035); some platforms smear them while others step the clock; never assume minutes have exactly 60 seconds in astronomy or telemetry contexts |
| Week definitions | ISO weeks (week 1 contains the first Thursday); week 53; locale week start (Sunday vs Monday) |
| Fiscal calendars | Fiscal years not starting in January; 4-4-5 calendars |
| Far past and future | Year 1970 defaults, year 2038 for 32-bit `time_t`, `9999-12-31` sentinels |
| Parsing | Ambiguous formats (`03/04/2026`); always use ISO 8601 in APIs |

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

## 14. Model-backed features

- Empty output, output cut off at the token limit (`max_tokens` or `length` finish reason), refusals, and text wrapped around the requested JSON.
- Output that parses but violates the schema or business rules: unknown enum values, invented IDs, out-of-range numbers. Validate against a schema and verify IDs exist before acting.
- Same prompt, different answer: tests assert properties and thresholds on an evaluation set, not exact strings.
- Provider timeouts, 429s and overload errors: bounded retries with backoff, a fallback or a clear failure, never an unbounded wait.
- Model or prompt version changes that shift behaviour: pin versions, re-run the evaluation set on every change.
- Input at the context limit: truncate deliberately (oldest, lowest relevance) and record that truncation happened.
- See `ccs-genai-engineering` and `ccs-secure-coding` (prompt injection).
