# How This Library Is Verified

Skills are instructions that agents follow literally, so every release is checked for format, style, technical accuracy and working examples. This page records the checks and their evidence.

## Automated gates (every pull request and push to `main`)

| Check | Tool | What it proves |
| --- | --- | --- |
| Skill format | `scripts/validate_skills.py` | Frontmatter `name` and `description` are valid; `SKILL.md` stays under 500 lines; referenced files exist; cross-references point to real skills and agents; manifest versions agree |
| Professional text | `scripts/validate_skills.py` and `check_text_style.py` | No em dashes, en dashes, emojis, arrows, smart quotes or invisible characters in any text file |
| Claude Code plugin | `claude plugin validate .` | Plugin, marketplace and agent manifests are valid |
| Installers | ShellCheck, PSScriptAnalyzer | `install.sh` and `install.ps1` are free of lint warnings |
| Statistics | `scripts/check_stats_fresh.sh` (also run by the release workflow and a pre-commit hook) | README numbers and `docs/stats.json` match the skill files |

## Example verification (performed during development)

| Material | Check | Result |
| --- | --- | --- |
| Normalised PostgreSQL schema (`ccs-database-design/references/oltp-schema-design.md`) | Executed on PostgreSQL 16, plus 10 behaviour tests: cross-tenant references, check constraints, exclusion constraint on price ranges, partial unique index, case-insensitive uniqueness, row-level security for reads and writes | All behaved as documented |
| `dim_date` generator (`ccs-data-modeling/references/star-schema-example.md`) | Executed on PostgreSQL 16 | 7,670 rows generated as expected |
| C++ examples (`ccs-cpp/references/examples.md`) | Compiled with `g++ -std=c++23 -Wall -Wextra -Werror -pthread` and run | Pass |
| Python code blocks (all skills) | Parsed with `ast.parse` | No syntax errors |
| Go code blocks (all skills) | Parsed with `gofmt -e` | No syntax errors |
| Logger setup (`ccs-logging/references/logger-setup.md`) | Executed with structlog | JSON output with uppercase level, service metadata and redacted token |
| Context assembler (`ccs-context-memory-management/references/llm-app-memory.md`) | Randomised property test, 2,000 cases | Assembled context never exceeds the budget |
| Concurrency examples (`ccs-concurrency-parallelism/references/concurrency-patterns.md`) | Python lost-update demo run 3 times; Go counter under `go test -race`; Go worker pool 20 runs under `-race` with a goroutine-count leak check and `go vet`; PostgreSQL `SKIP LOCKED` job claim with 8 concurrent workers over 500 jobs; fencing-token update with tokens 42, 42, 41, 43 | Racy code loses updates and is flagged; fixed versions pass with no leaks; every job claimed exactly once; fencing accepts the current and newer tokens and rejects the stale one |
| Edge-case tests (`ccs-edge-cases/references/edge-case-tests.md`) | pytest with Hypothesis (20 tests), a 20,000-example idempotence run and 6 injected mutations | 20 passed; idempotence holds; all 6 mutations caught |
| Subagent scripts (`ccs-subagent-driven-development/scripts/`) | ShellCheck; runs in scratch repositories covering creation, reuse, invalid slugs, `-C`, outside-git, 8 and 20 concurrent starts, linked worktrees, submodules, detached and unborn HEAD, multi-commit, empty and reversed ranges, bad revisions, and `color.ui=always` plus `diff.external` | Scratchpad stays git-ignored with one ledger; review packages contain resolved SHAs and a plain patch; bad input exits 2 or 3 |
| PR review commands (`ccs-pr-review`) | Local bare-repository simulation of `refs/pull/N/head`: fetch, merge-base versus tip diff, force-push re-fetch with and without `+`, `git range-diff`, detached checkout of the pinned SHA; review JSON parsed; gh 2.89 flags checked with `--help` | Merge-base diff shows only the PR's change; without `+` a force-pushed PR is rejected, with `+` it updates; JSON valid |
| Token-efficiency scripts (`ccs-token-efficiency/scripts/run-quiet.sh`, `ccs-subagent-driven-development/scripts/ledger-status.sh`) | ShellCheck; success, short and long failures, 3 MB single-line and binary output, missing and non-executable commands, SIGTERM, stdin passthrough, paths with spaces, usage errors; ledgers with malformed spacing, task numbers above 9 and no final newline | Output capped at about 8 KB on failure and 2 KB on success with the log path; exit codes preserved; no orphaned child; ledger counts correct |
| Text style checker | Tested on violating files, commit messages, allow-listed locale files and `--fix` | Detects all classes; `--fix` never changes code syntax |
| Installers | Installed and uninstalled into temporary home and project directories | Skills, agents and instruction files placed and removed correctly |

Rattle and AnTT (v1.8.0): `antt` and `antt-core` were built from source at commit 3237c149 with Rust 1.97 instead of the pinned nightly, at a lower optimisation level and with overflow checks on. The self-contained AnTT examples passed `antt check --no-cache`, and selected theorems passed the second kernel with no axioms. Planted faults were refused. The Rattle code, and the proof files that import modules generated by its compiler, were not compiled: the bootstrap needs 32 GiB of memory.

## Independent reviews

Review is done by separate, read-only reviewer agents that did not write the content. Their findings are applied before release. Examples for toolchains that are not installed in the review environment (.NET, Dart, Scala, Elixir, R, PowerShell, Swift) were checked against official documentation rather than executed.

| Round | Scope | Findings | Outcome |
| --- | --- | --- | --- |
| 1 | 20 language skills | 30 | All applied in v1.1.0 (for example a C# record that did not compile and a PowerShell catch scope bug) |
| 2 | 17 data, architecture and operations skills | 30 | All applied in v1.1.0 (for example BigQuery partition-filter traps, Snowflake `INSERT OVERWRITE` semantics, SCD2 history, burn-rate maths) |
| 3 | Fact-check of 7 newest skills and the 4 agent definitions against official documentation and installed tools (Claude Code, Codex and Gemini CLI docs, gemini-cli 0.73.0 package, scalene, memray, py-spy, structlog, Microsoft and OpenTelemetry docs) | 16 | All applied in v1.2.0 (for example removed Gemini `/memory add`, new scalene and dotnet-trace syntax, corrected trace-correlation guidance, OpenTelemetry exception attribute names, Claude Code auto memory limits and direct AGENTS.md support) |
| 4 | Fact-check of `ccs-concurrency-parallelism` and `ccs-edge-cases` against the Go memory model, Python, Tokio, Kubernetes, Valgrind, Rust and .NET documentation, plus re-running every example (Python 3.13, Go 1.24 with `-race`, PostgreSQL 16) | 12 | All applied in v1.3.0 (for example Go data-race semantics, `functools.cache` is not a once primitive, a non-idempotent username normaliser, an off-by-one fencing-token predicate, .NET case folding, Tokio `JoinSet` drop semantics) |
| 5 | Adversarial review of `ccs-critical-analysis`, the `ccs-critical-reviewer` agent and the new baseline rules, with claims re-run (Python `functools.cache` with 8 concurrent threads, PostgreSQL 16 fencing predicates, Go memory model, Claude Code `AskUserQuestion` documentation) | 13 | All applied in v1.4.0 (for example two contradictory baseline rules, a guard against manufactured disagreement, data classification for second-model briefs, a Refuted confidence label, subagents returning questions to the caller) |
| 6 | Independent review of `ccs-subagent-driven-development`, its scripts and the related skill and agent changes against the Superpowers source (commit 522986d), the Claude Code subagent documentation, and script experiments (worktrees, submodules, detached and unborn HEAD, symlinked paths, 20 concurrent runs, user git configuration) | 14 | All applied in v1.5.0 (for example no orchestrator fixes after the fix-loop cap, a fresh review for parallel writers, review packages immune to colour and external-diff settings, ledger ownership check on resume, nesting controls for built-in agents) |
| 7 | Independent review of `ccs-pr-review`, `ccs-review-feedback` and the `ccs-code-review` changes, with gh 2.89 flags, GitHub REST documentation and local bare-repository simulations of PR refs, force-pushes, merge-base diffs and `range-diff` | 13 | All applied in v1.5.0 (for example running the pinned commit instead of `gh pr checkout`, a safety section for running PR code, a CI-change row, force-push guidance aligned with `ccs-git-workflow`, conversation comments collected, inline comments limited to diff hunks) |
| 8 | Final review of v1.6.0 on the most capable model: mechanical lists of every reworded line in the ten slimmed skills checked for lost substance, agent fields and Claude Code claims checked against the skills and sub-agents documentation, scripts attacked (huge single-line and binary output, signals, stdin, malformed ledgers), tool claims checked against the projects' pages | 15 | All applied in v1.6.0 (for example a byte cap and signal handling in `run-quiet.sh`, the `Skill` tool for agents told to load skills, corrected Tokenade, codegraph and tokensave data-flow notes, restored worktree and scratchpad caveats, robust ledger parsing, six restored details) |
| 9 | Full review of all 67 skills in nine batches, each checked by an independent reviewer on the most capable model against a written rubric (accuracy and currency against official sources as of December 2026, examples executed where a toolchain was present, gaps, verifiability, consistency, structure); capped fix rounds with scoped re-reviews | 115 (28 major and 79 minor in first reviews, 8 more found in re-reviews) | All applied in v1.7.0 (for example a logger that copied local variables into logs, weakened lockout and password rules restored, a dbt `--empty` run that closed snapshot rows, Kubernetes 1.36 to 1.38, PHP 8.6, tfsec replaced by Trivy, `id-token: write` scoped to signing jobs) |
| 10 | Final whole-branch consistency review of v1.7.0 on the most capable model: cross-skill contradictions, goal-discipline rules across skills, agents and baseline, budgets and gates | 17 (2 major, 15 minor) | All applied in v1.7.0 (status-block-first rule added to four agents, three deferred minors, consistent unmet-goal wording; release housekeeping done at release); scoped re-review resolved 16 of 16 with no new findings |
| 11 | Independent review of `ccs-rattle`, `ccs-antt`, the proof gate script and the style-check exemption against the Rattle repository (commit 3237c149): claims compared with the guide, reference and threat model, AnTT blocks rerun, both scripts attacked | 16 (4 major, 12 minor, including 1 found in the re-review) | 14 fixed in v1.8.0 (for example a gate that passed on an empty folder, positional arguments and aliases that bypassed it, a baseline rule that banned AnTT syntax). 2 minor edge cases are documented in the script docstrings: an unclosed `antt` fence in a list or HTML comment, and nested Bazel workspaces |

## Principles

- Claims about tools (commands, flags, file locations, config keys, metric names) are verified against official documentation or by running the tool.
- Examples are run or compiled where a toolchain is available; where it is not, they are reviewed by an independent agent and marked as fragments.
- Releases are created only from a verified state by the automated `release` workflow.
