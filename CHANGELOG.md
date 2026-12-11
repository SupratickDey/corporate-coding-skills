# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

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
