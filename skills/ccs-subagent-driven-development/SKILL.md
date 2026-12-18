---
name: ccs-subagent-driven-development
description: Running plans through subagents in one checkout - scratchpad, ledger, briefs and reports as files, review loop, parallel rules, resuming. Use when delegating multi-step work.
---

# Subagent-Driven Development

An orchestrator plans, dispatches and verifies; subagents do focused work with fresh context. All of them work in **one checkout** and coordinate through **files in one git-ignored scratchpad**, never through pasted text or per-agent copies of the repository. The orchestrator's context is the scarce resource: it holds rulings and status lines, while briefs, reports and diffs stay on disk. Adapted from the Superpowers subagent-driven-development method (see `docs/REFERENCES.md`).

## When to use

Plans with two or more tasks when the agent can dispatch subagents; work that may outlive a context compaction; several read-only investigations that can run at once. Not for a single small change.

## Core rules

1. **One checkout per piece of work, not per agent.** Work on a feature branch in the existing checkout. No clone, `git worktree` or `isolation: worktree` per subagent (in Claude Code that setting by default branches from the default branch, not your `HEAD`). One extra worktree for the whole piece of work only when the human asks or the main checkout must stay usable during a long run; base it on the current `HEAD`, run every task in it, and remove it at the end.
2. **One scratchpad per task**: `SCRATCH=$(bash <skill-dir>/scripts/scratchpad.sh TASK_SLUG)`, run by absolute path from the project's working tree (or with `-C <repo>`). It holds `ledger.md`, `constraints.md`, briefs, reports and review packages. Never run it from inside the skill directory (it may be its own git clone), never read or write another task's scratchpad, and add `.agent-scratch/` to `.dockerignore` before building images.
3. **Files, not pastes.** Briefs and reports are files; a dispatch is a few lines naming the brief path; a reply is a status block of at most 10 lines.
4. **Constraints once.** Global constraints (exact values, interfaces, definition of done, standards) live in `$SCRATCH/constraints.md`; every brief references it by path instead of copying it.
5. **Implementers run one at a time.** Parallel dispatch only for read-only work, or for writers on disjoint, listed files under "Parallel work".
6. **Subagents do not dispatch subagents.** State it in every brief; the shipped agents have no `Agent` tool, and custom agents should omit `Agent` from `tools` or list it in `disallowedTools`. For built-in agents, set `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` if nesting must be off.
7. **The ledger is the source of truth.** Append a line after every dispatch, review, fix round and ruling. After compaction trust `ledger.md` and `git log`, and never re-dispatch a task marked complete.
8. **Every task gets a fresh reviewer**; self-review never replaces it.
9. **Name the model and bound the run for every dispatch** (roles table below); an omitted model inherits the orchestrator's, often the most expensive.
10. **Stop and ask only for** irreversible or destructive operations, security-sensitive actions, unauthorised side effects outside the checkout (push to a shared branch, merge, publish, deploy), or a plan so broken that every option is a guess. Decide everything else and record the ruling (`ccs-critical-analysis`).
11. **Goal discipline.** Every brief states Goal, numbered acceptance criteria (AC1..ACn) and Non-goals. The agent restates them directly below the status block of its report, re-reads the brief before reporting, and returns `CRITERIA: N of M met`; `DONE` needs N equal to M. Forbidden: skipping or weakening tests, mocking the unit under test, stubbing with TODO, claiming unverified facts as verified, silently narrowing or widening scope, partial work as `DONE`. The orchestrator checks each report against the criteria and handles drift by re-briefing or rejecting and resuming (`references/goal-discipline.md`).

## When to delegate

| Delegate | Do it yourself |
| --- | --- |
| A task needs reading many files you will not need again | A change to one or two files you already have open |
| Independent read-only questions can run at once | The answer is one search away |
| Plan tasks with clear briefs and tests | Tightly coupled edits across the same files |
| Work long enough that your context may compact | Anything where writing the brief costs more than doing the work |

A subagent starts cold and re-reads files you already read; delegate when that buys back more context than it spends.

## Roles and agents

| Role | Agent | Model | Bound |
| --- | --- | --- | --- |
| Explorer: search, map code, answer a question | `ccs-explorer` (read-only) | Smallest (`haiku`) | `maxTurns` 30; reply of at most 200 words plus a notes file |
| Implementer: one plan task with tests and a commit | `ccs-implementer` | Standard (`sonnet`); smallest for transcription from complete code | `maxTurns` 80 |
| Task reviewer | `ccs-code-reviewer`, plus `ccs-security-reviewer` for security changes | Standard; most capable for concurrency, security or data changes | `maxTurns` 40 |
| Fix rounds 4 and 5 | `ccs-implementer` | One tier above the stuck implementer | `maxTurns` 80 |
| Final whole-branch review, design decisions | `ccs-code-reviewer` or `ccs-critical-reviewer` | Most capable | One fix wave |

A run that hits `maxTurns` returns partial output; resume it or split the task, never re-dispatch unchanged. A cheap model needing three times the turns costs more.

## Orchestrator context budget

- Read a report's status block only: `head -n 10 "$SCRATCH/task-3-report.md"`. Open other sections only when a decision needs them.
- Check progress with `bash <skill-dir>/scripts/ledger-status.sh "$SCRATCH"` (task counts, next pending task, rulings, last lines) instead of reading the whole ledger.
- Never read review packages or diffs yourself unless adjudicating a specific finding; reviewers read them.
- After compaction, invoke this skill again (only the start of an invoked skill may survive compaction), then run `ledger-status.sh`.

## Setup

1. On the default branch, create a feature branch first. `git status` is clean or understood.
2. Create the scratchpad; if it reports an existing ledger, check its `Plan:` line names your plan, then resume.
3. Write `constraints.md` from the plan (`ccs-plan-and-implement`): exact values, formats, interfaces, definition of done, applicable `ccs-*` skills.
4. Ledger: `Plan: <path>`, `Start commit: <sha>`, one `Task N: pending - <name>` line per task, and a `Ruling:` line for each conflict found in the plan (shared files, order dependencies, differing values).

## The task loop

1. **BASE**: record `git rev-parse HEAD` in the ledger.
2. **Brief** `$SCRATCH/task-N-brief.md`: one line of context, goal, acceptance criteria, non-goals, the task text with exact values, interfaces from earlier tasks, rulings, files it may change, the constraints path and the report path. No history of earlier tasks.
3. **Dispatch** `ccs-implementer` with the brief path; record the agent identity for resuming. It returns `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT` or `BLOCKED` with commits, a test line and `CRITERIA: N of M met`.
   - **Acceptance check**: compare the status block with the brief (M matches, `FILES` inside scope, no stub markers in added lines, test command re-run once); on a mismatch record `Task N: drift - <what>` and re-brief or reject and resume.
4. **Handle status**: answer `NEEDS_CONTEXT` and resume; for `BLOCKED`, add context, raise the model tier, split the task or correct the plan, never retry unchanged.
5. **Review package**: `bash <skill-dir>/scripts/review-package.sh "$SCRATCH" BASE HEAD` (never `HEAD~1`).
6. **Review**: a fresh reviewer gets the brief, report, package and constraints paths and returns spec and quality verdicts. Do not tell it what not to flag. Resolve "cannot verify from diff" items before completing.
7. **Fix loop** for spec gaps, blockers and majors: rounds 1 to 3 resume the implementer, rounds 4 and 5 use a fresh implementer one tier up, each round ends with a scoped re-review; after round 5 rule on what is left. Never fix code in the orchestrator. Minors are deferred in the ledger.
8. **Complete**: `Task N: complete (commits <base7>..<head7>, review clean)`.

Batch small same-shaped edits into one brief. Full procedure: `references/orchestration-details.md`.

## Parallel work

| Work | Parallel? | Conditions |
| --- | --- | --- |
| Read-only (search, research, review, competing hypotheses) | Yes | Each writes only its own `$SCRATCH/research-<topic>.md` |
| Writers on disjoint files | With care | Listed files only; no shared generated files (lockfiles, snapshots, codegen, migration numbers); no state-changing git commands; separate ports, temp, cache and test databases; the orchestrator commits each set with `git add -- <files>` and each gets a review |
| Overlapping files or dependent results | No | Sequential |

Keep to the number of agents you can verify (two to five).

## Final review and finish

Build one package from the start commit, dispatch the final reviewer on the most capable model with the plan and the ledger's deferred and parked lines, allow one fix wave and one scoped re-review, list every ruling and deferred finding in the PR, move lasting decisions to an ADR, then `rm -rf -- "$SCRATCH"`.

## Example

A three-task CSV export plan: the orchestrator writes `constraints.md`, dispatches `ccs-implementer` with `task-1-brief.md` (4 criteria), reads `head -n 10 task-1-report.md` (`STATUS: DONE`, `CRITERIA: 4 of 4 met`, `COMMITS: a1b2c3d..e4f5a6b`), checks it, sends `review-a1b2c3d..e4f5a6b.diff` to `ccs-code-reviewer`, records `Task 1: complete` and continues in the same checkout. More: `references/orchestration-details.md`.

## Common rationalizations

| Rationalization | Why it fails |
| --- | --- |
| "Each agent needs its own worktree to avoid conflicts" | Sequential implementers in one checkout cannot conflict; copies defer conflicts to a merge and can start from the wrong commit |
| "Pasting the plan into each dispatch gives full context" | It bloats every dispatch and the orchestrator; a brief plus `constraints.md` is enough |
| "I will remember where I was" | Compaction removes it; the ledger does not |
| "Running all implementers in parallel is faster" | Parallel writers race on files and the git index |
| "I will fix it myself in the orchestrator" | Unreviewed, and it fills the coordination context |
| "The agent said DONE, so it is done" | Check N of M against the brief and the diff; partial work reported as `DONE` is drift |

More rows: `references/orchestration-details.md`.

## Verification checklist

- [ ] One checkout on a feature branch; no per-agent clone, worktree or `isolation: worktree`.
- [ ] One scratchpad held the ledger, `constraints.md`, briefs, reports and packages; `git status` never showed it.
- [ ] Dispatches named a brief path, a model and a bound; replies were status blocks.
- [ ] Implementers ran one at a time; parallel writers had disjoint listed files and the orchestrator committed.
- [ ] No subagent dispatched another subagent.
- [ ] The orchestrator read status blocks and `ledger-status.sh`, not full reports, diffs or ledgers.
- [ ] Each brief had Goal, acceptance criteria and Non-goals; each report restated them and showed `CRITERIA: N of M met`; the orchestrator checked it before completing and recorded any drift.
- [ ] Each task has BASE, review verdicts, fix rounds and a completion line in the ledger.
- [ ] The final review ran on the most capable model with at most one fix wave; rulings and deferred findings reached the PR, and the scratchpad was deleted.
