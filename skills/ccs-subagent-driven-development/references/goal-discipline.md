# Goal discipline for subagents

Detail behind rule 11 of `../SKILL.md`. The aim: every agent finishes the task it was given, completely, without drifting, narrowing scope or taking shortcuts, and the orchestrator can prove it.

## What a brief must contain

- **Goal**: the outcome in one or two sentences.
- **Acceptance criteria**: numbered `AC1..ACn`, each observable (a command and its expected result, a file and its content, a test name). Vague criteria ("works well") are rewritten before dispatch.
- **Non-goals**: what the agent must not do (unrelated refactors, other files, new dependencies, formatting churn).
- **Scope**: files it may and must not change (as in `briefs-and-ledger.md`).

## Agent obligations

1. **Restate first.** Directly below the status block (which stays first, so `head -n 10` works), the report restates the goal and lists `AC1..ACn` in the agent's own words. A restatement that differs from the brief is a question: return `NEEDS_CONTEXT`.
2. **Re-read before reporting.** Re-open the brief and constraints files, walk every criterion, and record per criterion `met` with the evidence (command and output summary, `path:line`) or `not met` with the reason.
3. **Report the count.** The status block carries `CRITERIA: N of M met`. `STATUS: DONE` is allowed only when N equals M and no scope item was dropped; anything else is `DONE_WITH_CONCERNS` (name the unmet items) or `BLOCKED`.
4. **Scope changes go back.** If the work needs a file, behaviour or decision outside the brief, or a criterion cannot be met as written, stop and return `NEEDS_CONTEXT` with the question; if it cannot be met at all, report `BLOCKED`; use `DONE_WITH_CONCERNS` only for finished work with named gaps. Never decide silently.
5. **Remember across long runs.** After any compaction, every 10 turns and before the final report, re-read the brief (the one allowed re-read, an exception to `ccs-token-efficiency` rule 5) and the report so far; the brief file, not recollection, defines the task.

## Forbidden shortcuts

Each is a reject-and-resume condition for the orchestrator.

| Shortcut | How it is caught |
| --- | --- |
| Skipping, weakening, deleting or loosening a test, threshold, lint rule or security check to get green | Diff touches test or config files not named in the brief; assertion count drops |
| Mocking or stubbing the unit under test so the test cannot fail | Reviewer reads each new test and asks what breaks it |
| Stubbing with `TODO`, `pass`, `NotImplementedError`, placeholder values or fake data and calling it done | Stub-marker command in step 4 (added lines only) |
| Claiming a fact, command result or "tests pass" that was not checked in this run | Report line has no command and output; orchestrator re-runs the test command |
| Silently narrowing scope (fewer files, cases, platforms or criteria than the brief) | Criteria count in the report differs from the brief's M |
| Widening scope (unrequested features, refactors, dependencies) | Files changed outside the brief's list |
| Presenting partial work as `DONE` | `CRITERIA` N below M, or an unmet criterion in the body |
| Inventing identifiers (paths, SHAs, ticket keys, APIs) | Reviewer spot-checks every cited identifier |

## Orchestrator acceptance check

Before recording `Task N: complete` (and before accepting any read-only report):

1. Read the status block: `STATUS`, `CRITERIA: N of M` (M must equal the brief's count), `TESTS`.
2. For each criterion marked `met`, spot-check at least the riskiest one by re-running its command or opening the cited line; re-run the brief's test command once.
3. Compare `FILES` with the brief's scope list (`git diff --name-only BASE..HEAD`).
4. Check added lines for stub markers; any output is drift:

   ```bash
   git diff -U0 BASE..HEAD | grep -nE '^\+([^+]|$).*(TODO|FIXME|XXX|NotImplemented|placeholder)'
   ```
5. Any mismatch is drift. Ledger line: `Task N: drift - <what>`.

## Handling drift

| Drift | Response |
| --- | --- |
| The brief was ambiguous or the agent misread it | Re-brief: fix the brief, resume the same agent with the corrected criteria and the open items only |
| The agent skipped, narrowed or faked work, or used a forbidden shortcut | Reject the report: resume the agent with the findings verbatim and the instruction to redo them; do not accept a partial fix |
| Same drift after two resumes | Fresh implementer one tier up with the brief and the findings; if the brief itself is the cause, rewrite it first |
| The criteria cannot be met as written | Rule on a change (`Ruling:` line), update the brief and `constraints.md`, then resume |

Drift never counts as a fix round of the review loop. After the second failed resume, dispatch one fresh implementer one tier up; if that also drifts, rule on it explicitly (`Ruling:` line).

## Read-only agents

Explorers and investigators also get a goal, a question list and a non-goals line; their report restates the question and carries `CRITERIA: N of M answered` in its status block (or, for a short reply, as its first line), and labels each answer Verified, Likely, Assumption or Unknown (`ccs-critical-analysis`).
