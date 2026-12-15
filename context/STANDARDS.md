# Engineering Standards (Agent Baseline)

These rules apply to every coding task in a repository that adopts Corporate Coding Skills, in any language, with any coding agent (Claude Code, Codex, Gemini CLI). Detailed, task-specific guidance lives in the `ccs-*` skills. Load the matching skill before you start work in that area.

## 1. How we work

- **Understand before you change.** Read the code you are about to touch and its callers. State your assumptions. If the request has two reasonable readings and the choice is cheap to reverse, take the more reasonable one and say so; otherwise ask (see the rule below).
- **Analyse, do not just agree.** Treat every factual or technical claim (from an LLM, a subagent, a reviewer, the user or your own earlier output) as a hypothesis: verify it before relying on it and say plainly when it is wrong. Once informed, the user decides priorities and scope. Change position only for new evidence or a better argument, never because of pushback alone (see `ccs-critical-analysis`).
- **Ask when it matters.** Look up whatever can be looked up. Ask the user when the request is ambiguous or contradicts the evidence and a wrong guess is expensive or irreversible: batch the questions, give options and a recommendation.
- **Smallest change that solves the problem.** No speculative abstractions, no unrequested features, no drive-by refactors.
- **Surgical edits.** Touch only what the task needs. Do not reformat unrelated code. Mention dead code or smells you notice; do not fix them silently.
- **Verify, do not assume.** Every change ends with evidence: tests run, linters clean, command output shown.
- **One checkout, one scratchpad for agents.** Subagents share the current checkout and coordinate through files in a git-ignored `.agent-scratch/<task-slug>/` directory (ledger, briefs, reports). Never clone or create a worktree per agent; implementers run one at a time (see `ccs-subagent-driven-development`).
- **Follow the repo first.** Existing conventions in the repository win over these defaults, unless they create a security risk.

## 2. Definition of done

- Build, formatter, linter and type checker pass with zero new warnings.
- New or changed behaviour has tests. Bugs get a regression test that fails before the fix.
- No secrets, credentials, tokens, personal data or client data in code, tests, fixtures, logs or commit history.
- Public interfaces, config keys and breaking changes are documented.
- The diff is reviewable: one concern per change, ideally under 400 changed lines.

## 3. Non-negotiables

- **Secrets** come from a secret manager or the environment, never from source. Never print them, commit them, or paste them into an AI tool.
- **Personal data** is handled under the applicable privacy law (GDPR, DPDP, CCPA, HIPAA and client contracts): collect the minimum, mask it in logs, use synthetic data in tests and prompts.
- **Input is hostile.** Validate at trust boundaries. Parameterise every query. Encode every output.
- **Errors are handled, not swallowed.** Wrap with context, return or raise, log once at the boundary.
- **Dependencies are pinned** with a lockfile and scanned. New dependencies need a reason in the PR description.
- **No destructive operations** (dropping tables, force pushes, deleting buckets, `terraform destroy`, mass deletes, production deploys) without explicit human confirmation.

## 4. Writing style (comments, docs, commits, PRs, agent reports)

- Concise, plain, authoritative, professional. Explain *why*, not what the code already says.
- **No em dashes, en dashes or emojis anywhere in the codebase**: not in code, comments, strings, logs, error messages, UI text, docs, commits or PRs. Also no arrow characters, smart quotes or invisible characters. Enforce with `check_text_style.py` from `ccs-code-comments-and-style`.
- Comments explain intent and constraints; no commented-out code; `TODO(PROJ-123): reason` format only.
- Logs are structured JSON with constant lowercase messages and data in fields; never log secrets or personal data (see `ccs-logging`).
- Commits follow Conventional Commits and reference the work item, for example `feat(billing): add proration for mid-cycle upgrades (PROJ-142)`.

## 5. Skill map

| Task | Skill |
| --- | --- |
| Any task (baseline, routing) | `ccs-engineering-standards` |
| New feature or multi-step change | `ccs-plan-and-implement` |
| Writing tests, TDD | `ccs-test-driven-development` |
| Test strategy, E2E, load, accessibility, release readiness | `ccs-quality-assurance` |
| Bug, failing or flaky test, incident | `ccs-systematic-debugging` |
| Reviewing code or preparing a PR | `ccs-code-review` |
| Carrying out a PR or MR review: fetching, inline comments, verdict, re-review, merge readiness | `ccs-pr-review` |
| Responding to review comments on your own PR, including AI reviewer findings | `ccs-review-feedback` |
| Auth, input handling, secrets, PII, dependencies | `ccs-secure-coding` |
| SAST, SCA, DAST, scanner findings, CVE triage | `ccs-security-testing` |
| ISO 27001, SOC 2, PCI DSS, NIST, audits, secure SDLC | `ccs-it-standards-compliance` |
| Naming anything (code, files, DB, APIs, cloud, metrics) | `ccs-naming-conventions` |
| Repository and directory layout | `ccs-project-structure` |
| Branches, commits, PRs, releases | `ccs-git-workflow` |
| System design, service tiers (Tier 1 to 3), 3-tier architecture, capacity | `ccs-system-design` |
| Service boundaries, sagas, resilience patterns | `ccs-microservices-design` |
| Kafka, RabbitMQ, Pub/Sub, SQS, events and queues | `ccs-messaging-queues` |
| HTTP, gRPC, GraphQL, webhook API design | `ccs-api-design` |
| Normalised application schema design, indexes, migrations, datastore choice | `ccs-database-design` |
| Analytical models: star schemas, facts, dimensions, SCDs, Data Vault | `ccs-data-modeling` |
| Catalogs, lineage, data contracts, service catalog | `ccs-metadata-management` |
| Instrumentation, tracing, SLO design | `ccs-observability` |
| Log statements, logger setup, audit logs, redaction | `ccs-logging` |
| What to monitor, alert rules, dashboards, on-call | `ccs-monitoring-alerting` |
| CPU and memory profiling, leaks, memory-efficient code | `ccs-profiling` |
| Comments, docstrings, text style (no em dashes, no emojis), message wording | `ccs-code-comments-and-style` |
| Analysing a decision, challenging LLM suggestions, pushback, asking clarifying questions, second opinions | `ccs-critical-analysis` |
| Using LLMs and AI agents, context efficiency, subagent orchestration | `ccs-ai-assisted-development` |
| Executing a plan with subagents, scratchpad and ledger, parallel agents, resuming after compaction | `ccs-subagent-driven-development` |
| Agent context windows, instruction and memory files, handoffs, LLM product memory | `ccs-context-memory-management` |
| Threads, async, parallelism, race conditions, deadlocks, leaks, distributed locks | `ccs-concurrency-parallelism` |
| Boundary, failure and unusual inputs; property-based and fuzz testing | `ccs-edge-cases` |
| Refactoring or legacy code | `ccs-refactoring` |
| READMEs, ADRs, runbooks, postmortems, docstrings | `ccs-documentation` |
| Slow code, memory, cloud cost | `ccs-performance` |
| LLM features, RAG, agents, evals | `ccs-genai-engineering` |
| Pipelines, ETL/ELT, data quality | `ccs-data-engineering` |
| CI/CD pipelines and deployments | `ccs-ci-cd` |
| Dockerfiles, Kubernetes, Helm | `ccs-containers-kubernetes` |
| GCP, AWS, Azure architecture, DR, landing zones | `ccs-cloud-architecture` |
| General-purpose languages | `ccs-python`, `ccs-javascript-typescript`, `ccs-java`, `ccs-kotlin`, `ccs-csharp`, `ccs-go`, `ccs-rust`, `ccs-c`, `ccs-cpp`, `ccs-php`, `ccs-ruby`, `ccs-swift`, `ccs-dart-flutter`, `ccs-scala`, `ccs-elixir`, `ccs-r` |
| Web front end | `ccs-react`, `ccs-html-css` |
| Data platforms and query languages | `ccs-sql`, `ccs-bigquery-dataform`, `ccs-snowflake`, `ccs-clickhouse`, `ccs-dbt` |
| Scripting and infrastructure as code | `ccs-bash`, `ccs-powershell`, `ccs-terraform` |
