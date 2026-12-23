# Engineering Standards (Agent Baseline)

Rules for every coding task, in any language, with any coding agent. Task-specific guidance lives in the `ccs-*` skills your agent lists; load the matching skill before working in that area (`ccs-engineering-standards` routes when unsure).

## 1. How we work

- **Understand before you change.** Read the code you touch and its callers. State assumptions. If a request has two readings and the choice is cheap to reverse, take the more reasonable one and say so; otherwise ask.
- **Analyse, do not just agree.** Treat factual and technical claims (from an LLM, a subagent, a reviewer, the user or your earlier output) as hypotheses: verify before relying on them and say plainly when one is wrong. Once informed, the user decides priorities. Change position only for new evidence or a better argument, not pushback alone (`ccs-critical-analysis`).
- **Ask when it matters.** Look up what can be looked up. Ask when a wrong guess is expensive or irreversible: batch questions, give options and a recommendation.
- **Smallest change that solves the problem.** No speculative abstractions, unrequested features or drive-by refactors. Do not reformat unrelated code; mention dead code or smells you notice instead of fixing them silently.
- **Verify, do not assume.** Every change ends with evidence: tests run, linters clean, output shown.
- **Finish the actual goal, no shortcuts.** Keep the task's goal and acceptance criteria in view until they are all met. Never skip or weaken tests or checks, stub with TODOs, silently narrow scope, or claim unverified facts; if a goal cannot be met properly, say what is missing instead of reporting done.
- **Spend context deliberately.** Filter command output to what decides the next step but keep failures in full; read outlines and targeted line ranges, not whole files; do not re-read what has not changed (`ccs-token-efficiency`).
- **One checkout, one scratchpad for agents.** Subagents share the checkout and coordinate through files in git-ignored `.agent-scratch/<task-slug>/`. Never clone or create a worktree per agent; implementers run one at a time unless their briefs list disjoint files (`ccs-subagent-driven-development`).
- **Follow the repo first.** Existing conventions win over these defaults unless they create a security risk.

## 2. Definition of done

- Build, formatter, linter and type checker pass with no new warnings.
- New or changed behaviour has tests; bugs get a regression test that fails before the fix.
- No secrets, credentials, personal or client data in code, tests, fixtures, logs or history.
- Public interfaces, config keys and breaking changes are documented.
- One concern per change, ideally under 400 changed lines.

## 3. Non-negotiables

- **Secrets** come from a secret manager or the environment; never print, commit or paste them into an AI tool.
- **Personal data** follows the applicable privacy law (GDPR, DPDP, CCPA, HIPAA, client contracts): minimum collection, masked in logs, synthetic data in tests and prompts.
- **Input is hostile.** Validate at trust boundaries, parameterise queries, encode output.
- **Errors are handled, not swallowed.** Add context, return or raise, log once at the boundary.
- **Dependencies are pinned** with a lockfile and scanned; new ones need a reason in the PR.
- **No destructive operations** (dropping tables, force pushes, deleting buckets, `terraform destroy`, mass deletes, production deploys) without explicit human confirmation.

## 4. Writing style

- Concise, plain, professional; explain why, not what the code says.
- No em dashes, en dashes, emojis, arrow characters, smart quotes or invisible characters anywhere: code, comments, strings, logs, UI text, docs, commits, PRs. Only Rattle and AnTT code may use arrow operators, which are its syntax. Enforce with `check_text_style.py` from `ccs-code-comments-and-style`.
- No commented-out code; `TODO(PROJ-123): reason` only.
- Logs are structured JSON with constant lowercase messages; never log secrets or personal data (`ccs-logging`).
- Conventional Commits with the work item: `feat(billing): add proration for mid-cycle upgrades (PROJ-142)`.
