# AI-assisted development details

Material moved out of `SKILL.md` to keep the always-loaded body small.

## Context and memory efficiency (full list)

Tool-specific memory file hierarchies, session lifecycle, templates and memory design for LLM products are in `ccs-context-memory-management`.

An agent's context window is its working memory. Everything in it costs tokens, latency and attention; irrelevant content degrades answers.

### Instruction files (persistent memory)

- Keep `AGENTS.md`, `CLAUDE.md` and `GEMINI.md` short (aim for under 150 to 200 lines): project purpose, build/test/lint commands, architecture map, non-obvious conventions and gotchas. Link to details instead of inlining them.
- Use one source of truth: `AGENTS.md` holds shared instructions; `CLAUDE.md` imports it (`@AGENTS.md`) and `GEMINI.md` imports it (`@./AGENTS.md`), adding only tool-specific notes. Recent Claude Code versions also read `AGENTS.md` directly when no `CLAUDE.md` exists; the import keeps behaviour consistent.
- Nested instruction files in subdirectories for module-specific rules, so they load only when the agent works there.
- Store durable facts only (commands, conventions, decisions). Do not store task progress, secrets or personal data in memory files.
- Review instruction files like code; remove stale entries.

### Progressive disclosure with skills

- Put detailed procedures in skills (`SKILL.md` plus `references/`). Agents see only names and descriptions until a task needs a skill.
- Write precise skill descriptions with trigger words so the right skill loads, and keep `SKILL.md` under 500 lines.

### Working habits

- Read selectively: search first (`rg`, glob), then read the relevant ranges of files, not whole large files.
- Keep tool output small: `tail`, `head`, `grep`, `--quiet` flags, summaries of test runs; never paste multi-megabyte logs into context.
- One task per session. Start a fresh session (`/clear` in Claude Code, a new session in Codex or Gemini CLI) when switching tasks; compact long sessions (`/compact` in Claude Code and Codex, `/compress` in Gemini CLI) at natural milestones.
- Keep a plan and progress file (`PLAN.md` or the PR description) so work survives compaction and can be resumed by a fresh session.
- Write handoff notes for the next session or agent: goal, done, in progress, next step, open questions, commands to run.
- Delegate noisy exploration to subagents so only the conclusion returns to the main context.

## When to delegate

| Delegate | Keep in the main agent |
| --- | --- |
| Broad codebase searches and research where only the conclusion matters | Small, quick tasks (delegation overhead exceeds the benefit) |
| Independent tasks that can run in parallel (separate modules, separate services) | Sequential steps where each depends on the last |
| Independent review of work produced by another agent | Tightly coupled edits to the same files |
| Long, noisy operations (running and triaging a large test suite, log analysis) | Decisions that need the full conversation history |
| Competing hypotheses in debugging (one agent per hypothesis) | Anything requiring secrets or destructive actions |

## Orchestration patterns

- **Explore, plan, implement, review**: an explorer maps the code (read-only), the main agent writes the plan, implementers execute plan steps one at a time in the same checkout, an independent reviewer checks each step against the plan and `ccs-code-review`. The full procedure (scratchpad, ledger, briefs and reports as files, review packages, fix loop) is in `ccs-subagent-driven-development`.
- **Parallel fan-out**: run read-only work (search, review, analysis) concurrently, each agent writing to its own file in the shared scratchpad. Parallel writers are allowed only on disjoint, listed files in the same checkout, with no state-changing git commands; the orchestrator commits each change set and runs the full test suite. Never clone or create a worktree per agent. Limit concurrency to what you can review (typically two to five agents).
- **Writer and reviewer**: the agent that wrote the code never approves it. A separate agent (or human) with fresh context reviews against the requirements, security and tests.
- **Map and reduce**: many read-only agents each analyse a slice (one per service, one per language), the orchestrator aggregates findings and decides.
- **Competing hypotheses**: for hard bugs, assign each hypothesis to a separate agent to gather evidence; the orchestrator compares evidence (see `ccs-systematic-debugging`).

## Tool notes

- **Claude Code**: subagents defined in `.claude/agents/*.md` (project), `~/.claude/agents/` (user), or a plugin's `agents/` directory, each with a `name`, `description`, optional `tools` allow-list and `model`. This repository ships reviewer and specialist subagents in `agents/`, including `ccs-critical-reviewer` for adversarial review of plans and LLM suggestions.
- **Claude Code subagent settings**: keep `Agent` out of the `tools` list of implementer and reviewer agents so they cannot spawn their own subagents, and do not set `isolation: worktree`, which by default gives the agent a temporary worktree branched from the default branch rather than the session's `HEAD`.
- **Codex** and **Gemini CLI**: use the same briefing, scratchpad and verification discipline with their multi-agent or subagent features where enabled. Without such features, run the tasks in sequence in one session and checkout rather than in parallel copies.

## Token and cost discipline

- Choose the model per task: a smaller, faster model for search, summarisation and simple edits; the strongest model for design, debugging and review.
- Avoid re-reading the same large files; reference them by path and line ranges.
- Cap autonomous runs (iterations, time, budget); stop and report when stuck instead of looping.
- Track AI tool spend per team like any other cloud cost; review usage monthly.

## Reviewing AI-generated changes

- Diff only what was asked; reject unrelated refactors and formatting churn.
- Check for invented APIs, wrong versions, missing error handling, weakened tests, hardcoded values and placeholder secrets.
- Run formatters, linters, type checkers, tests and `check_text_style.py`.
- Confirm the agent's claims ("all tests pass") by running them yourself.

## More common rationalizations

| Excuse | Reality |
| --- | --- |
| "Auto-approve all commands to avoid interruptions." | One injected or mistaken command can delete data or leak secrets. Approve destructive and networked actions. |
| "Run ten agents in parallel to finish faster." | Unreviewed parallel output creates conflicts and hidden bugs. Parallelise only what you can verify. |

## Goal discipline for delegated work

Full rules, forbidden-shortcut table, acceptance check and drift handling: `ccs-subagent-driven-development/references/goal-discipline.md`. Minimum for any delegation, including a plain chat with one agent: state goal, numbered acceptance criteria and non-goals; have the agent restate them; require `CRITERIA: N of M met` with evidence; verify before accepting.

| Excuse | Reality |
| --- | --- |
| "The agent is nearly done, call it DONE." | Partial work labelled DONE hides the gap until production. Report N of M and name what is missing. |
| "Narrowing the scope slightly saves time." | A silent change of scope is a decision made without the owner. Return `NEEDS_CONTEXT`. |
