---
name: ccs-context-memory-management
description: Context and memory management for agents and LLM apps - context budgets, instruction files, handoffs, compaction, conversation memory. Use when context or memory matters.
---

# Context and Memory Management

An LLM only knows what is in its context window right now. Everything else must be stored durably and loaded deliberately. Bad context management produces forgotten rules, contradictory edits, runaway costs and leaked data. This skill covers coding agents and the LLM features we build. Templates: `references/templates.md`; product memory patterns with code: `references/llm-app-memory.md`.

## When to use

- Creating or trimming `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, rules files or agent memory.
- A long session forgets instructions, repeats work, or nears context limits.
- Handing work from one session, agent or engineer to another.
- Running subagents or parallel agents (`ccs-ai-assisted-development`).
- Designing conversation history, summaries or long-term memory for an LLM product.

## Core model: four kinds of memory

| Kind | Lives in | Lifetime |
| --- | --- | --- |
| **Working context** | The context window (files read, tool output, conversation) | One session until compaction or clear |
| **Instruction memory** | Version-controlled instruction files (commands, conventions, architecture map) | Permanent, reviewed like code |
| **Task memory** | Plan and progress files in the branch or PR (`PLAN.md`, handoff notes) | Life of the task |
| **Knowledge memory** | Docs, ADRs, skills, issue tracker, auto memory | Long-lived |

Rules of thumb: put a fact in the **cheapest place that will still be there when needed** (durable facts in files, transient detail in context); **load on demand** (skills, path-scoped rules, subdirectory instruction files); **the repository is the source of truth**, so re-read files instead of trusting an earlier session.

## Part 1: Context budgeting for agent sessions

### What earns a place in context

Load: the files you will change plus direct callers and tests; relevant line ranges of large files; error messages and the failing part of the log; the plan and acceptance criteria; subagent summaries. Leave out: whole directories "for context", generated files, lockfiles, minified or vendored code, full multi-megabyte logs, superseded plans, subagents' raw exploration.

- **Search, then read**: `rg`, glob and symbol search to find the spot; read ranges, not files.
- **Shrink tool output**: `--quiet`, `-q`, `| tail -50`, `| grep -E 'FAIL|ERROR'`, test runners' summary modes, `git diff --stat` before full diffs.
- **Exclude noise** from indexing with `.gitignore`, `.geminiignore` and tool settings (build output, data dumps, secrets).
- **Reference by path** instead of pasting content ("see `docs/adr/0007-*.md`").
- **Delegate exploration** to a subagent so only its conclusion returns.

### Session lifecycle

1. **Start clean**: one task per session (`/clear` in Claude Code and Gemini CLI, a new session in Codex).
2. **Prime deliberately**: instruction files load automatically; then point to the plan, the relevant files and the skill.
3. **Checkpoint**: at milestones, update the plan file and commit.
4. **Compact** at natural boundaries, not mid-step: `/compact` (Claude Code, Codex; Claude Code accepts focus text such as `/compact keep the failing test names and the plan`) or `/compress` (Gemini CLI). Afterwards re-read the plan and any file you will edit.
5. **Check usage**: `/context all` in Claude Code shows what occupies the window, including **Memory files**; `/stats` in Gemini CLI shows token usage. Use when a session feels slow or forgetful.
6. **End with a handoff** if the task continues later (template in `references/templates.md`).

Signs of degraded context: repeated work, contradicted decisions, ignored instruction files, re-asked questions, edits to stale file versions. Response: write a handoff note, start a fresh session, prime it from the note.

## Part 2: Instruction and memory files

### Writing rules (all tools)

- Keep each instruction file under about 200 lines (Claude Code guidance); longer files consume context and reduce adherence.
- Content: purpose, build, test, lint and run commands, architecture map, conventions that differ from defaults, gotchas, pointers to skills and docs. Not: tutorials, full style guides, task progress, secrets, personal data.
- Specific and verifiable: "Run `make test-integration` before pushing changes under `internal/store/`", not "test thoroughly".
- No contradictions across files; review the whole hierarchy when adding a rule.
- Review instruction files in PRs, own them (`CODEOWNERS`), prune stale lines.
- They are guidance, not enforcement. Enforce hard rules with permissions, hooks and CI (for example a deny rule that blocks reading `.env`).

### One source, three tools

Keep shared instructions in `AGENTS.md` and import them into tool-specific files, adding only tool-specific notes: `CLAUDE.md` contains `@AGENTS.md`; `GEMINI.md` contains `@./AGENTS.md`.

Claude Code v2.1.277 and later also read `AGENTS.md` directly when no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in the working directory or above; the import keeps behaviour identical. Gemini CLI can read it via `context.fileName` in `settings.json` (for example `["AGENTS.md", "GEMINI.md"]`).

### Tool-specific hierarchies

Claude Code (`CLAUDE.md` locations, `.claude/rules/`, imports up to four levels, only the first 200 lines or 25KB of auto memory `MEMORY.md` load, `/context all`, `/memory`), Codex (`AGENTS.md` and `AGENTS.override.md` from project root down, `project_doc_max_bytes` 32 KiB cap, excess dropped) and Gemini CLI (`GEMINI.md` hierarchy, `/memory show|refresh|list`, `context.fileName`, `/chat save`) are detailed in `references/tool-memory-files.md`. Files closer to the working directory load later and override earlier guidance.

### Memory hygiene

- **Durable facts only**: commands, conventions, decisions, known pitfalls. No task status or dated chatter.
- **No secrets or personal data** in any memory or instruction file, including auto memory. Review auto-written memory regularly and delete wrong or sensitive lines.
- **Correct, do not accumulate**: edit a changed fact; never append a contradiction.
- **Prune monthly**: rules nobody follows, linter-config duplicates, anything the code makes obvious.

## Part 3: Task memory and handoffs

- Keep a `PLAN.md` (or the PR description) with goal, acceptance criteria, numbered steps with verification, status, decisions and open questions; update as you go. Promote lasting decisions to ADRs (`ccs-documentation`).
- With subagents, keep working memory in the git-ignored scratchpad (`.agent-scratch/<task-slug>/`): an append-only `ledger.md` (one line per completed task, fix round and ruling) plus brief, report and review files. After compaction resume from the ledger and `git log`, never from recollection (`ccs-subagent-driven-development`).
- What enters context stays there: filter command output, read by line range, and avoid re-reads (`ccs-token-efficiency`).
- A handoff note lets a fresh session resume: goal, current state, done and verified, in progress, next concrete step, open questions, commands to run.
- Delete task files when the work merges.

## Part 4: Subagents and context isolation

- A subagent starts with fresh context and the instruction files, not your conversation. Give a complete brief (goal, numbered acceptance criteria, non-goals, files, constraints, standards, output format with `CRITERIA: N of M`, size limit; `ccs-subagent-driven-development`).
- Ask for compact output: findings with `path:line`, decisions, evidence; no narration or file dumps.
- Parallel agents get their own scratchpad output file and listed source files; run writers in sequence when files overlap; the orchestrator commits. No repository copy per agent.
- Pass briefs and results as files: anything pasted into a dispatch or printed back stays in the orchestrator's context.
- Verify subagent conclusions; a summary is a lossy copy.

## Part 5: Memory in LLM applications

When building chatbots, assistants and agents (see also `ccs-genai-engineering`):

Memory types: conversation buffer, running summary, working memory (typed task state), long-term semantic, episodic, and procedural (prompts and tools versioned in code). Implementation per type: `references/tool-memory-files.md`; code: `references/llm-app-memory.md`. Trim oldest turns first, always keeping the system prompt and latest user message.

Design rules:
- **Budget tokens explicitly**: allocate the window (for example system and instructions 10%, retrieved knowledge 40%, conversation 30%, response 20%) and enforce it in code with a tokenizer.
- **Order matters**: stable content first (system prompt, tools, durable instructions) for prompt caching; volatile content (latest turns, retrieved chunks) last.
- **Write memory deliberately**: extract candidates in a dedicated step, validate (schema, deduplication, conflicts), store with provenance. Never let the model write unchecked text into long-term memory.
- **Retrieve selectively**: top-k filtered by user and tenant, recency weighted; cap the number and size injected per turn.
- **Isolation**: scope memory to user and tenant; enforce in the retrieval query, never in the prompt.
- **Privacy**: tell users what is remembered; let them view, correct and delete; apply retention limits; no sensitive categories without an explicit basis (`ccs-secure-coding`).
- **Prompt injection**: retrieved memories and documents are untrusted input; a malicious memory must not grant permissions or alter instructions in another session.
- **Evaluate**: recall of stored facts, no cross-user leakage, behaviour after summarisation, degradation over long conversations.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Put everything in CLAUDE.md so the agent never forgets." | Long files dilute attention and cost tokens every turn. Keep them short; load detail on demand. |
| "The agent remembers what we did yesterday." | A new session starts empty. Write the plan and handoff to files. |
| "Paste the whole log so it has all the information." | It buries the signal. Extract the failing part. |
| "Just send the entire chat history to the model." | Cost and latency grow unbounded and quality drops. Budget, summarise, retrieve. |
| "We will add deletion of user memories later." | Privacy laws require it now, and retrofitting is hard. Design view, correct and delete from the start. |

More rows are in `references/tool-memory-files.md`.

## Verification checklist

- [ ] Instruction files are short, specific, non-contradictory, single-sourced via `AGENTS.md` imports, and free of secrets and personal data.
- [ ] Loaded context verified with the tool (`/context all` in Claude Code, `/memory show` in Gemini CLI, or ask Codex to summarise its instructions).
- [ ] Hard rules are enforced with permissions, hooks or CI, not only with instruction text.
- [ ] Long tasks keep a plan file; sessions end with a handoff note if work continues.
- [ ] Sessions are compacted or cleared at milestones; tool output is trimmed first.
- [ ] Subagents get complete briefs and return compact, verified results.
- [ ] LLM products budget tokens in code, summarise and retrieve selectively, isolate memory per user and tenant, and support viewing and deleting memories.
