---
name: ccs-context-memory-management
description: Context window and memory management for AI coding agents and LLM applications - context budgeting, what to load and what to leave out, instruction and memory file hierarchies for Claude Code (CLAUDE.md, CLAUDE.local.md, .claude/rules, imports, auto memory), Codex (AGENTS.md, AGENTS.override.md, project_doc_max_bytes) and Gemini CLI (GEMINI.md, /memory, context.fileName), session lifecycle, compaction and clearing, plan and handoff files, decision logs, subagent context isolation, memory hygiene and privacy; plus conversation, working and long-term memory design for LLM products (buffers, summarisation, retrieval, memory stores, token budgets, retention and deletion). Use when setting up agent instruction or memory files, when long sessions degrade or hit limits, when handing work between sessions or agents, or when designing memory for a chatbot, assistant or agent product.
---

# Context and Memory Management

An LLM only knows what is in its context window right now. Everything else must be stored somewhere durable and loaded deliberately. Good context management makes agents accurate, fast and cheap; bad context management produces forgotten rules, contradictory edits, runaway costs and leaked data. This skill covers both the coding agents we work with and the LLM features we build. Templates are in `references/templates.md`; product memory patterns with code are in `references/llm-app-memory.md`.

## When to use

- Creating or trimming `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, rules files or agent memory.
- A long session starts forgetting instructions, repeating work, or approaching context limits.
- Handing work from one session, agent or engineer to another.
- Running subagents or parallel agents (see `ccs-ai-assisted-development`).
- Designing conversation history, summaries or long-term memory for an LLM product.

## Core model: four kinds of memory

| Kind | Lives in | Lifetime | Examples |
| --- | --- | --- | --- |
| **Working context** | The current context window | One session until compaction or clear | Files read, tool output, conversation |
| **Instruction memory** | Version-controlled instruction files | Permanent, reviewed like code | Build commands, conventions, architecture map |
| **Task memory** | Plan and progress files in the branch or PR | Life of the task | `PLAN.md`, handoff notes, checklists |
| **Knowledge memory** | Docs, ADRs, skills, issue tracker, auto memory | Long-lived | Decisions and their reasons, runbooks, procedures |

Rules of thumb:
- Put a fact in the **cheapest place that will still be there when needed**: durable facts in files, transient detail in context.
- **Load on demand, not up front**: skills, path-scoped rules and subdirectory instruction files load only when relevant.
- **The repository is the source of truth**: never rely on an earlier session's memory of the code; re-read the file.

## Part 1: Context budgeting for agent sessions

### What earns a place in context

| Load | Leave out |
| --- | --- |
| The files you will change and their direct callers and tests | Whole directories "for context" |
| The relevant line ranges of large files | Generated files, lockfiles, minified bundles, vendored code |
| Error messages and the failing part of the log | Full multi-megabyte logs and build output |
| The plan and acceptance criteria | Old, superseded plans and discussions |
| Summaries returned by subagents | The subagents' raw exploration |

Techniques:
- **Search, then read**: use `rg`, glob and symbol search to find the exact spot; read ranges, not files.
- **Shrink tool output**: `--quiet`, `-q`, `| tail -50`, `| grep -E 'FAIL|ERROR'`, test runners' summary modes, `git diff --stat` before full diffs.
- **Exclude noise** from agent indexing: use `.gitignore`, `.geminiignore` and tool settings to keep build output, data dumps and secrets out of search and context.
- **Reference by path** instead of pasting content ("see `docs/adr/0007-*.md`").
- **Delegate exploration** to a subagent so only its conclusion enters the main context.

### Session lifecycle

1. **Start clean**: one task per session. A new task gets a new session (`/clear` in Claude Code and Gemini CLI, a new session in Codex).
2. **Prime deliberately**: the agent reads instruction files automatically; then point it to the plan, the relevant files, and the skill to use.
3. **Checkpoint**: at milestones, update the plan file and commit, so progress survives compaction, crashes and handoffs.
4. **Compact** at natural boundaries, not mid-step: `/compact` (Claude Code, Codex; Claude Code accepts focus instructions such as `/compact keep the failing test names and the plan`) or `/compress` (Gemini CLI). After compaction, re-read the plan and any file you are about to edit.
5. **Check usage**: `/context all` in Claude Code shows what occupies the window, including the **Memory files** list; `/stats` in Gemini CLI shows token usage; use them when a session feels slow or forgetful.
6. **End with a handoff** if the task continues later (template in `references/templates.md`).

Signs that context is degraded: the agent repeats work, contradicts earlier decisions, ignores instruction files, re-asks answered questions, or edits stale versions of files. Response: write a handoff note, start a fresh session, and prime it from the note.

## Part 2: Instruction and memory files

### Writing rules (all tools)

- Keep each instruction file short: under about 200 lines; Claude Code's guidance targets under 200 lines per `CLAUDE.md` because longer files consume context and reduce adherence.
- Content: purpose, build, test, lint and run commands, architecture map, conventions that differ from defaults, gotchas, and pointers to skills and docs. Not: tutorials, full style guides, task progress, secrets, personal data.
- Specific and verifiable: "Run `make test-integration` before pushing changes under `internal/store/`" beats "test thoroughly".
- No contradictions across files: a later or nested file that disagrees with a parent leaves the agent guessing. Review the whole hierarchy when adding a rule.
- Treat instruction files as code: reviewed in PRs, owned (`CODEOWNERS`), pruned when stale.
- Instruction files are guidance, not enforcement. Use permissions, hooks and CI to enforce hard rules (for example, a pre-tool hook or deny rule that blocks reading `.env`).

### One source, three tools

Keep shared instructions in `AGENTS.md` and import them into the tool-specific files, adding only tool-specific notes:

```markdown
# CLAUDE.md
@AGENTS.md

# GEMINI.md
@./AGENTS.md
```

Recent Claude Code versions also read `AGENTS.md` directly when no `CLAUDE.md` exists; the import keeps behaviour identical across versions. Gemini CLI can also be configured to read `AGENTS.md` directly through `context.fileName` in `settings.json` (for example `["AGENTS.md", "GEMINI.md"]`).

### Claude Code specifics

| Location | Scope | Notes |
| --- | --- | --- |
| Managed policy file (`/etc/claude-code/CLAUDE.md` on Linux, `/Library/Application Support/ClaudeCode/CLAUDE.md` on macOS) | Organisation | Deployed by IT; loads before user and project files |
| `~/.claude/CLAUDE.md` and `~/.claude/rules/` | User, all projects | Personal preferences |
| `./CLAUDE.md` or `./.claude/CLAUDE.md` | Project, shared via git | Team instructions; can import `AGENTS.md` |
| `./CLAUDE.local.md` | Project, personal | Personal notes; add it to `.gitignore` yourself; loads after `CLAUDE.md` in the same directory |
| `./AGENTS.md` | Project | Read directly (v2.1.277+) only when no `CLAUDE.md` or `CLAUDE.local.md` exists in the working directory or above; `AGENTS.override.md` is not read. The `@AGENTS.md` import in `CLAUDE.md` remains the portable option |
| `.claude/rules/*.md` | Project, modular | One topic per file; can be scoped to file paths so they load only when matching files are touched |
| Subdirectory `CLAUDE.md` | Module | Loaded on demand when Claude works with files in that directory |
| Auto memory (`MEMORY.md`) | Per repository | Index plus topic files that Claude writes from your corrections; only the first 200 lines or 25KB of `MEMORY.md`, whichever comes first, load each session, so keep it curated |

Imports use `@path/to/file` (relative to the importing file), recursively up to four levels deep; paths inside code spans are not imported. Files above the working directory load at launch and are concatenated from the top directory down, so more specific instructions appear later. Run `/context all` and check **Memory files** to confirm which memory files are loaded, and `/memory` to open them for editing.

### Codex specifics

- Global: `~/.codex/AGENTS.md` (or `~/.codex/AGENTS.override.md` for a temporary global override).
- Project: Codex walks from the project root down to the current directory; in each directory it takes at most one file, checking `AGENTS.override.md`, then `AGENTS.md`, then names in `project_doc_fallback_filenames`.
- Files are concatenated root first, so closer files override earlier guidance.
- The combined size is capped by `project_doc_max_bytes` (32 KiB by default); content beyond the cap is dropped. Keep files small or split them into nested directories rather than raising the cap indiscriminately.

### Gemini CLI specifics

- Hierarchy: global `~/.gemini/GEMINI.md`, then `GEMINI.md` files in the workspace directories and their parents, then files discovered just in time when a tool accesses a path (scanning up to the trusted root); loaded files are concatenated.
- `/memory show` displays the full loaded context; `/memory reload` (alias `/memory refresh`) reloads after edits; `/memory list` shows the files in use. To persist a fact, edit `GEMINI.md` directly (older releases had `/memory add`; current releases do not).
- `context.fileName` in `settings.json` sets which file names are loaded (for example `AGENTS.md`).
- `/compress` replaces the chat with a summary; `/chat save` and `/chat resume` checkpoint conversations.

### Memory hygiene

- **Durable facts only**: commands, conventions, decisions, known pitfalls. No task status, no dated chatter.
- **No secrets or personal data** in any memory or instruction file, including auto memory and agent-written memory files. Review auto-written memory regularly and delete wrong or sensitive lines.
- **Correct, do not accumulate**: when a fact changes, edit the line; do not append a contradicting one.
- **Prune monthly**: remove rules nobody follows, duplicates of linter config, and anything the code already makes obvious.

## Part 3: Task memory and handoffs

- Keep a `PLAN.md` (or the PR description) with goal, acceptance criteria, numbered steps with verification, status, decisions, and open questions. Update it as you go.
- Record decisions with their reasons in the plan; promote lasting decisions to ADRs (see `ccs-documentation`).
- When subagents do the work, keep the task's working memory in its git-ignored scratchpad (`.agent-scratch/<task-slug>/`): an append-only `ledger.md` with one line per completed task, fix round and ruling, plus brief, report and review files. After compaction, resume from the ledger and `git log`, never from recollection (see `ccs-subagent-driven-development`).
- A handoff note lets a fresh session or another agent resume without the old context. It contains: goal, current state, what was done and verified, what is in progress, the next concrete step, open questions, and commands to run.
- Delete or archive task files when the work merges, so they do not pollute future context.

## Part 4: Subagents and context isolation

- Each subagent starts with a fresh context and the instruction files, not your conversation. Give it a complete brief (goal, files, constraints, standards, done criteria, output format, size limit).
- Ask for compact output: findings with `path:line`, decisions, and evidence, not narration or full file dumps.
- Parallel agents must not share mutable state implicitly: give each its own output file in the scratchpad and its own listed source files, run writers in sequence when files overlap, and let the orchestrator commit. Do not give each agent a copy of the repository.
- Pass briefs and results as files: anything pasted into a dispatch or printed back stays in the orchestrator's context for the rest of the session.
- Verify subagent conclusions before acting on them; a summary is a lossy copy of what happened.

## Part 5: Memory in LLM applications

When building chatbots, assistants and agents (see also `ccs-genai-engineering`):

| Memory type | Purpose | Implementation |
| --- | --- | --- |
| **Short-term (conversation buffer)** | Recent turns for coherence | Last N turns or a token budget, trimmed oldest first, always keeping the system prompt and the latest user message |
| **Running summary** | Older turns without the token cost | Summarise turns that fall out of the buffer into a rolling summary; store it with the conversation |
| **Working memory (task state)** | Structured state of the current task | Typed state object (slots, plan, tool results) stored by the application, not reconstructed from chat text |
| **Long-term (semantic) memory** | Facts about the user or domain across sessions | Explicit, typed memory records (with source, timestamp, confidence) retrieved by relevance; vector or keyword search |
| **Episodic memory** | Past interactions that may matter later | Indexed transcripts or summaries with retention limits |
| **Procedural memory** | How to do things | Prompts, skills and tools versioned in code, not learned silently |

Design rules:
- **Budget tokens explicitly**: allocate the window (for example system and instructions 10%, retrieved knowledge 40%, conversation 30%, response 20%) and enforce it in code with a tokenizer, not by guesswork.
- **Order matters**: stable content first (system prompt, tools, durable instructions) to benefit from prompt caching; volatile content (latest turns, retrieved chunks) last.
- **Write memory deliberately**: extract candidate memories with a dedicated step, validate them (schema, deduplication, conflict resolution), and store with provenance. Never let the model write arbitrary text into long-term memory unchecked.
- **Retrieve selectively**: top-k relevant memories filtered by user and tenant, with recency weighting; cap the number and size injected per turn.
- **Isolation and permissions**: memory is scoped to the user and tenant; retrieval filters enforce this in the query, never in the prompt.
- **Privacy**: tell users what is remembered, let them view, correct and delete memories, apply retention limits, and never store sensitive categories without an explicit basis (see `ccs-secure-coding` references on data protection).
- **Prompt injection**: retrieved memories and documents are untrusted input; a malicious memory written in one session must not grant permissions or alter instructions in another.
- **Evaluate memory**: test recall of stored facts, absence of cross-user leakage, behaviour after summarisation, and degradation over long conversations.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Put everything in CLAUDE.md so the agent never forgets." | Long instruction files dilute attention and cost tokens every turn. Keep them short; load detail on demand. |
| "The agent remembers what we did yesterday." | A new session starts empty. Write the plan and handoff to files. |
| "Paste the whole log so it has all the information." | It buries the signal and can evict important context. Extract the failing part. |
| "Auto memory will keep itself tidy." | It accumulates wrong and stale notes. Review and prune it. |
| "Just send the entire chat history to the model." | Cost and latency grow without bound and quality drops. Budget, summarise and retrieve. |
| "We will add deletion of user memories later." | Privacy laws require it now, and retrofitting is hard. Design view, correct and delete from the start. |

## Verification checklist

- [ ] Instruction files are short, specific, non-contradictory, single-sourced through `AGENTS.md` imports, and contain no secrets or personal data.
- [ ] Loaded context verified with the tool (`/context all` in Claude Code, `/memory show` in Gemini CLI, or by asking Codex to summarise its instructions).
- [ ] Hard rules are enforced with permissions, hooks or CI, not only with instruction text.
- [ ] Long tasks keep a plan file; sessions end with a handoff note when work continues.
- [ ] Sessions are compacted or cleared at milestones; tool output is trimmed before entering context.
- [ ] Subagents receive complete briefs and return compact, verified results.
- [ ] LLM products budget tokens in code, summarise and retrieve memory selectively, isolate memory per user and tenant, and support viewing and deleting memories.
