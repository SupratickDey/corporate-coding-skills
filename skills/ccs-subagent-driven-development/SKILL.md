---
name: ccs-subagent-driven-development
description: Executing multi-step coding work through subagents in one shared checkout with a git-ignored scratchpad, instead of a clone or worktree per agent. Covers the scratchpad and ledger, file-based briefs, reports and review packages, sequential implementers, safe parallel read-only and disjoint-file work, per-task review and capped fix loops, final whole-branch review, model selection, resuming after compaction, and cleanup. Use when an orchestrator agent delegates implementation, review, research or debugging to subagents in Claude Code, Codex or Gemini CLI, when a plan has several tasks, or when a session must survive context compaction.
---

# Subagent-Driven Development

An orchestrator agent plans, dispatches and verifies; subagents do focused work with fresh context. All of them work in **one checkout** and coordinate through **files in one git-ignored scratchpad**, not through pasted text and not through separate copies of the repository. A clone or worktree per agent multiplies disk use, install and build time, and merge conflicts, and it hides work from the reviewer and from the next session. This skill adapts the subagent-driven-development method from the open-source Superpowers project (see `docs/REFERENCES.md`) to this library's standards.

## When to use

- A plan has two or more tasks and the agent can dispatch subagents (Claude Code subagents, or the equivalent feature in Codex or Gemini CLI).
- Work is long enough that the orchestrator's context may be compacted before it finishes.
- Several read-only investigations (search, review, log analysis, competing hypotheses) can run at once.
- Not for a single small change: do it directly. Not for tightly coupled edits across the same files: one agent does them in sequence.

## Core rules

1. **One checkout per piece of work, not per agent.** Work on a feature branch in the existing checkout (`ccs-git-workflow`). Do not create a clone, a `git worktree`, or an agent setting that gives each subagent its own copy (in Claude Code, do not set `isolation: worktree` on implementer or reviewer agents; by default it branches from the default branch, not your `HEAD`). Create one separate worktree for the whole piece of work only when the human asks for it, or when the main checkout must stay usable for other work during a long run; base it on the current `HEAD`, run every task in it, and remove it at the end.
2. **One scratchpad per task.** Create it by running `bash <skill-dir>/scripts/scratchpad.sh TASK_SLUG` by its absolute path from the project's working tree (or with `-C <repo>`); never run it from inside the skill's own directory, which may itself be a git clone. It prints `<repo-root>/.agent-scratch/<task-slug>/`, which is git-ignored by its own `.gitignore`. Everything for the task lives there: `ledger.md`, briefs, reports, review packages and notes. Another task's scratchpad is never read or written. Tools that ignore `.gitignore` still see it: add `.agent-scratch/` to `.dockerignore` (or delete the scratchpad) before building container images.
3. **Hand over files, not pastes.** The orchestrator writes each brief to a file and passes its path; the subagent writes its full report to a file and returns only a short status. Everything pasted into a dispatch or printed back stays in the orchestrator's context for the rest of the session.
4. **Implementers run one at a time.** Two agents editing the same checkout at once corrupt each other's work and race on the git index. Parallel dispatch is allowed only for read-only work, or for writers whose briefs name disjoint file sets and who follow the rules in "Parallel work in one checkout".
5. **Subagents do not dispatch subagents.** State it in every brief. In Claude Code, also omit `Agent` from custom agents' `tools` (or list it in `disallowedTools`); built-in agents such as general-purpose cannot be edited, so rely on the brief or set `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` to turn nesting off. Review is dispatched by the orchestrator after the report, never by the worker.
6. **The ledger is the source of truth for progress.** Append a line after every task and every fix round. After compaction or a crash, trust `ledger.md` and `git log` over recollection, and never re-dispatch a task the ledger marks complete.
7. **Every task is reviewed by a fresh reviewer** against the brief, for spec compliance and quality. The implementer's self-review never replaces it.
8. **Choose the model explicitly for every dispatch** (see "Model selection"). An omitted model usually inherits the orchestrator's, which is often the most expensive.
9. **Stop and ask only for**: an irreversible or destructive operation, a security-sensitive action, a side effect outside the checkout (push to a shared branch, merge, publish, deploy) that has not been authorised, or a plan so broken that every option is a guess. Decide everything else, record the ruling in the ledger, and continue (`ccs-critical-analysis` governs how).

## Setup

1. Confirm the checkout: `git status` is clean or the changes are understood. If you are on the default branch, create a feature branch (`git switch -c feature/proj-123-export`); never implement on the default branch.
2. Create the scratchpad: `SCRATCH=$(bash <skill-dir>/scripts/scratchpad.sh proj-123-export)`. If it reports an existing ledger, read "Resuming" first.
3. Read the plan once (`ccs-plan-and-implement`). Note its global constraints: exact values, formats, interfaces and the definition of done.
4. Write the first ledger entries: `Plan: <plan path>`, `Start commit: <git rev-parse HEAD>` and one line per task, all marked pending.
5. Scan the plan for conflicts (two tasks touching the same file, a task that depends on a later one, a value that differs between tasks). Record each resolution as a ruling before dispatching Task 1.

## The task loop

For each task, in order:

1. **Record BASE**: `git rev-parse HEAD` into the ledger.
2. **Write the brief** to `$SCRATCH/task-N-brief.md`: where the task fits (one line), the full task text with exact values, the interfaces and decisions from earlier tasks it needs, your ruling on any ambiguity, the files it may change, the applicable `ccs-*` skills, the done criteria, and the report path. Do not paste the history of earlier tasks; a fresh subagent needs its task, the interfaces it touches, and the global constraints. Template: `references/briefs-and-ledger.md`.
3. **Dispatch the implementer** with the brief path and the model you chose, and record its agent identity in the ledger so fix rounds can resume it. The implementer writes code and tests, runs the focused tests while iterating and the relevant suite before committing, commits on the current branch, self-reviews its diff, writes `$SCRATCH/task-N-report.md`, and returns one of `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT` or `BLOCKED` plus the commit range and a one-line test summary.
4. **Handle the status.** `NEEDS_CONTEXT`: answer and resume the same implementer. `BLOCKED`: never retry unchanged. Give more context with the same model, move to a more capable model, split the task, or rule on a plan correction; stop only under rule 9. `DONE_WITH_CONCERNS`: read the concerns before review; they often belong in the reviewer's brief.
5. **Build the review package**: `bash <skill-dir>/scripts/review-package.sh "$SCRATCH" BASE HEAD`. It writes the commit list, stat and diff to one file. Never use `HEAD~1` as BASE; it drops earlier commits of a multi-commit task.
6. **Dispatch a fresh reviewer** with three paths (brief, report, review package) and the global constraints copied verbatim. It returns two verdicts, spec compliance and quality, with findings ranked by severity (`ccs-code-review`). Do not tell the reviewer what not to flag; adjudicate findings afterwards. Resolve every "cannot verify from diff" item before completing the task: check it yourself or with a read-only investigator, and send confirmed gaps into the fix loop. A finding that conflicts with the plan text gets a recorded ruling, with the spec as the authority, before any fix is dispatched.
7. **Fix loop** when the review reports a spec gap or a blocker or major finding:
   - Rounds 1 to 3: resume the original implementer with the open findings verbatim (in Claude Code, by sending it a message); it appends a fix report to the same report file. If the implementer cannot be resumed, dispatch a fresh one with the brief, the report file and the findings.
   - Rounds 4 and 5: dispatch a fresh implementer on a more capable model with the brief, the report file and the findings.
   - Before each re-review, confirm the fix report names the covering tests, the command run and its output.
   - Each round ends with a scoped re-review of `review-package.sh "$SCRATCH" FIX_BASE HEAD`, where FIX_BASE is the head the previous review saw.
   - After round 5, stop looping and rule on each open finding: park it with a reason (the reviewer is wrong, or the finding is real but nothing later builds on it), or, when a later task depends on it, rule on the smallest change that unblocks that task and carry the ruling into that task's brief. Record every ruling. Never fix code in the orchestrator; stop only under rule 9.
   - Minor findings never enter the loop; record them in the ledger as deferred for the final review.
8. **Complete the task**: append `Task N: complete (commits <base7>..<head7>, review clean)` or `... (<K> parked)` to the ledger, then move on. Never start the next task while a blocker or major finding is neither fixed nor ruled on.

Batch small, same-shaped edits (the same one-line change across many files) into one brief and one review instead of one dispatch per file.

## Parallel work in one checkout

Parallelise investigations freely; parallelise writing only under these rules:

| Kind of work | Parallel? | Conditions |
| --- | --- | --- |
| Read-only: search, research, review, log analysis, competing hypotheses | Yes | Each writes only to its own file in the scratchpad (`$SCRATCH/research-<topic>.md`) |
| Writers on disjoint files (separate modules, separate failing test files) | With care | Each brief lists the exact files it may change; no shared generated files (lockfiles, snapshots, codegen output, migration numbering); no state-changing git commands (`add`, `commit`, `stash`, `checkout`, `reset`); separate ports, temporary directories, test databases and build or cache directories (or run only focused tests); the orchestrator commits each change set with `git add -- <listed files>` and each commit gets the normal task review |
| Writers on overlapping files, or work where one result changes another | No | Run in sequence |

After parallel writers return, check that each changed only its listed files (`git status --porcelain`), commit each change set separately with `git add -- <its listed files>`, run the full test suite once, then review each commit with a review package and a fresh reviewer as in the task loop. Keep to the number of agents you can verify (typically two to five).

## Model selection

| Role | Model tier |
| --- | --- |
| Implementer transcribing complete code from the plan, or a single-file mechanical fix | Smallest capable model |
| Implementer working from prose across several files, or debugging | Standard model |
| Design work, architecture, and the final whole-branch review | Most capable model |
| Task reviewers | Standard model at least; most capable for concurrency, security or data changes. Scoped re-reviews of small fix diffs may use a smaller model |
| Fix rounds 4 and 5 | At least one tier above the implementer that got stuck |

Turn count matters more than token price: a cheap model that needs three times the turns on multi-step work costs more overall.

## Final review and finish

1. Run every check the plan's closing section names.
2. Build one package for the whole branch from the start commit recorded in the ledger: `bash <skill-dir>/scripts/review-package.sh "$SCRATCH" <start-commit> HEAD` (or `git merge-base <default-branch> HEAD`).
3. Dispatch one final reviewer on the most capable model with that package, the plan and the ledger's deferred and parked lines.
4. If it finds problems, dispatch one fix subagent with the complete list (not one per finding), then one scoped re-review. Rule on anything left; there is no second wave.
5. List every `Ruling:` line and every deferred or parked finding from the ledger in the final report and the PR description, move lasting decisions into an ADR (`ccs-documentation`), then delete the scratchpad: `rm -rf -- "$SCRATCH"`. Finish the branch with `ccs-git-workflow`.

## Resuming

- Run `scratchpad.sh` with the same slug; it reports the existing ledger. Check that the ledger's `Plan:` line names your plan; if it names another plan, the ledger is not yours: leave it and choose a new slug.
- Tasks with a `complete` line are done: do not re-dispatch them. A task whose last line is a fix round resumes at the next round. Confirm the named commits exist with `git log`.
- If the scratchpad was deleted (`git clean -fdx` and `git clean -fdX` remove it), rebuild progress from `git log`; rulings and deferred findings that lived only in the ledger are lost, which is why lasting decisions also go into commit messages.

## Waiting for subagents

- Keep working while subagents run: update the ledger, prepare the next brief, read finished reports.
- When idle, wait in bounded stretches (five to ten minutes), post one line of status between them, and check for subagents that finished without reporting. Do not poll in tight loops.

## Examples

**One checkout, sequential implementers.** A three-task plan to add CSV export: the orchestrator creates `.agent-scratch/proj-123-export/`, dispatches Task 1 (serializer) with `task-1-brief.md`, reviews `review-a1b2c3d..e4f5a6b.diff`, records `Task 1: complete`, then dispatches Task 2 in the same checkout on top of Task 1's commits. No clone, no worktree, and the reviewer sees exactly the task's commits.

**Parallel read-only fan-out.** Three failing test files with unrelated causes: three investigators run at once, each writing `research-<file>.md` in the scratchpad. The orchestrator reads the three files, then dispatches fixes one at a time (or in parallel only if the fixes touch disjoint files and the orchestrator commits).

**Wrong: worktree per agent.** Five agents each get their own worktree "to avoid conflicts". Each installs dependencies and builds separately, two of them start from the default branch instead of the feature branch's latest commit, and the orchestrator spends longer merging five branches than the tasks took. The conflicts were not avoided, only deferred to the merge.

Templates for briefs, reports, ledger lines and reviewer prompts: `references/briefs-and-ledger.md`.

## Common rationalizations

| Rationalization | Why it fails |
| --- | --- |
| "Each agent needs its own worktree to avoid conflicts" | Sequential implementers in one checkout cannot conflict; per-agent copies defer conflicts to a merge, duplicate installs and builds, and can start from the wrong commit |
| "Pasting the plan and earlier results into each dispatch gives the agent full context" | It bloats every dispatch and the orchestrator's own context; a brief file with the task, its interfaces and the global constraints is enough |
| "I will remember where I was" | Context compaction removes it; the Superpowers project reports orchestrators without a ledger re-dispatching whole sequences of completed tasks |
| "The implementer reviewed its own work" | Self-review does not replace a fresh reviewer; the writer never approves its own work |
| "The fix is tiny, skip the re-review" | Unreviewed fixes are how regressions land; every fix round ends with a scoped re-review |
| "Running all implementers in parallel is faster" | Parallel writers in one checkout race on files and the git index; parallelise investigations, serialise edits |
| "I will fix it myself in the orchestrator" | Orchestrator fixes skip review and fill the coordination context; resume the implementer instead |
| "One more fix round will do it" | Past the cap the problem is structural; rule on it and record the decision |
| "Use HEAD~1 for the review" | It silently drops all but the last commit of a multi-commit task |

## Verification checklist

- [ ] All agents worked in one checkout on a feature branch; no per-agent clone, worktree or `isolation: worktree` was created.
- [ ] One scratchpad under `.agent-scratch/<task-slug>/` held the ledger, briefs, reports and review packages, and `git status` never showed it.
- [ ] Briefs and reports were passed as files; dispatches contained no pasted history.
- [ ] Implementers ran one at a time; any parallel writers had disjoint, listed files, ran no state-changing git commands, and were committed by the orchestrator.
- [ ] No subagent dispatched another subagent.
- [ ] Each task has a ledger line with BASE, its review verdicts, any fix rounds, and a completion line.
- [ ] Every task had a fresh reviewer working from a review package built from the recorded BASE.
- [ ] The final whole-branch review ran on the most capable model, with at most one fix wave.
- [ ] Every dispatch named its model.
- [ ] Lasting decisions were moved to the PR or an ADR, and the scratchpad was deleted at the end.
