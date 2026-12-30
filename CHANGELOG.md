# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.10.0] - 2026-12-30

### Added

- `ccs-blood`: standard for Blood, the compiled language whose signatures state needs, failures and borrows. Adoption gate (early pre-alpha, not for production), services and layers, capabilities, ownership and hidden clones, traps and run-time contracts, concurrency and testing, with references for tested examples, packages, foreign code, CI and upgrades.

### Fixed

- The overview screenshot and dashboard no longer cut off long category names.

## [1.9.0] - 2026-12-28

### Added

- `ccs-visual-design`: colour, typography, layout, signs of machine-made design, posters and custom brand themes. Six original themes with measured contrast and colour-blind separation (`check_theme.py`), and `render_preview.sh`, which turns a deck, document or workbook into page images and a contact sheet.
- `ccs-presentations`: story and slide rules, `deck_kit.py` (editable, themed PowerPoint decks with native charts and tables and real placeholders) and `check_deck.py` (overflow, overlap, small text, titles, alt text).
- `ccs-office-documents`: Word and PDF documents, `doc_kit.py` (styles, cover, contents with page numbers, tables, figures) and `check_document.py`.
- `ccs-spreadsheets`: workbook structure, formulas and formats, `sheet_kit.py` (named inputs, live formulas, native charts, print setup) and `check_workbook.py` (recalculates a copy and reports errors).
- `ccs-data-visualization`: choosing and drawing honest charts, dashboards and `chart_style.py` for matplotlib.
- New catalog category "Documents and visual communication" and a gallery of rendered sample output.

## [1.8.0] - 2026-12-23

### Added

- `ccs-rattle`: standard for Rattle, the verified Rust-like language published on 2026-12-17. Adoption gate (research preview, not for production), contracts, a table of contracts that say less than they read, proof integrity rules, code rules that differ from Rust, what a verdict does and does not say, testing, and references for examples, builds, CI, caches and foreign code.
- `skills/ccs-rattle/scripts/check_proof_gates.py`: fails a build when BUILD files skip proofs or admit axioms without a recorded exception, or when a `.bazelrc` accepts prechecked proofs.
- `ccs-antt`: standard for the specifications and proofs behind Rattle contracts, with a worked proof accepted by `antt check` and by the second kernel.

### Changed

- `check_text_style.py` and `validate_skills.py` allow four arrow operators (U+2190, U+2192, U+2194, U+21A6) in `.antt` and `.rt` files and in Markdown fences tagged `antt` or `rattle`, because those languages have no ASCII form. Prose and all other code stay under the full ban.

## [1.7.0] - 2026-12-18

### Changed

- Full review and enhancement of all 67 skills against a written rubric: accuracy and currency as of December 2026 (checked against official sources), executable examples, gaps a senior engineer would expect, verifiable rules, cross-skill consistency, and structure. Nine batches were written by subagents in one checkout and each batch was checked by an independent reviewer on the most capable model, followed by capped fix rounds and a final whole-branch consistency review with one fix wave.
- Notable corrections: a structlog setup that copied local variables (possible secrets) into logs; current versions (for example Kubernetes 1.36 to 1.38, PHP 8.6, Terraform 1.16 and 1.17, Go 1.26, distroless Debian 13, GitHub Actions v7); OpenTelemetry `db.system.name`; DORA five metrics; Ingress NGINX retirement and Gateway API; tfsec replaced by Trivy config scanning; dbt snapshot `hard_deletes` versus `--empty` builds; MISRA C:2025; StructuredTaskScope status; NuGet audit level; Postgres type mapping for dbt contracts; Knowledge Catalog naming.
- Security controls kept or restored during review: account lockout, a 12-character password minimum, safe password hashing per OWASP (no unsafe bcrypt pre-hash), trusted publishing and provenance for registries, "no secrets in any names", `id-token: write` scoped to jobs that need it including keyless signing.
- Goal discipline for agents: briefs state goal, numbered acceptance criteria and non-goals; reports start with the status block including `CRITERIA: N of M met`, followed by the goal restatement; agents re-read the brief after compaction, every 10 turns and before reporting; a forbidden-shortcuts list (skipping or weakening tests, mocking the unit under test, TODO stubs, unverified claims, silent scope narrowing, partial work presented as done); orchestrators check each report against the criteria and handle drift. Applied to `ccs-subagent-driven-development`, `ccs-ai-assisted-development`, all seven agents and the baseline (`context/STANDARDS.md`).
- `check_text_style.py` also flags bullets, soft hyphens and word joiners. `validate_skills.py` skips the git-ignored `.agent-scratch` directory.

## [1.6.0] - 2026-12-18

### Added

- `ccs-token-efficiency`: token-saving practices adopted from code-intelligence tools (Tokenade, codegraph, code-review-graph, Serena, tokensave, claude-context) and written as tool-agnostic rules: filter command output but keep failures, bound every listing, read structure before content, navigate by symbol, never re-read unchanged content, review from the blast radius, batch independent calls, send cheap work to cheap agents, and measure. Ships `scripts/run-quiet.sh` (full log on disk; short tail on success; whole output or error lines plus tail on failure; line and byte caps; stdin passthrough; no orphaned child on interrupt) and a reference comparing the tools, their data flows and an adoption procedure.
- Agents `ccs-implementer` (standard model, 80 turns, one task per brief, status-block reply) and `ccs-explorer` (small model, read-only, 30 turns, at most 200-word cited answers).
- `ccs-subagent-driven-development`: `scripts/ledger-status.sh` summarises progress so the orchestrator never re-reads the whole ledger; a shared `constraints.md` referenced by path from every brief; a 10-line status block at the top of every report and as every reply; a "when to delegate" table; a roles table with model and `maxTurns` per role; an orchestrator context budget; `references/orchestration-details.md` for the full procedure.
- Token budgets in `scripts/validate_skills.py` (description at most 250 characters, all descriptions at most 14,000, SKILL.md body at most 12,000, `context/STANDARDS.md` at most 5,000, agent description at most 300) and token metrics in `scripts/build_stats.py`, the README and the dashboard.

### Changed

- All 67 skill descriptions rewritten as trigger-first summaries: the skill listing that loads on every turn fell from about 9,300 to about 2,500 estimated tokens, so Claude Code is far less likely to drop descriptions to fit its listing budget.
- The always-on baseline (`context/STANDARDS.md`, shipped as `AGENTS.md`) fell from about 2,000 to about 900 estimated tokens per turn: its skill map, which duplicated the skill listing, was replaced by a pointer, and the text was tightened. It adds a "spend context deliberately" rule.
- Ten skills over the body cap were restructured with the most important rules first and detail moved to new reference files (`ccs-critical-analysis`, `ccs-ai-assisted-development`, `ccs-context-memory-management`, `ccs-concurrency-parallelism`, `ccs-edge-cases`, `ccs-data-modeling`, `ccs-pr-review`, `ccs-code-comments-and-style`, `ccs-engineering-standards`, `ccs-subagent-driven-development`). The largest invoked skill fell from about 4,900 to about 2,900 estimated tokens; total guidance is unchanged at about 120,000 words.
- All seven agents have `maxTurns`, the `Skill` tool so they can load the skills their briefs name, and short descriptions; the code reviewer returns the status block when asked.
- `ccs-pr-review` reviews from the blast radius first; `ccs-ai-assisted-development` and `ccs-context-memory-management` link the token-efficiency rules.

## [1.5.0] - 2026-12-15

### Added

- `ccs-subagent-driven-development`: orchestrating subagents in one checkout with one git-ignored scratchpad (`.agent-scratch/<task-slug>/`) instead of a clone or worktree per agent, adapted from the Superpowers subagent-driven-development, dispatching-parallel-agents and using-git-worktrees skills. Covers the progress ledger, briefs, reports and review packages as files, sequential implementers, rules for safe parallel work in one checkout, per-task review with two verdicts, a five-round fix loop, a final whole-branch review with one fix wave, model selection, resuming after compaction, bounded waiting and cleanup. Ships `scripts/scratchpad.sh` and `scripts/review-package.sh` (ShellCheck clean, tested for concurrency, worktrees, submodules, detached and unborn HEAD, bad ranges and user git configuration) and a reference with brief, report, ledger and reviewer templates.
- `ccs-pr-review`: the pull request review workflow. Covers fetching the PR head into the current checkout with a force-push-safe refspec, pinning the reviewed SHA, diffing from the merge base, running PR code safely, posting one batched review with inline comments through the GitHub REST API, choosing the verdict, re-reviewing with incremental diffs or `git range-diff`, merge readiness, and special PR types including CI changes.
- `ccs-review-feedback`: handling review comments as the author, adapted from the Superpowers receiving-code-review skill. Covers collecting inline, review and conversation comments, clarifying before implementing, verifying each item, YAGNI checks, evidence-based pushback, thread replies, fixup commits during review, and agent authorisation.

### Changed

- The baseline (`context/STANDARDS.md`) adds "one checkout, one scratchpad for agents". `ccs-ai-assisted-development`, `ccs-context-memory-management`, `ccs-git-workflow` and `ccs-plan-and-implement` no longer recommend a worktree per parallel agent, and now point to the new skill.
- `ccs-code-review` links the two new review skills, adds "Requesting a review from an agent", and says an agent gives a recommended verdict while a human sets the actual one.
- All five subagents work in the checkout they are given, never clone, create worktrees or dispatch subagents, and may write only the report file named in their brief.
- `.gitignore` ignores `.agent-scratch/`.

### Fixed

- CI: two `validate` runs on checkpoint commits failed because the statistics were not regenerated before committing. `scripts/check_stats_fresh.sh` is now the single freshness check, run by CI, by the release workflow before tagging, and by a new pre-commit hook; `AGENTS.md` requires it before every commit, including checkpoints.
- CI: the PowerShell job retries `Install-Module PSScriptAnalyzer` up to three times, because a transient PowerShell Gallery lookup failure failed one run.

## [1.4.0] - 2026-12-11

### Added

- `ccs-critical-analysis`: detailed analysis before acting and independent judgement. Covers framing, claim ledgers (Verified, Likely, Assumption, Unknown), generating real alternatives, challenging the leading option with a pre-mortem, depth matched to stakes (Quick, Standard, Deep), verifying every LLM suggestion (including the agent's own earlier output, subagent reports and AI code reviews), resisting sycophancy and pressure, when and how to ask the user questions, and when and how to consult a second model with a neutral brief. The reference file has templates for analysis records, triage tables, question formats, second-opinion and adversarial briefs, disagreement reconciliation and professional pushback, plus a worked example.
- `ccs-critical-reviewer` subagent: a read-only adversarial reviewer for plans, designs and LLM suggestions that verifies load-bearing claims, attacks the leading option, lists missed alternatives and user-only questions, and returns a verdict.

### Changed

- `context/STANDARDS.md` baseline adds two always-on rules: analyse rather than agree, and ask when a wrong guess is expensive.
- `ccs-ai-assisted-development`, `ccs-code-review` and `ccs-plan-and-implement` require triaging suggestions and review findings with evidence and link to the new skill.

### Fixed

- Independent adversarial review (13 findings, all applied before release):
  - The existing baseline rule "ask instead of guessing" contradicted the new "ask when it matters" rule; ambiguity that is cheap to reverse is now resolved by stating the assumption.
  - The baseline "analyse, do not just agree" rule is scoped to factual and technical claims; the user decides priorities and scope once informed.
  - Second-model briefs must respect data classification from `ccs-ai-assisted-development`.
  - Added a rule, a rationalization and a checklist item against manufacturing disagreement to look independent.
  - Non-negotiables now point to the correct baseline section and say exactly how to handle them; a concern is stated once and the accepted risk recorded.
  - Narrowed the Deep-level trigger, added a Refuted confidence label, made the worked example and the float and fencing examples self-consistent and reproducible, put the reviewer agent's verdict first, and noted that subagents cannot ask the user directly (`AskUserQuestion` is not available to subagents in Claude Code).

## [1.3.0] - 2026-12-11

### Added

- `ccs-concurrency-parallelism`: choosing concurrency models; data races vs race conditions; check-then-act and TOCTOU; locks, lock ordering, deadlock, livelock and starvation; memory visibility and safe publication; pool sizing; bounded queues and backpressure; cancellation and structured concurrency; idempotent retries; distributed concurrency with leases and fencing tokens; goroutine, thread, timer and CPU leaks; race detectors and concurrency testing. Runnable examples verified: a Python lost-update demonstration, a Go data race flagged by `go test -race` with two fixes, and a bounded Go worker pool that passed 20 repeated race-detector runs with a goroutine leak check.
- `ccs-edge-cases`: an edge-case catalogue for inputs, numbers, money, Unicode text, dates and DST, identifiers, files, networks, concurrency, resource exhaustion, distributed systems, security inputs and localisation, with property-based, fuzz and mutation testing guidance. Its runnable Hypothesis tests (20 passing, plus a 20,000-example idempotence run) catch all six injected mutations.

### Changed

- `ccs-test-driven-development`, `ccs-code-review` and `ccs-profiling` link to the new skills.
- Both text checkers now flag a byte order mark (U+FEFF) inside text; a BOM at the very start of a file is still allowed.

### Fixed

- Independent fact-check of the two new skills (12 findings, all applied and re-verified by running the code):
  - Data races in Go are not undefined behaviour as in C and C++; outcomes are limited, but races on multi-word values can corrupt memory.
  - `functools.cache` can call the wrapped function more than once on concurrent first calls, so it is no longer listed as a once primitive.
  - The reference `normalise_username` removed invisible characters after NFC, so a zero-width character between a letter and its accent produced a decomposed, non-idempotent key. Invisible characters are now removed first, NFC is applied after case folding, and a regression test was added.
  - The fencing-token SQL used `<` and rejected the current lease holder's second write; it now uses `<=` (verified on PostgreSQL 16).
  - .NET `ToUpperInvariant` and `OrdinalIgnoreCase` do not fold "\u00df" to "SS"; the skill now points to full Unicode case folding.
  - Tokio `JoinSet` aborts tasks on drop without waiting, `errgroup` cancels only with `WithContext`, and `StructuredTaskScope` is preview until JDK 28.
  - Kubernetes `concurrencyPolicy: Forbid` can occasionally create two Jobs, so jobs must still be idempotent.
  - Sanitizer flags corrected (`-Zsanitizer=thread` for Rust nightly; Go `-race` builds on ThreadSanitizer) and Helgrind and DRD capabilities separated.
  - CSV formula-injection triggers now include tab and carriage return; leap-second smearing is described as platform specific; the Go race test command now uses `-short`.
- A literal invisible byte order mark inside the BOM example of `ccs-systematic-debugging` and a literal zero-width space in an edge-case test were replaced with visible escape sequences. The repository is now entirely ASCII.

## [1.2.0] - 2026-12-11

### Added

- `ccs-context-memory-management`: context budgeting for agent sessions; instruction and memory file hierarchies for Claude Code (CLAUDE.md, CLAUDE.local.md, `.claude/rules`, imports, auto memory), Codex (AGENTS.md, AGENTS.override.md, `project_doc_max_bytes`) and Gemini CLI (GEMINI.md, `/memory`, `context.fileName`); session lifecycle with compaction and handoffs; subagent context isolation; and memory design for LLM products (token-budgeted context assembly, rolling summaries, validated long-term memory, per-user retrieval, deletion and retention). Includes templates and reference code tested with a 2,000-case budget property test.

### Changed

- `ccs-ai-assisted-development` and `ccs-genai-engineering` point to the new skill for detailed context and memory guidance.
- `ccs-ai-assisted-development` adds grounding rules (verify every API, flag, path and version; never invent identifiers; cite evidence; show real output) and checkpointing rules.
- `ccs-git-workflow` adds checkpoint commit guidance.
- `docs/VERIFICATION.md` documents the automated gates, executed examples and independent review rounds.

### Fixed

- Independent fact-check against official documentation (16 findings, all applied): Gemini CLI `/memory add` removed in current releases (`/memory reload` alias `refresh`); scalene `run`/`view` subcommands; `memray run --native` for native frames; dotnet-trace `dotnet-sampled-thread-time,dotnet-common` profile and `dotnet-counters --counters`; trace correlation for structlog, slog and .NET logging; OpenTelemetry `exception.*` attribute names; Claude Code auto memory limit (200 lines or 25KB), `CLAUDE.local.md` must be git-ignored manually, direct `AGENTS.md` support and `/context all`; Gemini CLI just-in-time context loading; Clinic.js and kafka-lag-exporter maintenance status.

## [1.1.0] - 2026-12-11

### Added

- `ccs-code-comments-and-style`: commenting standard, doc comments, task markers, message wording, and an absolute ban on em dashes, en dashes, emojis, arrows, smart quotes and invisible characters anywhere in a codebase, with `check_text_style.py` for pre-commit and CI.
- `ccs-logging`: structured logging, levels, wording, redaction, correlation, audit and security events, retention, and logger setup for Python, Go, Node.js, Java, .NET and Rust.
- `ccs-monitoring-alerting`: monitoring per component type, SLO burn-rate alerts, a starter alert catalog with example rules, synthetics, dashboards and on-call hygiene.
- `ccs-profiling`: CPU and memory profiling methodology, leak hunting, runtime and container memory settings, continuous profiling, memory-efficient coding, and commands per language.
- `ccs-ai-assisted-development`: responsible LLM usage, agent security, context and memory efficiency, subagent orchestration patterns, and token and cost discipline.
- Claude Code subagents in `agents/`: code reviewer, security reviewer, test engineer and performance investigator. Installers deploy them.

### Changed

- The validator now checks every text file in the repository (not only Markdown and JSON) for banned characters, including smart quotes and invisible characters.
- Baseline standards state the text style rules as absolute and point to the logging, monitoring and profiling skills.

### Fixed

- Two Python scripts contained literal en and em dash characters in their source; they now use ASCII escape sequences.
- Independent reviewer agents audited the language, data and operations skills; 60 findings were applied, including: a C# record example that did not compile, a PowerShell catch block using the wrong `$_`, BigQuery and Dataform incremental examples that conflicted with `requirePartitionFilter` and could duplicate rows on MERGE, Snowflake `INSERT OVERWRITE` semantics (it truncates the table), SCD2 handling in the star schema that dropped history, burn-rate alert maths and windows, Kubernetes pod vs container security context fields, a non-existent Kafka lag metric, deprecated dbt test syntax and snapshot configs, Rust SIGTERM handling, and several API and runtime version details.

## [1.0.0] - 2026-12-11

### Added

- 28 engineering standard skills: engineering baseline, planning, TDD, debugging, code review, refactoring, documentation, git workflow, secure coding, security testing, IT standards and compliance, quality assurance, system design with Tier 1 to Tier 3 criticality, microservices, API design, database design with a worked normalised schema, analytical data modelling (star schemas, SCDs, Data Vault), messaging and queues, naming conventions, project structure, metadata management, cloud architecture, observability, performance, CI/CD, containers and Kubernetes, GenAI engineering and data engineering.
- 26 language and stack skills: Python, JavaScript/TypeScript, React, HTML/CSS, Java, Kotlin, C#, Go, Rust, C, C++, PHP, Ruby, Swift, Dart/Flutter, Scala, Elixir, R, SQL, BigQuery and Dataform, Snowflake, ClickHouse, dbt, Bash, PowerShell and Terraform.
- Distribution for Claude Code (plugin and marketplace), OpenAI Codex (`.agents/skills` and `AGENTS.md`) and Gemini CLI (extension and `.agents/skills`).
- Installers for macOS, Linux (`install.sh`) and Windows (`install.ps1`).
- Worked reference material: normalised PostgreSQL application schema (tested against PostgreSQL 16 for constraints and row-level security), star schema mart built from it, BigQuery patterns, HTTP API cookbook, documentation templates, IT control matrix, vulnerability patterns, data protection guide, and idiomatic examples for Python, Go, TypeScript, Java, C#, Kotlin, Rust, C++, PHP, Ruby and Swift.
- Validation and statistics scripts, CI workflow, generated dashboard and README images.
