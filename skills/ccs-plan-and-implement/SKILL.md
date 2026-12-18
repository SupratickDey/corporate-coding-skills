---
name: ccs-plan-and-implement
description: Plan and deliver multi-step changes - clarify, short spec, step plan with verification, small increments. Use for features or changes spanning several steps.
---

# Plan and Implement

Most failed changes fail before the first line of code: the wrong problem was solved, or the right problem was solved in one giant unreviewable step. This skill prevents both.

## When to use

- New features, endpoints, jobs, screens or services.
- Changes that touch more than two files or more than one layer.
- Migrations, upgrades and cross-cutting changes.
- Any request where you cannot state the acceptance criteria in one sentence.

Skip the written spec for a trivial, well-specified change (rename, one-line fix), but still verify.

## Phase 1: Understand

1. Restate the request as a problem statement: who needs what, and why.
2. Explore the codebase before designing:
   - Find where similar features live and copy their structure.
   - Read the relevant data models, interfaces and tests.
   - Identify the build, test and lint commands and run them once to get a baseline. Record pre-existing failures so you do not get blamed for them, and so you do not "fix" them out of scope.
3. List what you do not know. Ask the human only the questions whose answers change the design. Batch them; do not drip-feed questions.
4. For Standard and Deep decisions (see `ccs-critical-analysis`), compare at least two real options plus the status quo and challenge the leading one before writing the spec. Treat suggested designs, including LLM-generated ones, as hypotheses to verify.

Questions worth asking:
- What is the expected behaviour for empty, invalid, duplicate and very large inputs?
- Who calls this, at what volume, with what latency budget (state it as a number, for example p95 under 300 ms at 50 rps)?
- Does it touch personal, financial or client data, or change who may do what (authn, authz, tenancy)?
- Is backward compatibility required (API clients, stored data, events)?
- What is explicitly out of scope?
- How will we know it works in production (metric, log, dashboard)?

## Phase 2: Specify

Write a short spec, in the PR description, an issue, or `docs/specs/<name>.md` for larger work. Keep it to one screen.

```markdown
## Goal
One sentence: the user-visible outcome.

## Acceptance criteria
- Given <context>, when <action>, then <observable result>.
- (3 to 7 criteria; each must be testable)

## Out of scope
- Things a reader might assume are included but are not.

## Design notes
- Components touched, data model changes, API contract, key decisions and the alternatives rejected.

## Risks
- Migration, performance, security and privacy (data touched, authorization changes, threat to check with `ccs-secure-coding`), rollout risks and their mitigations.

## Rollout
- Feature flag, migration order, backfill, monitoring (metric, alert or log that proves it works), rollback steps.
```

Get explicit agreement on the spec before implementing anything that is expensive to redo (schema changes, public APIs, multi-day work).

## Phase 3: Plan

Break the work into **vertical slices**: each slice delivers a thin, working, testable path through all layers, rather than building all of layer A, then all of layer B.

Rules for the plan:
- Each step is completable in under about two hours and leaves the build green.
- Each step names the files it touches and the **verification** that proves it works.
- Order steps so the riskiest unknown is resolved first (spike it if needed).
- Separate refactoring steps from behaviour-changing steps.
- Mark steps that are independent (no shared files, no ordering); they may be delegated, and run in parallel only under the conditions in `ccs-subagent-driven-development`. Everything else runs in sequence.
- A spike answers one named question, is time-boxed (at most half a day), and its code is discarded; keep only the finding.
- Schema and contract changes go first and are backward compatible (expand, migrate, contract).

Example plan:

```markdown
1. Add `refund_requests` table migration (expand only). Verify: migration up/down runs on local Postgres; existing tests pass.
2. Domain: `RefundPolicy.evaluate()` with unit tests for full, partial, expired and duplicate cases. Verify: `pytest tests/domain/test_refund_policy.py`.
3. Repository + service `RefundService.request()` behind interface. Verify: service tests with fake repository.
4. HTTP endpoint `POST /v1/orders/{id}/refunds` with validation and idempotency key. Verify: API tests for 201, 400, 404, 409.
5. Emit `refund.requested` event and metric `refunds_requested_total`. Verify: integration test asserts event; metric visible at /metrics.
6. Docs: OpenAPI, README section, CHANGELOG. Verify: OpenAPI lint passes.
```

## Phase 4: Implement

For each step:

1. Write or update the test that defines the step's behaviour (see `ccs-test-driven-development`). Watch it fail for the right reason.
2. Write the minimum code to pass it.
3. Run the step's verification plus the broader suite for the touched package.
4. Refactor only within what you just wrote, with tests green.
5. Commit with a Conventional Commit message (see `ccs-git-workflow`). One step, one commit is a good default.
6. Update the plan: mark the step done, note anything learned, adjust later steps if reality differs.

Rules while implementing:
- Do not start step N+1 with step N red.
- If a step balloons past its estimate, stop and re-plan instead of pushing through.
- If you discover the spec is wrong, stop and raise it. Do not silently implement something different.
- Keep the scope fence: new ideas go into a "follow-ups" list, not the current diff.

## Phase 5: Finish

- Run the full test suite, linters and type checks.
- Self-review the complete diff using `ccs-code-review`.
- Walk the acceptance criteria one by one and record how each is verified.
- Check the rollout items: flag default, migration order, dashboards or alerts updated, rollback tested or at least written down.
- Write the PR description: summary, linked work item, how to test, risks, rollout and rollback, screenshots for UI.
- List follow-ups as separate work items.

## Working with long tasks and context limits

- Keep the plan in the PR description or a `PLAN.md` on the branch (delete it before merge) and update it as you go, so a fresh session or another engineer can resume. Subagent runs keep theirs in the git-ignored scratchpad.
- To execute a multi-task plan with subagents, follow `ccs-subagent-driven-development`: one checkout, one git-ignored scratchpad with a progress ledger, one implementer at a time, and a fresh review per task.
- When handing off, write a short handoff note: goal, done, in progress, next step, open questions, commands to run.
- Never rely on memory of an earlier session for facts; re-read the code.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Planning slows me down." | Ten minutes of planning saves hours of rework. Scale the plan to the task, but always have one. |
| "I will build all the backend first, then the frontend." | Horizontal layers hide integration problems until the end. Slice vertically. |
| "The spec is obvious." | Then writing it takes two minutes. Unwritten specs diverge between people. |
| "I will write tests at the end." | Tests written last test what the code does, not what it should do. |
| "One big PR is easier to review in context." | Review quality collapses above about 400 lines. Stack small PRs. |

## Verification checklist

- [ ] Problem statement and acceptance criteria written and agreed.
- [ ] Plan has steps with explicit verification each.
- [ ] Every step was committed with tests green.
- [ ] Every acceptance criterion maps to a test or a documented manual check.
- [ ] Follow-ups captured as work items, not left as TODOs without references.
