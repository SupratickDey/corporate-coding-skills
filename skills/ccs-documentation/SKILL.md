---
name: ccs-documentation
description: Documentation standard - READMEs, ADRs, runbooks, postmortems, API docs, changelogs. Use when writing or updating documentation.
---

# Documentation

Documentation is part of the product. Code without docs is code only its author can operate, and only until they forget. Templates are in `references/templates.md`.

## When to use

- Creating a new repository, service, library or job.
- Making an architectural decision with trade-offs.
- Adding operational procedures (deploy, rollback, failover, on-call).
- After an incident.
- Adding or changing public functions, APIs, config or environment variables.

## Docs as code

- Docs live in the repository next to the code (`README.md`, `docs/`), in Markdown, reviewed in the same PR as the change they describe.
- Diagrams as code (Mermaid, PlantUML, Structurizr/C4) so they can be diffed and reviewed. Export images only for external audiences.
- A doc change is part of the definition of done when behaviour, interfaces, config or operations change.
- Broken links and spelling checked in CI where practical (markdownlint, lychee, Vale).
- Mark generated docs (API reference, config tables) as generated and rebuild them in CI, failing on a diff, so they cannot drift.
- Organise by reader need: tutorials (learn), how-to guides (do), reference (look up), explanation (understand). Do not mix them in one page.

## Writing style

- Lead with the answer or the action. Put background later.
- Short sentences, active voice, present tense, second person for instructions ("Run `make test`").
- Concrete over vague: commands, versions, numbers, file paths.
- No em dashes (use hyphens, commas or separate sentences), no arrow characters, no emojis.
- Bullet points for lists, numbered lists for sequences, tables for comparisons, fenced code blocks with language tags for anything copyable.
- Define acronyms on first use. Keep a glossary for domain terms in larger systems.
- Write for the reader who is new, tired and in a hurry (often the on-call engineer at 3 a.m.).

## Required documents per repository

| Document | Purpose | Owner |
| --- | --- | --- |
| `README.md` | What it is, how to run, test, deploy, configure | Team |
| `docs/adr/` | Architecture decisions and their reasoning | Tech lead |
| `docs/runbook.md` | How to operate and recover the service | On-call team |
| `CHANGELOG.md` | User-visible changes per release | Release automation plus reviewers |
| `CONTRIBUTING.md` | How to contribute, branch, test, review | Team |
| API spec (`openapi.yaml`, `.proto`, SDL) | Contract | Service owner |
| `CODEOWNERS` | Review ownership | Team |
| `SECURITY.md` | How to report a vulnerability, supported versions, response times | Security lead |
| `AGENTS.md` | Build, test and lint commands and conventions for coding agents (`CLAUDE.md` or `GEMINI.md` may import it) | Team |

## README

Must answer within the first screen: what is this, who owns it, how do I run it. See the template in `references/templates.md`. Sections:

1. Name and one-paragraph purpose.
2. Status badges (build, coverage, version) if available.
3. Quick start: prerequisites with versions, clone, configure, run, test (copy-pasteable).
4. Configuration: table of environment variables with description, default, required flag, and whether secret.
5. Architecture overview: a short diagram and links to ADRs.
6. Development: common commands (`make lint`, `make test`), project layout.
7. Deployment and environments.
8. Operations: link to runbook, dashboards, SLOs, alerts.
9. Ownership and support contacts.

## Architecture Decision Records (ADRs)

- Write an ADR for decisions that are expensive to reverse: choosing a database, a framework, an architectural pattern, an API style, a cloud service, a security model.
- One decision per ADR, numbered and immutable once accepted (`docs/adr/0007-use-postgres-for-orders.md`). To change a decision, write a new ADR that supersedes the old one.
- Format (MADR 4 style): Status, Date, Decision-makers, Context and Problem Statement, Decision Drivers, Considered Options (with pros and cons), Decision Outcome, Consequences (positive, negative, follow-ups), Confirmation (how compliance is checked, for example a test, a lint rule or a review step).
- Keep it to one or two pages. Link to spikes and benchmarks.
- Review the ADR in a PR before the code that implements it; the merge is the acceptance.

## Runbooks

Every production service has a runbook that lets someone unfamiliar with the code operate it:

- Service overview, owners, escalation path.
- Dependencies (upstream and downstream) and what happens when each fails.
- Dashboards, logs queries, trace search links.
- For each alert: what it means, likely causes, diagnosis steps, mitigation steps, and when to escalate.
- Standard procedures: deploy, rollback, scale, rotate secrets, replay dead letters, backfill data, failover.
- Commands are copy-pasteable and tested. Mark destructive commands clearly and state the expected output and the time they take.
- Rehearse each procedure (game day or staging drill) at least twice a year and date the last review at the top.

## Postmortems (blameless)

Write one for every customer-impacting incident or near miss, within five working days:

- Summary, impact (users, duration, data, money), severity.
- Timeline in UTC from first signal to resolution.
- Root cause and contributing factors (technical and process). Use "5 whys" carefully; look for systemic causes.
- Detection: how we found out, and how we could have found out sooner.
- What went well, what went poorly, where we got lucky.
- Action items: specific, owned, dated, tracked as work items. Prefer prevention and detection over "be more careful".
- Blameless: describe actions and decisions in context; never name and blame individuals.

## Code-level documentation

- Every public module, type, function and method has a doc comment in the language's standard format:

| Language | Format | Tooling |
| --- | --- | --- |
| Python | Google-style or NumPy docstrings | Sphinx, mkdocstrings |
| Go | Doc comments starting with the identifier name | `go doc`, pkg.go.dev |
| TypeScript/JavaScript | TSDoc / JSDoc | TypeDoc |
| Java/Kotlin | Javadoc / KDoc | javadoc, Dokka |
| C# | XML doc comments `///` | DocFX |
| Rust | `///` and `//!` with examples (doc tests) | rustdoc |
| C/C++ | Doxygen | Doxygen |
| PHP | PHPDoc | phpDocumentor |
| Ruby | YARD | YARD |
| Swift | `///` Markdown | DocC |
| Dart | `///` | dart doc |
| Elixir | `@moduledoc`, `@doc` with doctests | ExDoc |
| R | roxygen2 | pkgdown |

- Document: purpose, parameters, return value, errors raised or returned, side effects, thread safety, and an example for non-obvious APIs. Keep examples executable (doc tests, `go test` examples, `cargo test --doc`, `pytest --doctest-modules`).
- HTTP APIs: publish OpenAPI 3.1 or 3.2 (or protobuf/SDL), lint it in CI (Spectral, Redocly), and include error responses and auth in every operation.
- Do not restate the signature. `/** Gets the name. */ getName()` is noise.
- Inline comments explain why: constraints, workarounds (with links), performance or security reasons, non-obvious invariants.

## Changelog

Keep a Changelog format with sections Added, Changed, Deprecated, Removed, Fixed, Security, under version headings with dates. Follow keepachangelog.com 1.1.0. Write entries for users of the software, not as a commit log, and call out breaking changes and required migration steps first. Generate drafts from Conventional Commits, then edit for clarity.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The code is self-documenting." | Code shows what and how. It cannot show why, what was rejected, or how to operate it at 3 a.m. |
| "I will write docs at the end of the project." | The end never comes, and details are forgotten. Document as part of each change. |
| "Nobody reads docs." | Nobody reads bad docs. Short, accurate, task-focused docs get read. |
| "The wiki has it." | Wikis rot away from the code. Keep docs in the repo and review them with the code. |

## Verification checklist

- [ ] README quick start works from a clean checkout (try it).
- [ ] New config and environment variables documented with defaults.
- [ ] ADR written for significant decisions.
- [ ] Runbook updated for new alerts, dependencies or procedures.
- [ ] Public APIs have doc comments; spec updated.
- [ ] Style rules followed: plain language, no em dashes, arrows or emojis (run `check_text_style.py`).
- [ ] No secrets, internal hostnames, real customer data or personal data in examples, screenshots or runbook output.
