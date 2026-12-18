---
name: ccs-git-workflow
description: Git and PR workflow - trunk-based branches, Conventional Commits, PR sizing, rebasing, releases, tags. Use for branches, commits, PRs or releases.
---

# Git Workflow

A clean history is a debugging tool, an audit trail and a release mechanism. These rules work on GitHub, GitLab, Bitbucket, Azure Repos, Gitea and Forgejo.

## When to use

- Starting work on a task (branch).
- Committing changes (message, granularity).
- Opening, updating or merging a PR.
- Tagging and releasing.
- Recovering from mistakes (wrong branch, bad commit, leaked secret).

## Branching model: trunk-based

- `main` is always releasable and protected: no direct pushes, required reviews, required green CI, linear history.
- Work happens on short-lived branches (merged within 1 to 3 days). Long-lived feature branches are banned; use feature flags to merge incomplete work safely.
- Release branches (`release/1.4`) only for products that must patch old versions. Otherwise release from tags on `main`.

### Branch naming

`<type>/<ticket>-<short-description>` in lowercase kebab-case:

```
feat/PROJ-142-mid-cycle-proration
fix/PROJ-317-null-currency-crash
chore/PROJ-90-bump-runtime-patch
docs/update-runbook-payments
hotfix/PROJ-401-token-expiry
```

Types match Conventional Commit types.

## Commits

### Conventional Commits

```
<type>(<scope>): <summary in imperative mood, lowercase, no trailing period>

<body: what and why, wrapped at 72 chars. Not how; the diff shows how.>

<footer: refs, breaking changes, co-authors>
```

| Type | Use for | Version bump |
| --- | --- | --- |
| `feat` | New user-facing capability | minor |
| `fix` | Bug fix | patch |
| `perf` | Performance improvement without behaviour change | patch (tool default; the spec defines only `feat`, `fix` and breaking changes) |
| `refactor` | Code change that neither fixes a bug nor adds a feature | none |
| `test` | Adding or fixing tests | none |
| `docs` | Documentation only | none |
| `build` | Build system, dependencies | none |
| `ci` | CI configuration | none |
| `chore` | Maintenance not affecting src or tests | none |
| `revert` | Reverting a previous commit | depends |

Breaking changes: add `!` before the colon and a `BREAKING CHANGE:` footer that states the required migration (uppercase; `BREAKING-CHANGE:` is a synonym). The spec treats either marker alone as breaking and tools bump major whatever the type, but this standard requires both.

Examples:

```
feat(billing): add proration for mid-cycle plan upgrades

Customers upgrading mid-cycle were charged the full new price.
Proration is now computed per day using the billing anchor date.

Refs: PROJ-142
```

```
fix(auth)!: reject tokens without audience claim

BREAKING CHANGE: clients must request tokens with aud=api://orders.
Refs: PROJ-317
```

Rules:
- Summary under 72 characters, imperative ("add", not "added" or "adds").
- Reference the work item in the footer (`Refs: PROJ-142`) or the summary.
- No em dashes, arrows or emojis in commit messages.
- Never commit with messages like `wip`, `fix`, `changes`, `asdf` on a shared branch. Squash them before review (`git commit --fixup <sha>` then `git rebase --autosquash origin/main` on Git 2.44+, or `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash origin/main` on older Git).
- Do not bypass hooks with `--no-verify` or disable signing to get a commit through; fix the cause.

### Atomic commits

- One logical change per commit; the build and tests pass at every commit (so `git bisect` works).
- Separate refactoring commits from behaviour changes.
- Separate formatting-only commits, and record them in `.git-blame-ignore-revs` (GitHub reads it automatically; locally run `git config blame.ignoreRevsFile .git-blame-ignore-revs`).
- Stage selectively: `git add -p`.

### Checkpoint commits

- Commit whenever a step is verified (tests green), at least every hour of active work, and before any risky operation (large refactor, dependency upgrade, schema change).
- Push work-in-progress branches daily so work is never lost to a machine or session failure. Draft PRs make progress visible.
- Checkpoint commits on a feature branch may be small; squash or tidy them before review if they are noisy.
- Releases and merges happen only from verified, reviewed states, never from an unreviewed checkpoint.

### Never commit

- Secrets, `.env` files, credentials, private keys, tokens.
- Build output, dependencies (`node_modules/`, `vendor/` unless policy says so, `target/`, `dist/`), IDE folders, OS files.
- Large binaries (use Git LFS or artifact storage).
- Personal or client data exports.

Use a pre-commit framework (`pre-commit`, `lefthook`, `husky`) with: formatter, linter, gitleaks, large-file check, trailing whitespace, end-of-file fixer.

## Pull requests

### Size and scope
- Target under 400 changed lines excluding generated files and lockfiles. Split larger work into stacked PRs.
- One concern per PR. Unrelated fixes go in their own PR.

### PR template

```markdown
## What and why
Short description of the change and the problem it solves.

## Work item
PROJ-142

## How to test
Steps or commands a reviewer can run.

## Risk and rollout
- Risk level: low / medium / high
- Feature flag:
- Migration:
- Rollback plan:

## Checklist
- [ ] Tests added or updated, all passing
- [ ] Docs, OpenAPI, CHANGELOG updated if needed
- [ ] No secrets or personal data in the diff
- [ ] Self-reviewed the full diff
```

### Keeping up to date
- Rebase your own branch on `main` (`git fetch origin && git rebase origin/main`) rather than merging `main` into it.
- Force-push your own feature branch only with lease: `git push --force-with-lease --force-if-includes`. Never force-push `main` or a shared branch.
- Enable `git config rerere.enabled true` to reuse conflict resolutions across repeated rebases.

### Merge strategy
- Default: **squash merge** with a Conventional Commit title, so `main` has one commit per PR.
- Use rebase merge when the PR's individual commits are curated and meaningful.
- Delete the branch after merge (enable auto-delete in the repository settings).
- On busy repositories use a merge queue (GitHub merge queue, GitLab merge trains) so each PR is tested against the latest `main` before it lands.

## Versioning and releases

- Semantic Versioning `MAJOR.MINOR.PATCH`. Pre-1.0 means anything can change; publish 1.0.0 once a public contract exists.
- Tags are annotated and signed where possible: `git tag -s v1.4.0 -m "v1.4.0"` (SSH signing works too: `git config gpg.format ssh`). Tags are never moved or reused; protect `v*` with a tag ruleset, and on GitHub enable immutable releases, publishing drafts with all assets attached.
- Automate version bumps and changelogs from commits (release-please, semantic-release, git-cliff, changesets).
- Maintain `CHANGELOG.md` in Keep a Changelog format: Added, Changed, Deprecated, Removed, Fixed, Security.
- Artifacts (images, packages) are built once per tag and promoted across environments, never rebuilt.

## Repository hygiene

- `README.md`, `CODEOWNERS`, `.gitignore`, `.editorconfig`, `LICENSE` (or internal notice), `CONTRIBUTING.md`, PR and issue templates.
- Branch protection or rulesets (GitHub rulesets, GitLab protected branches): required reviews (code owners), stale approvals dismissed on new pushes, required status checks, signed commits where policy requires, no force pushes, no deletion, no bypass for admins. Turn on secret scanning and push protection.
- Dependabot or Renovate for dependency updates, grouped and scheduled.

## Recovery recipes

| Situation | Command |
| --- | --- |
| Amend last local commit message | `git commit --amend` (only if not pushed or branch is yours) |
| Undo last local commit, keep changes | `git reset --soft HEAD~1` |
| Committed on the wrong branch (not pushed) | `git switch -c correct-branch` keeps the commits; then `git switch <wrong-branch>` and `git reset --hard origin/<wrong-branch>` (confirm `git status` is clean first) |
| Revert a merged commit on main | `git revert <sha>`, or `git revert -m 1 <sha>` for a merge commit (never rewrite main history) |
| Recover a lost commit | `git reflog` then `git switch -c rescue <sha>` |
| Find the commit that broke something | `git bisect start; git bisect bad; git bisect good <sha>; git bisect run <test-cmd>` |
| Committed a secret | **Rotate the secret immediately**, then remove from history with `git filter-repo` and coordinate a force push with the repo admin. Rotation is mandatory: assume it is already harvested. |

## Rules for coding agents

- Never commit or push unless the user asked. Never push to `main` directly.
- Never run `git push --force` (without lease), `git reset --hard` on shared branches, `git clean -fdx`, or history rewrites without explicit confirmation.
- Show `git status` and `git diff --stat` before committing; stage named files, not `git add -A`, so scratch files and secrets are never swept in.
- Follow the repository's policy on AI attribution trailers (`Co-authored-by`) and never fabricate another person's sign-off.
- Do not create a clone or `git worktree` per agent or subagent. Agents share the feature branch's checkout; at most one extra worktree per piece of work, created from the current `HEAD` only when the user asks or the main checkout must stay usable during a long run, and removed with `git worktree remove` when the work merges (see `ccs-subagent-driven-development`).
- Keep agent scratch files in the self-ignored `.agent-scratch/` directory; never commit them.
- Write the commit message following this skill; include the work item if known.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "I will squash it later, so messages do not matter." | Reviewers read commits during review. Write real messages. |
| "Merging main into my branch is the same as rebasing." | It creates noisy merge commits and complicates bisect. Rebase your own branches. |
| "The secret was only in a local commit." | Local repos get pushed, backed up and copied. Rotate it. |
| "This long-running branch is almost done." | Integration risk grows every day. Merge behind a flag. |

## Verification checklist

- [ ] Branch name follows `<type>/<ticket>-<desc>`.
- [ ] Each commit is atomic, builds, and has a Conventional Commit message.
- [ ] PR is under 400 lines or split; template filled in.
- [ ] No secrets, build artifacts or personal data in the diff.
- [ ] CI green; required approvals in place before merge.
- [ ] Breaking changes carry both `!` and a `BREAKING CHANGE:` footer with migration steps.
