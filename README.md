# Corporate Coding Skills

Production-grade engineering standards packaged as **Agent Skills** for **Claude Code**, **OpenAI Codex** and **Gemini CLI**. One library covers the full software lifecycle (planning, testing, debugging, review, security, compliance, architecture, delivery and operations), business documents (decks, Word, Excel and charts) and 29 languages and data platforms. It turns a coding agent into an engineer that follows your organisation's rules by default.

![Skills](https://img.shields.io/badge/skills-75-257de0) ![Agents](https://img.shields.io/badge/agents-Claude%20Code%20%7C%20Codex%20%7C%20Gemini%20CLI-257de0) ![Format](https://img.shields.io/badge/format-Agent%20Skills%20(SKILL.md)-257de0) ![License](https://img.shields.io/badge/license-MIT-257de0)

![Library overview: stat tiles, skills by category and most detailed skills](docs/assets/overview.png)

<!-- stats:start -->
| Skills | Language and stack skills | Engineering standard skills | Words of guidance | Code examples | Checklist items | Excuses with rebuttals |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 75 | 29 | 46 | 151,774 | 348 | 552 | 317 |

| Context cost (estimated tokens) | Every turn: skill listing | Every turn: AGENTS.md baseline | Per invoked skill: average | Per invoked skill: largest |
| --- | ---: | ---: | ---: | ---: |
| Measured by `scripts/build_stats.py` | 2,906 | 1,045 | 2,359 | 2,977 |
<!-- stats:end -->

The numbers above and the images are generated from the skill files by `scripts/build_stats.py`, so they always match the content.

## Contents

- [Why this exists](#why-this-exists)
- [Key insights](#key-insights)
- [Quick start](#quick-start)
- [Skill catalog](#skill-catalog)
- [How it works](#how-it-works)
- [Anatomy of a skill](#anatomy-of-a-skill)
- [Customise it for your organisation](#customise-it-for-your-organisation)
- [Repository layout](#repository-layout)
- [Quality gates](#quality-gates)
- [Standards and sources](#standards-and-sources)
- [Contributing](#contributing)

## Why this exists

Coding agents are fast, but without guidance they default to generic habits: they skip tests, swallow errors, over-engineer, invent APIs, ignore security, and follow a different style in every session. Teams then spend review time correcting the same mistakes.

This library fixes that by giving every agent the same playbook, written the way senior engineers actually work:

- **One source of truth, three agents.** The same `SKILL.md` files work in Claude Code, Codex and Gemini CLI through the open Agent Skills format.
- **Token budgets, enforced.** Agents see only each skill's name and description until a task needs it. Descriptions are capped at 250 characters each and 14,000 in total (about 10,000 today) so the always-loaded skill listing stays small. Claude Code sizes that listing at 1% of the context window and drops the least-used skills' descriptions when it overflows, so on small context windows also consider `skillListingBudgetFraction` or `name-only` overrides for skills you rarely use; each skill body is capped at 12,000 characters, and the always-on baseline at 5,000. The measured cost is in the statistics below.
- **Built to be followed, not admired.** Every skill has a workflow, concrete rules, good and bad code, a verification checklist, and a table of common excuses with rebuttals.
- **Generic and adoptable.** No company names or proprietary tools. Fork it, set your own baseline in one file, and roll it out.

## Key insights

- **Covers the whole lifecycle, not just syntax.** 46 of the 75 skills are cross-language standards: planning, critical analysis, subagent-driven development, token efficiency, TDD, debugging, code review, PR review and review feedback, refactoring, documentation, git, API design, normalised application schemas, analytical data modelling, system design with Tier 1 to Tier 3 service criticality, microservices, messaging, metadata, observability, performance, CI/CD, containers, cloud, GenAI, data engineering, and professional decks, documents, workbooks and charts.
- **Security and compliance are first-class.** Secure coding (OWASP Top 10, API Top 10, LLM risks, GDPR/DPDP/CCPA/HIPAA data handling), security testing and DevSecOps, and an IT standards skill. That skill maps the work to ISO/IEC 27001, NIST SSDF, NIST CSF, OWASP ASVS, SOC 2, PCI DSS, SLSA, CIS, ISO/IEC 25010, ISO/IEC 29119, WCAG 2.2, ITIL 4 and DORA metrics, and lists the evidence engineers must leave for audits.
- **Every popular language and data platform.** Python, JavaScript/TypeScript, Java, Kotlin, C#, Go, Rust, C, C++, PHP, Ruby, Swift, Dart/Flutter, Scala, Elixir, R, Rattle with AnTT proofs, Blood, React, HTML/CSS, SQL, BigQuery and Dataform, Snowflake, ClickHouse, dbt, Bash, PowerShell and Terraform/OpenTofu.
- **A professional codebase by default.** No em dashes, en dashes or emojis anywhere (code, comments, logs, UI text, docs, commits), enforced by a checker that ships with the library and runs in this repository's own CI.
- **Ready-made subagents.** The Claude Code plugin includes an implementer, a cheap read-only explorer, a code reviewer, a security reviewer, a test engineer, a performance investigator and an adversarial critical reviewer, each with a model and turn limit, so writing and reviewing are done by separate agents.
- **Every skill ends with a verification checklist.** 100% of skills define a done checklist, so agents verify their work instead of claiming success.
- **Anti-rationalization tables.** Over 200 common excuses ("it is just a script", "we will add tests later") are paired with the reason they fail, which keeps agents from talking themselves out of the rules.

## Quick start

### Claude Code

Install as a plugin from this repository's marketplace:

```text
/plugin marketplace add SupratickDey/corporate-coding-skills
/plugin install corporate-coding-skills@corporate-coding-skills
```

Or copy the skills into your user or project folder:

```bash
git clone https://github.com/SupratickDey/corporate-coding-skills.git
cd corporate-coding-skills
./install.sh --claude                       # ~/.claude/skills and ~/.claude/agents
./install.sh --project ~/src/my-service     # my-service/.claude/skills and .agents/skills
```

### OpenAI Codex

Codex reads skills from `~/.agents/skills` (user) and `.agents/skills` (repository):

```bash
./install.sh --codex                        # ~/.agents/skills
./install.sh --project ~/src/my-service     # also writes AGENTS.md if missing
```

Mention a skill explicitly with `$ccs-python`, or let Codex pick skills from their descriptions.

### Gemini CLI

Install as an extension (skills plus the baseline context file):

```bash
gemini extensions install https://github.com/SupratickDey/corporate-coding-skills
```

Or use the shared skills folder, which Gemini CLI also reads:

```bash
./install.sh --gemini                       # ~/.agents/skills
```

Then run `/skills list` to confirm.

### Windows

```powershell
./install.ps1 -Target Claude,Codex
./install.ps1 -ProjectPath C:\src\my-service -WhatIf
```

### Installer options

| Option | Effect |
| --- | --- |
| `--claude`, `--codex`, `--gemini`, `--all` | Choose user-level targets (default: all) |
| `--project DIR` | Install into a repository and create `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` when absent |
| `--link` | Symlink instead of copy, so `git pull` updates every agent |
| `--only ccs-python,ccs-go` | Install a subset |
| `--uninstall` | Remove installed `ccs-*` skills and agents |
| `--dry-run` | Show what would change |

## Skill catalog

![Skill catalog grouped by category with word, example and checklist counts](docs/assets/catalog.png)

### Engineering workflow

| Skill | Use it for |
| --- | --- |
| `ccs-engineering-standards` | Baseline rules for every task: scope, verification, definition of done, naming, errors, config, writing style, routing to other skills |
| `ccs-plan-and-implement` | Spec, plan with verification per step, vertical slices, handoffs |
| `ccs-test-driven-development` | Red, green, refactor; test pyramid; doubles; flaky test policy; coverage |
| `ccs-systematic-debugging` | Reproduce, evidence, one hypothesis at a time, bisect, root cause, prevention |
| `ccs-code-review` | Review order, severity labels, checklists, comment etiquette, reviewing AI-written code |
| `ccs-pr-review` | PR and MR review workflow: fetching into the current checkout, merge-base diffs, one batched review with inline comments, verdicts, re-review after pushes, merge readiness, special PR types |
| `ccs-review-feedback` | Responding to review comments as the author: verify before implementing, YAGNI checks, evidence-based pushback, thread replies, no performative agreement |
| `ccs-refactoring` | Smells and refactorings, characterization tests, strangler fig, branch by abstraction |
| `ccs-documentation` | README, ADR, runbook and postmortem templates, docstring formats per language |
| `ccs-git-workflow` | Trunk-based branching, Conventional Commits, PR template, SemVer, recovery recipes |
| `ccs-code-comments-and-style` | When and how to comment, doc comments, TODO format, absolute ban on em dashes and emojis, message wording, a text style checker for pre-commit and CI |
| `ccs-ai-assisted-development` | Responsible LLM usage, agent security, context and memory efficiency, subagent orchestration patterns, token and cost discipline |
| `ccs-context-memory-management` | Context budgeting, CLAUDE.md, AGENTS.md and GEMINI.md hierarchies, compaction, plan and handoff files, subagent isolation, and memory design for LLM products |
| `ccs-critical-analysis` | Detailed analysis before acting: claim ledgers, real alternatives, pre-mortems, verifying every LLM suggestion, resisting sycophancy, when and how to ask the user or consult a second model |
| `ccs-subagent-driven-development` | Running plans through subagents in one checkout: scratchpad, ledger, shared constraints file, status-block reports, `ledger-status.sh`, roles with model and turn limits, review loop, safe parallel work, resuming |
| `ccs-token-efficiency` | Token-efficient agent work: `run-quiet.sh` output filtering that keeps failures, structure-first reading, symbol navigation, no re-reads, blast-radius review, adoption checks for code-intelligence tools |

### Security, quality and compliance

| Skill | Use it for |
| --- | --- |
| `ccs-secure-coding` | Threat modelling, input and output handling, authn and authz, crypto, secrets, SSRF, supply chain, privacy law, LLM risks |
| `ccs-security-testing` | SAST, SCA, secrets, IaC, container, DAST, fuzzing, security tests, triage SLAs, pentests |
| `ccs-it-standards-compliance` | ISO 27001, NIST SSDF and CSF, ASVS, SOC 2, PCI DSS, HIPAA, SLSA, CIS, ISO 25010, WCAG, ITIL, DORA, audit evidence |
| `ccs-quality-assurance` | Test strategy, E2E, contract, load, chaos, accessibility, test data, environments, release readiness |
| `ccs-edge-cases` | Edge catalogue for inputs, numbers, money, Unicode, time and DST, files, networks, resources and distributed systems, with property-based and mutation-tested examples |

### Architecture and design

| Skill | Use it for |
| --- | --- |
| `ccs-system-design` | Tier 1 to Tier 3 criticality with required SLOs, DR and controls; 3-tier architecture; scaling; capacity; design review template |
| `ccs-microservices-design` | Bounded contexts, modular monolith first, data ownership, resilience patterns, sagas, outbox |
| `ccs-api-design` | REST, gRPC, GraphQL, events and webhooks; RFC 9457 errors; pagination; idempotency; versioning |
| `ccs-database-design` | Schema creation workflow, normalisation to BCNF, full worked PostgreSQL schema, constraints, indexing, zero-downtime migrations, multi-tenancy |
| `ccs-messaging-queues` | Kafka, RabbitMQ, Pub/Sub, SQS, Service Bus; delivery semantics, ordering, DLQs, schemas |
| `ccs-naming-conventions` | One naming standard for code, files, repos, DB objects, APIs, events, metrics, cloud resources, Kubernetes |
| `ccs-project-structure` | Repository files, hexagonal layout, reference layouts for every major stack, monorepo vs polyrepo |
| `ccs-metadata-management` | Catalogs, glossary, lineage, data contracts, classification, Backstage service catalog |
| `ccs-cloud-architecture` | Well-Architected pillars across GCP, AWS and Azure; identity; networking; DR; cost |

### Delivery and operations

| Skill | Use it for |
| --- | --- |
| `ccs-observability` | OpenTelemetry instrumentation, RED and USE, SLO design, dashboards, health checks |
| `ccs-logging` | Structured JSON logs, levels, message wording, redaction, correlation, audit and security events, retention, logger setup per language |
| `ccs-monitoring-alerting` | What to monitor per component, SLO burn-rate alerts, a ready alert catalog, synthetics, dashboards, on-call hygiene |
| `ccs-profiling` | CPU and memory profiling per language, leak hunting, GC and container limits, continuous profiling, memory-efficient code |
| `ccs-performance` | Measure first, profilers per language, common bottlenecks, caching rules, load testing, cloud cost |
| `ccs-ci-cd` | Stages and gates, build once and promote, OIDC, SLSA, deployment strategies, change management |
| `ccs-containers-kubernetes` | Secure Dockerfiles, pod security, probes, resources, network policies, GitOps |
| `ccs-concurrency-parallelism` | Race conditions, deadlocks, visibility, pool sizing, backpressure, cancellation, distributed locks with fencing, thread and CPU leaks, race detection (examples verified with `go test -race`) |

### Data and AI

| Skill | Use it for |
| --- | --- |
| `ccs-data-engineering` | Layered pipelines, idempotent incremental loads, contracts, quality tests, orchestration, streaming |
| `ccs-data-modeling` | Kimball star schemas, grain, fact and dimension types, SCD types 0 to 7, Data Vault, OBT, platform physical design, worked mart from the application schema |
| `ccs-genai-engineering` | Prompts as code, structured outputs, RAG, agents and tools, prompt injection defence, evals, cost |
| `ccs-sql` | Formatting, CTEs, NULL semantics, window functions, parameterization, plans, dialect notes |
| `ccs-bigquery-dataform` | Partitioning, clustering, cost control, security, Dataform SQLX, assertions, unit tests, releases |
| `ccs-snowflake` | RBAC, warehouses and resource monitors, pruning, loading, streams and tasks, masking policies |
| `ccs-clickhouse` | MergeTree engines, ORDER BY design, batching, materialized views, TTL, cluster operations |
| `ccs-dbt` | Staging, intermediate and marts; incremental strategies; tests and unit tests; contracts; slim CI |

### Documents and visual communication

Working builders with measured themes, plus checkers that find overflow, missing alt text and formula errors.

![Sample output: two decks in different themes, a report and a workbook, all built by the kits from invented data](docs/assets/document-gallery.png)

| Skill | Use it for |
| --- | --- |
| `ccs-visual-design` | Six original themes with tested contrast and colour-blind separation, colour, type, layout, posters, turning a brand into a theme, render previews |
| `ccs-presentations` | Story, finding titles, editable PowerPoint decks with native charts and tables (`deck_kit.py`), deck checks (`check_deck.py`) |
| `ccs-office-documents` | Word and PDF reports, proposals, letters and resumes with real styles, contents and captions (`doc_kit.py`, `check_document.py`) |
| `ccs-spreadsheets` | Excel models and trackers with named inputs and live formulas (`sheet_kit.py`), recalculation checks (`check_workbook.py`) |
| `ccs-data-visualization` | Choosing a chart, honest axes, labels, dashboards, themed matplotlib charts (`chart_style.py`) |

### Languages and frameworks

| Skill | Use it for |
| --- | --- |
| `ccs-python` | uv, Ruff, strict typing, Pydantic, async, pytest, FastAPI and Django |
| `ccs-javascript-typescript` | Strict tsconfig, ESM, Zod validation, async rules, Node services, Vitest |
| `ccs-react` | Components, hooks, state choices, Next.js App Router, accessibility, Testing Library |
| `ccs-html-css` | Semantic HTML, WCAG 2.2 AA, tokens, layout, modern CSS |
| `ccs-java` | Records, sealed types, virtual threads, Spring Boot, JPA pitfalls, JUnit 5 |
| `ccs-kotlin` | Null safety, coroutines, Flow, Spring and Ktor, Android with Compose |
| `ccs-csharp` | Nullable types, async rules, DI and options, ASP.NET Core, EF Core, xUnit |
| `ccs-go` | Errors, context, errgroup concurrency, slog, HTTP timeouts, table-driven tests |
| `ccs-rust` | Ownership idioms, thiserror and anyhow, unsafe policy, Tokio, clippy, cargo deny |
| `ccs-c` | Memory ownership, bounded buffers, integer safety, CERT and MISRA, sanitizers, fuzzing |
| `ccs-cpp` | RAII, smart pointers, value semantics, expected, concepts, sanitizers |
| `ccs-php` | Strict types, PER style, PHPStan, Laravel and Symfony, security |
| `ccs-ruby` | RuboCop, Rails conventions, ActiveRecord pitfalls, Brakeman, RSpec |
| `ccs-swift` | Swift 6 concurrency, SwiftUI state, Keychain, Swift Testing |
| `ccs-dart-flutter` | Null safety, sealed states, Riverpod or Bloc, widgets, secure storage |
| `ccs-scala` | ADTs, typed errors, Cats Effect or ZIO, Spark best practices |
| `ccs-elixir` | Tagged tuples, OTP supervision, Phoenix contexts, Ecto, Oban |
| `ccs-r` | renv, tidyverse style, reproducible reports, packages, Shiny security |
| `ccs-rattle` | Verified Rust-like code: adoption gate, contracts, proof integrity, axioms, CI gate script (research preview) |
| `ccs-antt` | Specifications and proofs behind Rattle contracts: checked specs, tactics, trust rules |
| `ccs-blood` | Blood code: adoption gate, needs and fails rows, capabilities, ownership, traps and contracts, foreign code, CI (early pre-alpha) |

### Scripting and infrastructure as code

| Skill | Use it for |
| --- | --- |
| `ccs-bash` | Strict mode, quoting, traps, safe file handling, ShellCheck, bats |
| `ccs-powershell` | Advanced functions, ShouldProcess, error handling, SecretManagement, Pester |
| `ccs-terraform` | Module and state layout, pinning, validation, security defaults, plan review, tests |

## How it works

```mermaid
flowchart LR
  repo["corporate-coding-skills<br/>skills/ccs-*/SKILL.md<br/>context/STANDARDS.md"]
  repo -- "plugin marketplace or ~/.claude/skills" --> claude["Claude Code"]
  repo -- "~/.agents/skills or .agents/skills plus AGENTS.md" --> codex["OpenAI Codex"]
  repo -- "gemini extension or ~/.agents/skills" --> gemini["Gemini CLI"]
  claude --> task["Agent loads only the skills a task needs"]
  codex --> task
  gemini --> task
```

1. **Always-on baseline.** `context/STANDARDS.md` is a short set of non-negotiables plus a skill map. It ships as `AGENTS.md` for Codex and other agents, is imported by `CLAUDE.md`, and is the Gemini extension's context file.
2. **On-demand skills.** Agents read each skill's `name` and `description` at startup and load the full `SKILL.md` only when the task matches. Deep material sits in `references/` and is read only when needed.
3. **Routing.** `ccs-engineering-standards` and the baseline map tasks to skills, so a Go API change that adds a BigQuery table pulls in `ccs-go`, `ccs-api-design`, `ccs-bigquery-dataform` and `ccs-test-driven-development` together.

## Anatomy of a skill

Every skill follows the same structure, inspired by the most widely used open skill libraries:

| Section | Purpose |
| --- | --- |
| Frontmatter `name` and `description` | Trigger: what the skill covers and when to load it, front-loaded with keywords |
| When to use | Situations that should activate the skill |
| Workflow or rules | The process and the MUST rules, with tables for quick lookup |
| Examples | Good and bad code, configuration and templates |
| Common rationalizations | Excuses an agent or engineer might use, each paired with why it fails |
| Verification checklist | What must be true before the work is called done |
| `references/` | Deeper patterns, templates and control matrices loaded on demand |

## Customise it for your organisation

1. **Fork** this repository (keep it private if you add internal details).
2. **Edit `context/STANDARDS.md`** with your primary stack, approved tools, ticket key format (replace `PROJ-123`), data classification and anything every task must respect.
3. **Adjust skills** where your conventions differ (for example JSON field casing in `ccs-api-design`, tier SLOs in `ccs-system-design`, vulnerability SLAs in `ccs-security-testing`).
4. **Add organisation skills** under `skills/` for internal platforms (deployment tooling, internal libraries, domain rules). Use the existing skills as templates and keep the `ccs-` prefix or choose your own.
5. **Run the gates** (`python3 scripts/validate_skills.py`, `python3 scripts/build_stats.py`) and roll out with `install.sh --project` or the plugin and extension installs.

To rename the prefix, replace `ccs-` across `skills/`, `context/` and `README.md`, rename the directories, and run the validator.

## Repository layout

```
.claude-plugin/
  plugin.json             Claude Code plugin manifest
  marketplace.json        Claude Code marketplace (this repo is installable directly)
gemini-extension.json     Gemini CLI extension manifest (skills/ plus context file)
context/STANDARDS.md      Always-on baseline, shipped as AGENTS.md and Gemini context
skills/ccs-*/             75 skills: SKILL.md plus optional references/, scripts/ and assets/
templates/                CLAUDE.md and GEMINI.md templates for projects
install.sh, install.ps1   Installers for macOS, Linux and Windows
scripts/
  validate_skills.py      Format and style gate (runs in CI)
  build_stats.py          Statistics, dashboard and README images
docs/
  stats.json              Generated statistics
  dashboard.html          Generated dashboard with full data table
  assets/                 README screenshots
agents/                   Claude Code subagents: implementer, explorer, code, security and critical reviewers, test engineer, performance investigator
AGENTS.md, CLAUDE.md      Instructions for agents working on this repository
```

## Quality gates

Every pull request runs `.github/workflows/validate.yml`:

- `scripts/validate_skills.py`: frontmatter, names that match directories, description length, `SKILL.md` under 500 lines, references that exist, cross-references to real skills, manifest versions in sync, and no em dashes, en dashes, emojis, arrows, smart quotes or invisible characters in any text file of the repository.
- `claude plugin validate .` for the Claude Code plugin and marketplace manifests.
- ShellCheck on `install.sh` and PSScriptAnalyzer on `install.ps1`.
- `scripts/build_stats.py --no-png` to confirm statistics regenerate.

How every release is checked, including executed examples and independent reviews, is documented in [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Standards and sources

The skills distil public standards and the practices of widely used open skill libraries. Full list with links: [docs/REFERENCES.md](docs/REFERENCES.md).

- **Skill design**: Anthropic Agent Skills, obra/superpowers, Andrej Karpathy-inspired coding guidelines, addyosmani/agent-skills, mattpocock/skills, trailofbits/skills.
- **Language style**: PEP 8, Effective Go, Google style guides, Uber Go style guide, Rust API Guidelines, C++ Core Guidelines, SEI CERT C, Effective Java, Kotlin and Swift API design guidelines, PHP-FIG, Ruby and Rails style guides, Effective Dart, tidyverse style guide.
- **Security and compliance**: OWASP Top 10, API Security Top 10, Top 10 for LLM Applications, ASVS, SAMM, NIST SP 800-218 (SSDF), NIST CSF 2.0, ISO/IEC 27001 and 27002, SOC 2, PCI DSS 4.0.1, SLSA, CIS Benchmarks, GDPR, DPDP Act 2023, CCPA, HIPAA.
- **Engineering practice**: Conventional Commits, Semantic Versioning, Keep a Changelog, RFC 9457, Google AIP, CloudEvents, OpenTelemetry, Google SRE, the AWS, Google Cloud and Azure Well-Architected frameworks, Twelve-Factor App, ISO/IEC 25010, ISO/IEC/IEEE 29119, WCAG 2.2, ITIL 4, DORA.

## Releases

Releases are automated. Bump `version` in `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and `gemini-extension.json`, add `.github/release-notes/vX.Y.Z.md` (or a `CHANGELOG.md` section), and merge to `main`. The `release` workflow validates the library, then creates the tag, the release notes and the zip assets with checksums.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). In short: one skill per directory, frontmatter `name` equals the directory name, keep `SKILL.md` under 500 lines and move detail to `references/`, follow the section structure above, and run both scripts before opening a pull request.

## License

[MIT](LICENSE). Use it, fork it, and adapt it to your organisation.

## Maintainer

Maintained by Supratick Dey ([@SupratickDey](https://github.com/SupratickDey)).
