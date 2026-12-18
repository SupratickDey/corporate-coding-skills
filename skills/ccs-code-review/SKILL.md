---
name: ccs-code-review
description: Code review standard - review order, severity labels, checklists, comment etiquette, AI-written code. Use when reviewing code or preparing a change for review.
---

# Code Review

Code review exists to catch defects, spread knowledge and keep the codebase coherent. It is not a style contest and not a gate to show seniority. Reviews must be fast, specific and kind.

## When to use

- Reviewing someone else's PR or diff (human or agent authored).
- Self-review before opening a PR. Every author reviews their own diff first.
- Responding to feedback on your PR.

Related skills: `ccs-pr-review` for carrying out a review on a pull request (fetching, posting inline comments, re-review, merge readiness) and `ccs-review-feedback` for handling the comments you receive.

## Service levels

- First response within one working day; within four working hours for PRs labelled `urgent` or blocking.
- Prefer small PRs. If a PR exceeds about 400 changed lines (excluding generated files and lockfiles), the reviewer may ask for a split before reviewing in depth.
- At least one approval from a code owner. Two approvals for security-sensitive code (auth, payments, crypto, PII handling, infrastructure) and for schema changes on shared data.
- CI must be green before approval. Reviewers do not review red builds beyond a quick sanity pass.

## Review order (highest value first)

1. **Context.** Read the PR description and linked work item. Do you understand the goal? If not, ask before reading code.
2. **Design.** Is this the right change, in the right place, at the right level of abstraction? Would a simpler approach work? Catch design problems before line-level comments.
3. **Correctness.** Does it do what it claims, for all inputs, including edge cases and failure paths?
4. **Security and data protection.** See the checklist below and `ccs-secure-coding`.
5. **Tests.** Do tests prove the behaviour? Would they fail if the code were wrong?
6. **Operability.** Logging, metrics, errors, config, migrations, rollback.
7. **Readability and maintainability.** Names, structure, comments, consistency with the codebase.
8. **Style.** Only what the formatter and linter cannot catch. Never argue about formatting a tool owns.

## Severity labels

Prefix every comment with a label so authors know what blocks merge.

| Label | Meaning | Blocks merge |
| --- | --- | --- |
| `blocker:` | Bug, security issue, data loss risk, broken contract, missing tests for core behaviour | Yes |
| `major:` | Design or maintainability problem that will cost us soon | Yes, unless agreed to defer with a work item |
| `minor:` | Improvement worth making, small cost | No, author decides |
| `nit:` | Trivial preference | No |
| `question:` | Reviewer does not understand; needs an answer, maybe a comment in code | Until answered |
| `praise:` | Something done well | No |

## Checklists

### Correctness
- [ ] Logic matches the acceptance criteria; edge cases (empty, null, zero, max, duplicates, unicode, time zones) handled.
- [ ] Error paths handled with context; no swallowed errors; resources closed on all paths.
- [ ] Concurrency safe: shared state protected, no races, no deadlocks, idempotent where retried (see `ccs-concurrency-parallelism`).
- [ ] Edge cases decided and tested (see `ccs-edge-cases`).
- [ ] Numeric correctness: money in decimal or integer minor units, no float equality, overflow considered.
- [ ] Time handled in UTC internally with explicit time zones at the edges.
- [ ] Backward compatibility of APIs, events, stored data and config preserved or versioned.

### Security and data protection
- [ ] All external input validated at the trust boundary; allow-lists over deny-lists.
- [ ] Queries parameterized; no string-built SQL, shell commands or HTML.
- [ ] Authorization checked on every resource access, including object-level (tenant/user owns this record).
- [ ] No secrets, tokens or credentials in code, tests, logs or config committed.
- [ ] Personal data minimized, masked in logs, encrypted where required, and retention respected.
- [ ] New dependencies justified, maintained, licence-compatible, and pinned.
- [ ] LLM features: prompt injection, output validation, data sent to model providers reviewed (see `ccs-genai-engineering`).

### Design
- [ ] Single responsibility; layers respected (no SQL in handlers, no HTTP in domain).
- [ ] No premature abstraction or speculative generality; no duplication of existing utilities.
- [ ] Public interfaces are small, typed and documented.
- [ ] Change is consistent with existing patterns in the repo, or the PR explains why it diverges.

### Tests
- [ ] New behaviour and bug fixes have tests; tests would fail if the code were broken.
- [ ] Tests are deterministic and independent; no sleeps, real network, or shared mutable state.
- [ ] Test names describe behaviour; assertions are specific.

### Operability
- [ ] Structured logs at correct levels with correlation IDs; no sensitive data in logs.
- [ ] Metrics or traces added for new critical paths.
- [ ] Config validated at startup; defaults safe.
- [ ] Migrations are reversible or have a documented rollback; large backfills are batched.
- [ ] Feature flag or staged rollout for risky changes.

### Readability
- [ ] Names reveal intent; functions are short and do one thing.
- [ ] Comments explain why; no commented-out code; TODOs reference work items.
- [ ] Docs, README, OpenAPI and CHANGELOG updated where behaviour or interfaces changed.

## Writing review comments

- Be specific and actionable. Point to the line, explain the problem, suggest a fix (use suggestion blocks where the platform supports them).
- Explain the *why*: "This query runs per item inside the loop, so a 500-item order makes 500 round trips. Batch with `WHERE id IN (...)`."
- Critique the code, never the person. "This function" not "you".
- Ask questions when unsure instead of asserting: "Could this be called concurrently from the worker? If so we need a lock."
- Acknowledge good work with `praise:`.
- Do not request changes for personal preference. If it is not in our standards and not objectively better, it is a `nit:` at most.
- If a thread passes three back-and-forth rounds, move to a call and record the outcome in the PR.

## For authors

- Self-review your diff first, using this skill's checklists. Remove debug code and unrelated changes.
- Write a PR description: what and why, linked work item, how to test, risks, rollout and rollback, screenshots for UI changes.
- Keep PRs small and focused. Stack dependent PRs instead of one large one.
- Respond to every comment: fix it, or explain why not. Resolve threads only after the reviewer agrees, or when the fix is obvious.
- Do not push large unrelated changes after review has started; it resets the reviewer's context.
- Disagree openly and with reasons. Escalate to the tech lead if stuck, not around the reviewer.
- Handle the comments you receive with `ccs-review-feedback`: read them all, clarify unclear items first, verify each one, and reply in its thread with the fix or the evidence.
- Verify review findings before applying them, including findings from AI reviewers: reproduce the issue and confirm the cited line says what the finding claims. Accept, reject with evidence, or investigate (see `ccs-critical-analysis`).

## Reviewing AI-generated code

Agent-written code needs the same review as human code, with extra attention to:
- Plausible but non-existent APIs, flags or library functions. Verify against docs or by running it.
- Over-engineering: unrequested abstractions, config options, and defensive code for impossible cases.
- Tests that assert the implementation rather than the requirement, or that mock the unit under test.
- Silently changed behaviour outside the stated scope.
- Hardcoded sample values, placeholder credentials or TODOs left in.
- Licence-incompatible code copied verbatim from elsewhere.
- Tests deleted, skipped or weakened, thresholds or lint rules loosened, or scope silently narrowed against the work item's acceptance criteria.
- Claims such as "tests pass" with no command output; re-run them.

## Requesting a review from an agent

- Give the reviewer a review package, not your session history: the commit list, stat and `git diff -U10` from the recorded base to the head, written to a file in the task scratchpad (`ccs-subagent-driven-development` provides `scripts/review-package.sh`).
- Add the requirements (work item or plan task) and the constraints the change must meet, and dispatch a reviewer agent such as `ccs-code-reviewer` with read-only tools.
- Do not tell the reviewer what not to flag. Verify its findings afterwards (`ccs-review-feedback`).

## Agent review output format

When an agent performs a review, report findings in this structure, highest severity first:

```markdown
## Summary
One paragraph: what the PR does and the recommended verdict (approve / request changes / comment); a human reviewer sets the actual verdict.

## Findings
1. blocker: path/to/file.py:42 - <problem>. <why it matters>. Suggested fix: <fix>.
2. major: ...
3. minor: ...

## Tests and verification
What was run, what passed, what was not verified.

## Praise
What was done well.
```

When the brief asks for a status block (`ccs-subagent-driven-development`), it comes before `## Summary`.

Only report findings you have verified by reading the code (and running it where possible). Mark anything uncertain as `question:`.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "LGTM, the author is senior." | Seniors ship bugs too. Review the code, not the author. |
| "Too big to review properly, approving." | Ask for a split. Rubber-stamped large PRs are where incidents come from. |
| "CI passed so it is correct." | CI only checks what tests exist. Review whether the tests are adequate. |
| "I will fix it in a follow-up PR." (author) | Acceptable only for non-blockers, with a linked work item. |
| "This nit is important to me." | If it is not in the standards and a tool cannot enforce it, it does not block merge. |

## Verification checklist

- [ ] I understood the goal before reading the code.
- [ ] Every blocking comment states the problem, the impact and a fix.
- [ ] Security, tests and operability checklists were walked, not skimmed.
- [ ] CI is green; I ran the change locally for risky or UI work.
