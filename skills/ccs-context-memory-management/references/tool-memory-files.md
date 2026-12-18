# Tool-specific memory files

Moved out of `SKILL.md`. Shared source-of-truth pattern: keep shared instructions in `AGENTS.md` and import it from tool-specific files.

## Claude Code specifics

| Location | Scope | Notes |
| --- | --- | --- |
| Managed policy file (`/etc/claude-code/CLAUDE.md` on Linux, `/Library/Application Support/ClaudeCode/CLAUDE.md` on macOS, `C:\Program Files\ClaudeCode\CLAUDE.md` on Windows) | Organisation | Deployed by IT; loads before user and project files |
| `~/.claude/CLAUDE.md` and `~/.claude/rules/` | User, all projects | Personal preferences |
| `./CLAUDE.md` or `./.claude/CLAUDE.md` | Project, shared via git | Team instructions; can import `AGENTS.md` |
| `./CLAUDE.local.md` | Project, personal | Personal notes; add it to `.gitignore` yourself; loads after `CLAUDE.md` in the same directory |
| `./AGENTS.md` | Project | Read directly (v2.1.277+) only when no `CLAUDE.md` or `CLAUDE.local.md` exists in the working directory or above; `AGENTS.override.md` is not read. The `@AGENTS.md` import in `CLAUDE.md` remains the portable option |
| `.claude/rules/*.md` | Project, modular | One topic per file; can be scoped to file paths so they load only when matching files are touched |
| Subdirectory `CLAUDE.md` | Module | Loaded on demand when Claude works with files in that directory |
| Auto memory (`MEMORY.md`) | Per repository | Index plus topic files that Claude writes from your corrections; only the first 200 lines or 25KB of `MEMORY.md`, whichever comes first, load each session, so keep it curated |

Imports use `@path/to/file` (relative to the importing file), recursively up to four levels deep; paths inside code spans are not imported. Files above the working directory load at launch and are concatenated from the top directory down, so more specific instructions appear later. Run `/context all` and check **Memory files** to confirm which memory files are loaded, and `/memory` to open them for editing.

## Codex specifics

- Global: `~/.codex/AGENTS.md` (or `~/.codex/AGENTS.override.md` for a temporary global override).
- Project: Codex walks from the project root down to the current directory; in each directory it takes at most one file, checking `AGENTS.override.md`, then `AGENTS.md`, then names in `project_doc_fallback_filenames`.
- Files are concatenated root first, so closer files override earlier guidance.
- The combined size is capped by `project_doc_max_bytes` (32 KiB by default); content beyond the cap is dropped. Keep files small or split them into nested directories rather than raising the cap indiscriminately.

## Gemini CLI specifics

- Hierarchy: global `~/.gemini/GEMINI.md`, then `GEMINI.md` files in the workspace directories and their parents, then files discovered just in time when a tool accesses a path (scanning up to the trusted root); loaded files are concatenated.
- `/memory show` displays the full loaded context; `/memory reload` (alias `/memory refresh`) reloads after edits; `/memory list` shows the files in use. To persist a fact, edit `GEMINI.md` directly (older releases had `/memory add`; current releases do not).
- `context.fileName` in `settings.json` sets which file names are loaded (for example `AGENTS.md`).
- `/compress` replaces the chat with a summary; `/chat save` and `/chat resume` checkpoint conversations.


## Application memory types

| Memory type | Purpose | Implementation |
| --- | --- | --- |
| **Short-term (conversation buffer)** | Recent turns for coherence | Last N turns or a token budget, trimmed oldest first, always keeping the system prompt and the latest user message |
| **Running summary** | Older turns without the token cost | Summarise turns that fall out of the buffer into a rolling summary; store it with the conversation |
| **Working memory (task state)** | Structured state of the current task | Typed state object (slots, plan, tool results) stored by the application, not reconstructed from chat text |
| **Long-term (semantic) memory** | Facts about the user or domain across sessions | Explicit, typed memory records (with source, timestamp, confidence) retrieved by relevance; vector or keyword search |
| **Episodic memory** | Past interactions that may matter later | Indexed transcripts or summaries with retention limits |
| **Procedural memory** | How to do things | Prompts, skills and tools versioned in code, not learned silently |


## More common rationalizations

| Excuse | Reality |
| --- | --- |
| "Auto memory will keep itself tidy." | It accumulates wrong and stale notes. Review and prune it. |
