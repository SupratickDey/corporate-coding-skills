# Code-intelligence and token-saving tools

Optional tools that automate the rules in `../SKILL.md`. They are examples, not endorsements. Every one needs the adoption checks in the skill (data review, freshness, one-checkout fit, licence, measured benefit) before use on company code. Feature descriptions below come from each project's own documentation as reviewed in December 2026; savings figures are the vendors' claims, not measurements by this library.

## Techniques and the tools that automate them

| Technique (skill rule) | Manual baseline | Tool category |
| --- | --- | --- |
| Filter command output, keep failures (1) | `scripts/run-quiet.sh`, quiet flags | Output-filtering proxy between the agent and its tools |
| Read structure before content (3) | `rg -n` outlines, `ctags -x` | File skeletons from a parsed index |
| Navigate by symbol (4) | `rg -n 'name\('` with path filters | Language-server bridge, code graph |
| Do not re-read (5) | `git diff -- path` after edits | Read deduplication in an output proxy |
| Review from the blast radius (6) | changed files plus `rg` for callers and tests | Graph impact analysis |
| Retrieve by meaning | precise `rg` patterns | Hybrid keyword and vector search |

## Tools

| Tool | What it does | Data and operations notes |
| --- | --- | --- |
| Tokenade | Local CLI between the agent and its tools: output filtering, read deduplication, code navigation (search, map, skeleton, impact) | Its documentation states it sends a usage record per compaction (token counts, agent, model, program name) for plan metering; check the licence and plan terms and review that telemetry before use |
| codegraph | Pre-indexed code knowledge graph (Tree-sitter, SQLite) served over MCP, re-indexed incrementally on file changes | Local index in a `.codegraph/` directory; its installer can edit global agent instruction and permission files, so review those changes |
| code-review-graph | Tree-sitter graph over MCP built for review: blast-radius analysis, minimal review set, review-delta and PR review workflows | Local SQLite graph; hooks update it on edits and commits; optional embeddings for semantic search |
| Serena | MCP toolkit that drives real language servers: find symbol, find references, implementations, diagnostics, symbol-level edits | Local; needs each language's server installed; tool names can collide with other MCP servers |
| tokensave | Rust MCP server with a semantic code graph, impact analysis and edit primitives; single binary, many languages | Local libSQL index; some versions document per-agent worktrees for multi-agent work, which this library does not use: keep agents on one checkout with sequential writers |
| claude-context | Hybrid BM25 and vector code search over MCP with incremental (Merkle tree) re-indexing | Requires an embedding provider and a vector database; with the default hosted providers, code chunks leave the machine, so use local providers (for example a local embedding model and a self-hosted vector database) or get approval for the data class |

## Evaluation procedure

1. Pick three real tasks: a bug fix, a feature touching several files, and a PR review.
2. Run each with and without the tool on the same model; record total tokens, tool calls, wall time and whether the result was correct (`/context` or the agent's usage report).
3. Check freshness: edit a function, then query it immediately; the result must reflect the edit or say the index is stale.
4. Record the data flow (what leaves the machine, where it is stored) and get the approval `ccs-ai-assisted-development` requires for that data class.
5. Adopt only if correctness is unchanged and the saving is material; pin the version and document setup in the repository README.
