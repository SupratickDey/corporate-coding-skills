---
name: ccs-token-efficiency
description: Token-efficient agent work - filtered command output, structure-first reading, symbol navigation, blast-radius review, code-intelligence tools. Use when context or cost matters.
---

# Token Efficiency

Every byte an agent reads stays in its context for the rest of the session, is paid for on every later turn, and dilutes attention on what matters. Most waste comes from three habits: dumping command output, reading whole files to find one function, and re-reading what has not changed. This skill sets the techniques that remove that waste without losing information, and the policy for optional code-intelligence tools that automate them.

## When to use

- Any agent session on a non-trivial repository, especially long sessions, large codebases or many subagents.
- Running builds, tests, linters or other commands with long output.
- Exploring unfamiliar code, reviewing a change, or briefing subagents.
- Evaluating a token-saving or code-intelligence tool for the team.

## Rules

1. **Filter command output, never failures.** Use quiet flags (`pytest -q`, `go test ./...` (prints package results and failures only), `npm --silent`, `mvn -q`, `cargo test -q`, `terraform plan -no-color -compact-warnings`), or wrap the command with `bash <skill-dir>/scripts/run-quiet.sh -- <command>`, which keeps the full log on disk, prints a short tail on success, and prints the whole output (or the error lines and tail with the log path) on failure. Never truncate a failure without saying where the full output is.
2. **Bound every listing.** `git --no-pager log --oneline -n 20`, `git diff --stat` before `git diff`, `ls` a directory before a recursive listing, `rg -l` before `rg` with matches, `head -n 50` on any data file, `--jq` or `jq` to select fields from JSON.
3. **Read structure before content.** Get the outline first (`rg -n '^\s*(pub(\([a-z]+\))? )?(async )?(class|def|func|fn|interface|type|public|private|protected|export) '`, `ctags -x`, language-server document symbols), then read only the line ranges you need (`sed -n 'START,ENDp'` or the read tool's offset and limit). Read a whole file only when it is small or you will edit most of it.
4. **Navigate by symbol, not by text dump.** To find a definition, its callers or its implementations, use a language server or a code graph when available; otherwise a targeted `rg -n 'name\('` with a path filter. Search for the function that does X, not every file that mentions X.
5. **Do not re-read unchanged content.** Track what you have read. After an edit, read the diff (`git diff -- path`) rather than the whole file again; re-run a command only when its inputs changed. Exception: the task brief, which agents re-read after compaction, every 10 turns and before reporting (`ccs-subagent-driven-development`).
6. **Review from the blast radius.** For a change, list changed symbols, then their callers and covering tests, and read only those (`ccs-pr-review`). A graph tool can compute the set; without one, `git diff --name-only` plus `rg -n` for each changed public symbol gives the same answer more slowly.
7. **Batch independent calls.** Issue independent reads and commands in one turn instead of one per turn.
8. **Keep subagent traffic small.** Briefs and reports are files; replies are short status blocks; constraints shared by every task are one file referenced by path (`ccs-subagent-driven-development`).
9. **Prefer cheap agents for cheap work.** Searching and summarising go to a small, read-only explorer agent; the expensive model reasons over its condensed result.
10. **Measure.** Check context use with the agent's own tools (in Claude Code, `/context` for the window and `/skill-doctor` for each skill's listing cost, v2.1.252 or later; otherwise `/skills` and press `t` to sort by token count) before and after a change in practice.

## Code-intelligence tools (optional)

Pre-built indexes, code graphs and language-server bridges automate rules 3, 4 and 6 and can cut exploration cost substantially on large repositories. Adopt one only after:

- **Data review** under `ccs-ai-assisted-development`: where does code or telemetry go? Tools that embed code with a hosted model or report usage send data off the machine; use local embedding and storage, or get approval for the data class.
- **Freshness**: the index updates on edits and commits; stale results must be detectable.
- **Fit with one checkout**: the index tolerates sequential writers in one checkout (`ccs-subagent-driven-development`); do not create worktrees per agent to suit a tool.
- **Licence and supply chain**: licence compatible with company policy, version pinned, installed from the official source (`ccs-secure-coding`).
- **Measured benefit**: compare tokens and tool calls on a few real tasks with and without the tool; vendor benchmarks are claims until reproduced.

Tool categories and examples, with their data-flow notes, are in `references/code-intelligence-tools.md`.

## Examples

**Test run.** Bad: `pytest` printing 3,000 lines of passing dots into context. Good: `bash run-quiet.sh -- pytest -q` prints `OK exit=0 lines=412 log=/tmp/run-quiet.Ab12Cd` and the summary line; on failure it prints the failures and where the full log is.

**Finding a function.** Bad: read five 800-line files that mention `validateToken`. Good: `rg -n 'func validateToken\(' --type go` returns one location; read lines 120 to 175 of that file, then `rg -n 'validateToken\(' --type go -l` for callers.

**Re-checking after an edit.** Bad: read the whole file again. Good: `git diff -- internal/auth/token.go`.

## Common rationalizations

| Rationalization | Why it fails |
| --- | --- |
| "I will read the whole file to be safe" | Unread lines are not safer; they crowd out the lines that matter and are paid for every turn |
| "Truncating output might hide the error" | Only success output is trimmed; failures print in full or with the log path |
| "Re-reading is cheap" | Every read stays in context for the rest of the session |
| "A code graph tool is always worth it" | It can leak code or telemetry, go stale, or cost more to run than it saves; measure and review first |
| "The subagent needs all the context" | It needs its task, the interfaces it touches and the constraints; more dilutes it |

## Verification checklist

- [ ] Long command output was filtered or summarised, and every failure was shown in full or with its log path.
- [ ] Files were opened outline first and read by line range unless small or fully edited.
- [ ] Definitions and callers were found by symbol search, not by reading whole files.
- [ ] No unchanged file or output was re-read; edits were checked with a diff.
- [ ] Reviews read the blast radius (changed symbols, callers, tests), not the whole repository.
- [ ] Subagent briefs, reports and shared constraints were files; replies were short status blocks.
- [ ] Any code-intelligence tool passed the data, freshness, licence and measured-benefit checks.
