# Briefs, reports and ledger templates

Templates for `ccs-subagent-driven-development`. Every file below lives in the task scratchpad printed by `scripts/scratchpad.sh` (`<repo-root>/.agent-scratch/<task-slug>/`).

## Scratchpad layout

```text
.agent-scratch/
  .gitignore                     contains "*" so nothing here is ever committed
  proj-123-export/
    ledger.md                    progress, rulings, deferred findings (append-only)
    constraints.md               global constraints, referenced by path from every brief
    task-1-brief.md              requirements for task 1, written by the orchestrator
    task-1-report.md             implementer report plus any fix reports, written by the implementer
    review-a1b2c3d..e4f5a6b.diff review package, written by scripts/review-package.sh
    task-1-review.md             reviewer verdicts, written by the reviewer
    research-<topic>.md          output of a read-only investigator
```

## Ledger

Append one line per event; never rewrite earlier lines. The first line names the task.

```markdown
# Ledger: proj-123-export

Started 2026-12-15T13:29:56Z on branch feature/proj-123-export at 3f2a9c1.
Plan: docs/plans/proj-123-export.md
Start commit: 3f2a9c1

Task 1: pending - CSV serializer
Task 2: pending - export endpoint
Task 3: pending - audit logging
Ruling: tasks 2 and 3 both edit app/routes.py; run them in order, task 3 rebases on task 2 - cost if wrong: one rework round
Task 1: base 3f2a9c1, dispatched (implementer: small model, agent id recorded for resuming)
Task 1: review - spec PASS, quality 1 major (unescaped delimiter in quoted fields)
Task 1: fix round 1/5 (1 addressed, 0 open; commits 7d1e2f0..8a9b0c1)
Task 1: minor (deferred): rename helper _fmt to format_cell
Task 1: complete (commits 3f2a9c1..8a9b0c1, review clean)
```

Ruling format: `Ruling: <decision> - <reason> - cost if wrong: <impact>`.

## Constraints file

Written once from the plan; every brief and reviewer reads it by path, so it is not copied into each dispatch and stays a stable prefix for prompt caching.

```markdown
# Constraints: proj-123-export
- Exact values: CSV delimiter ",", UTF-8 with BOM off, max 10,000 rows per export
- Interfaces: ExportService.export(tenant_id, filters) returns ExportResult
- Definition of done: unit and integration tests pass (`make test`), no new lint warnings
- Standards: ccs-python, ccs-test-driven-development, ccs-secure-coding
```

## Status block (first lines of every report)

Every report file starts with this block, at most 10 lines, and the reply to the orchestrator is exactly this block. The orchestrator reads it with `head -n 10`.

```text
STATUS: DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED
CRITERIA: 4 of 4 met
COMMITS: 3f2a9c1..8a9b0c1
TESTS: make test - 48 passed
FILES: app/export/csv.py, tests/export/test_csv.py
CONCERNS: none | one line each
QUESTIONS: none | one line each (NEEDS_CONTEXT only)
```

`CRITERIA: N of M met` counts the brief's acceptance criteria; `DONE` requires N equal to M. Details and drift handling: `goal-discipline.md`. Reviewers use `VERDICT: spec PASS|FAIL, quality N blocker, N major, N minor` in place of `COMMITS` and `TESTS`.

## Implementer brief

```markdown
# Task N brief: <task name>

## Goal
<The outcome in one or two sentences, and where it fits in the feature.>

## Acceptance criteria (binding, report N of M)
- AC1: <observable result: command and expected output, file and content, test name>
- AC2: ...

## Non-goals
<What must not be done: unrelated refactors, other files, new dependencies.>

## Requirements (binding)
<The task's full text from the plan, with exact values, formats, signatures and test cases.>

## Global constraints (binding)
Read <scratchpad>/constraints.md.

## Interfaces from earlier tasks
<Names, signatures and file paths this task uses. Nothing else from earlier tasks.>

## Rulings
<How the orchestrator resolved any ambiguity in this task.>

## Scope
- May change: <exact files or directories>
- Must not change: <files, public interfaces, configuration>
- Standards: <ccs-* skills that apply, for example ccs-python, ccs-test-driven-development>

## Rules
- Restate the goal and AC1..ACn directly below the status block of your report, re-read this brief before reporting (and after any compaction and every 10 turns), and mark each criterion met (with evidence) or not met.
- Forbidden: skipping or weakening tests, mocking the unit under test, stubbing with TODO, claiming unverified facts as verified, silently narrowing or widening scope, presenting partial work as DONE. Use NEEDS_CONTEXT instead.
- BASE: <sha recorded before dispatch>; self-review with `git diff BASE..HEAD`.
- Work in the current checkout on the current branch: <absolute path>. Do not clone, create a worktree or switch branches.
- Do not dispatch subagents, including reviewers; review happens after your report.
- If anything is unclear, return NEEDS_CONTEXT with your questions instead of guessing.
- Run the focused tests while iterating and <test command> before committing.
- Commit with a message following ccs-git-workflow.

## Report
Write the full report to <scratchpad>/task-N-report.md: what changed and why, files touched, tests added, the exact test command and its output summary, self-review notes, concerns.
Start the report with the status block above (including CRITERIA: N of M met) and return only that block.
```

## Task reviewer brief

```markdown
# Review of task N: <task name>

Read these files:
- Brief (the requirements): <scratchpad>/task-N-brief.md
- Implementer report: <scratchpad>/task-N-report.md
- Review package (commits, stat and diff): <scratchpad>/review-<base7>..<head7>.diff

Global constraints (binding): <scratchpad>/constraints.md

You are read-only: do not edit files, commit or dispatch subagents.
Return two verdicts, and first check every acceptance criterion in the brief against the diff (met, not met, cannot verify):
1. Spec compliance: PASS or FAIL, listing every requirement that is missing, wrong or exceeded.
2. Quality: findings ranked blocker, major, minor, each as path:line, problem, evidence, suggested fix (ccs-code-review).
Mark anything you cannot verify from the package as "cannot verify from diff" with what would verify it.
Write the full review to <scratchpad>/task-N-review.md, starting with the reviewer status block, and return only that block.
```

## Scoped re-review brief

```markdown
# Re-review of task N fix round R

Open findings (verbatim): <list>
Read: <scratchpad>/task-N-brief.md, <scratchpad>/task-N-report.md, <scratchpad>/review-<fixbase7>..<head7>.diff
For each finding, answer ADDRESSED or NOT ADDRESSED with evidence. Flag new problems only if they are in this fix diff; record anything else as an out-of-scope observation.
Append your result to <scratchpad>/task-N-review.md and return the counts.
```

## Read-only investigator brief

```markdown
# Investigation: <question>

Goal: <one sentence>
Questions: Q1..Qn <what must be answered>
Non-goals: <what not to investigate or change>
Context: <symptoms, files, logs, constraints>
You are read-only on the repository. Write only to <scratchpad>/research-<topic>.md.
Return: `CRITERIA: N of M answered`, then the answer in two or three sentences, confidence (Verified, Likely, Assumption, Unknown), and the path of your notes file.
Every claim cites path:line, command output or a documentation URL.
```

## Fallback without bash

When `scripts/review-package.sh` cannot run (for example on Windows without Git Bash), produce the same file with git directly:

```powershell
$Scratch = '<scratchpad>'; $Base = git rev-parse '<BASE>'; $Head = git rev-parse 'HEAD'
git merge-base --is-ancestor $Base $Head; if ($LASTEXITCODE -ne 0) { throw 'HEAD is not a descendant of BASE' }
if ((git rev-list --count "$Base..$Head") -eq '0') { throw 'empty commit range' }
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$name = "review-$($Base.Substring(0,7))..$($Head.Substring(0,7)).diff"
& {
    "# Review package: $Base..$Head"; ''
    '## Commits'; git -c color.ui=never log --no-color --format=medium "$Base..$Head"; ''
    '## Files changed'; git -c color.ui=never diff --no-color --no-ext-diff --stat "$Base..$Head"; ''
    '## Diff'; git -c color.ui=never diff --no-color --no-ext-diff -U10 "$Base..$Head"
} | Out-File -Encoding utf8 (Join-Path $Scratch $name)
```

Create the scratchpad by hand in the same place: `<repo-root>/.agent-scratch/<task-slug>/`, with a `.gitignore` containing `*` in `.agent-scratch/`.
