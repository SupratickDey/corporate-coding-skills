# Context and Memory Templates

## 1. AGENTS.md skeleton (shared instruction file)

Keep it under about 200 lines. Link to details instead of inlining them.

````markdown
# AGENTS.md

## Purpose
One paragraph: what this repository is and who uses it.

## Commands
| Task | Command |
| --- | --- |
| Install | `make setup` |
| Lint and format | `make lint` |
| Unit tests | `make test` |
| Integration tests | `make test-integration` (needs Docker) |
| Run locally | `make run` (http://localhost:8080) |

## Architecture map
- `cmd/api/`: HTTP entry point (wiring only)
- `internal/billing/`: invoices and payments domain
- `internal/platform/`: config, logging, database
- Decisions: `docs/adr/`

## Conventions that differ from defaults
- Money is stored in integer minor units with an ISO 4217 currency column.
- All queries are tenant-scoped through `store.TenantScoped`.

## Gotchas
- `make test-integration` fails if port 5432 is in use; stop local Postgres first.

## Standards
Load the matching `ccs-*` skill before working in an area (see the baseline skill map).

## Do not
- Read or print `.env` or files under `secrets/`.
- Run migrations or deploys against shared environments.
````

## 2. CLAUDE.md and GEMINI.md

```markdown
# CLAUDE.md
@AGENTS.md

## Claude Code notes
- Use the `ccs-code-reviewer` subagent before opening a PR.
```

```markdown
# GEMINI.md
@./AGENTS.md
```

## 3. Path-scoped rule (Claude Code `.claude/rules/database.md`)

```markdown
---
paths:
  - "migrations/**"
  - "internal/store/**"
---

# Database rules
- Follow expand and contract for every schema change (see `ccs-database-design`).
- New tables need a primary key, `tenant_id` and row-level security.
```

## 4. PLAN.md (task memory)

```markdown
# Plan: <task title> (PROJ-123)

## Goal
One sentence.

## Acceptance criteria
- [ ] ...

## Steps
1. [x] Migration for refund_requests (verified: migrate up/down on local DB)
2. [ ] Domain RefundPolicy with tests (verify: `pytest tests/domain/test_refund_policy.py`)
3. [ ] API endpoint with validation and idempotency

## Decisions
- 2026-12-11: refunds limited to 30 days per finance policy (ticket PROJ-118).

## Open questions
- Partial refunds for bundles?

## Status
Step 2 in progress; tests for expired window failing as expected.
```

## 5. Handoff note

```markdown
# Handoff: <task> (PROJ-123)

- Goal: <one sentence>
- Branch: feat/PROJ-123-refunds, last commit abc1234
- Done and verified: steps 1 and 2 in PLAN.md (tests pass: `make test`)
- In progress: step 3, handler written, validation tests missing
- Next concrete step: add tests for 400/404/409 in `internal/billing/http_test.go`
- Open questions: partial refunds for bundles (asked product, no answer yet)
- Commands: `make test`, `make run`, `curl -X POST localhost:8080/v1/orders/o1/refunds`
- Watch out: fixtures in `testdata/orders.json` are shared with other tests
```

## 6. Subagent brief

```markdown
Goal: Find every place that builds SQL with string formatting in this repository.
Context: Go service; data access lives in internal/store and internal/report.
Scope: read-only. Do not modify files.
Standards: ccs-secure-coding (SQL injection section).
Acceptance criteria: AC1 every non-test .go file under internal/ searched (list the count); AC2 each hit has path:line and a risk level.
Non-goals: no fixes, no files outside internal/.
Output: start with `CRITERIA: N of 2 met`, then a list of `path:line - snippet - risk (high/medium/low)`, at most 40 lines, then a one-line summary.
```

## 7. Decision log entry (lightweight, before an ADR)

```markdown
| Date | Decision | Reason | Alternatives rejected | Owner |
| --- | --- | --- | --- | --- |
| 2026-12-11 | Use cursor pagination for /v1/orders | Offsets degrade past 100k rows | Offset pagination | PROJ-130 |
```
