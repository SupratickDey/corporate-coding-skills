---
name: ccs-code-comments-and-style
description: Professional code commenting and text style standard - when and how to comment, doc comments per language, TODO and FIXME format, no commented-out code, file headers, and the absolute ban on em dashes, en dashes, emojis, arrow characters and smart quotes anywhere in a codebase (source, comments, strings, logs, errors, commits, PRs, docs, config, UI text), with message wording rules and a ready-to-use checker for pre-commit and CI. Use whenever writing or reviewing comments, docstrings, log or error messages, commit messages, PR descriptions, documentation, user-facing text, or when setting up text style enforcement.
---

# Code Comments and Professional Text Style

A codebase is a professional document read by colleagues, auditors, clients and future maintainers. Comments must earn their place, and every piece of text in the repository must look like it was written by a careful engineer. This skill defines both, and ships `scripts/check_text_style.py` to enforce the character rules automatically.

## When to use

- Writing or reviewing any comment, docstring, log message, error message, commit message, PR description, README or UI string.
- Setting up pre-commit hooks or CI checks for a repository.
- Cleaning up a codebase before handover, audit or open-sourcing.

## Part 1: Characters that never appear in a codebase

These rules are absolute. They apply to every file in the repository: source code, comments, string literals, log and error messages, test names and fixtures, configuration, documentation, commit messages, PR titles and descriptions, release notes, and user interface text.

| Banned | Unicode | Use instead |
| --- | --- | --- |
| Em dash | U+2014 | A hyphen with spaces ( - ), a comma, a colon, parentheses, or a new sentence |
| En dash | U+2013 | A hyphen (`2024-2026`, `pages 4-9`) or the word "to" |
| Emojis and pictographs | U+1F300 to U+1FAFF, U+2600 to U+27BF and related | Plain words ("Warning:", "Done", "Note:") |
| Arrow characters | U+2190 to U+21FF and arrow blocks | "to", "then", "returns", "maps to", or ASCII `->` only where a language's syntax requires it |
| Smart quotes | U+2018, U+2019, U+201C, U+201D | Straight quotes `'` and `"` |
| Ellipsis character | U+2026 | Three periods `...` |
| Non-breaking and zero-width spaces | U+00A0, U+200B to U+200D, U+FEFF (except a required BOM) | Normal spaces; remove zero-width characters |
| Check marks and crosses | U+2713, U+2714, U+2717, U+2718 | "Yes"/"No", "Passed"/"Failed", `[x]` in Markdown task lists |
| Decorative bullets and symbols | U+2022, U+2605 and similar inside code or logs | Markdown `-` lists in docs; plain text in code |

Why it matters:
- **Professionalism**: clients, auditors and future maintainers read the code and its history.
- **Tooling**: non-ASCII punctuation breaks grep, diffs, terminals, log pipelines, CSV exports, legacy encodings and some compilers.
- **Security**: invisible and look-alike characters hide malicious changes (homoglyph and bidirectional text attacks, such as Trojan Source).
- **Consistency**: AI-generated text often contains em dashes and emojis; this rule keeps agent output indistinguishable from careful human output.

Legitimate non-ASCII text is allowed where it is data, not decoration: translated UI strings in locale files, people's names, currency symbols in formatted output, and test fixtures for Unicode handling. Store such text in resource files or clearly labelled fixtures, and allow-list those paths in the checker.

### Enforcement

Copy `scripts/check_text_style.py` from this skill into the repository (for example `tools/check_text_style.py`) and wire it in:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: text-style
        name: no em dashes, emojis, arrows or smart quotes
        entry: python3 tools/check_text_style.py
        language: system
        types: [text]
```

```yaml
# CI step (any CI system)
- name: Text style
  run: python3 tools/check_text_style.py $(git ls-files)
```

Commit messages are checked with a `commit-msg` hook:

```yaml
  - repo: local
    hooks:
      - id: commit-message-style
        name: commit message text style
        entry: python3 tools/check_text_style.py
        language: system
        stages: [commit-msg]
```

Allow-list legitimate files with `--allow 'locales/**' --allow 'tests/fixtures/unicode/**'`. Never allow-list source directories wholesale.

## Part 2: Comments

### The rule: comment why, not what

Code tells you what and how. Comments explain what the code cannot: intent, constraints, trade-offs, and context outside the code.

```python
# Bad: restates the code
# Increment the retry count by one
retry_count += 1

# Good: explains a non-obvious constraint
# The payment provider deduplicates on (merchant_id, idempotency_key) for 24 hours,
# so retries within that window must reuse the same key.
idempotency_key = existing_key or new_idempotency_key()
```

### Write a comment when

- The reason for the code is not obvious (business rule, regulation, performance trade-off, workaround).
- There is a non-obvious invariant, precondition, or thread-safety requirement.
- The code works around a bug in a dependency or platform (link the issue and the version).
- A simpler-looking alternative was tried and rejected (say why, briefly).
- The code implements an algorithm or specification (cite it: RFC number, paper, standard clause).
- Security-sensitive code needs a warning for future editors ("Do not log this value; it contains the session token.").

### Do not write a comment when

- A better name would remove the need for it: extract a well-named function or variable instead.
- It narrates the code line by line.
- It records history ("changed by X on date", "added for ticket Y"): that is what git is for.
- It is commented-out code: delete it; git keeps it.
- It is a joke, an apology, frustration, or an informal note ("hacky", "no idea why this works", "magic"). If something is not understood, investigate or file a work item.

### Doc comments for public APIs

Every exported or public module, class, function and method has a doc comment in the language's standard format (see `ccs-documentation` for the table of formats). A doc comment states:

1. One-sentence summary in the imperative or third person, ending with a period.
2. Parameters and their constraints (units, ranges, nullability).
3. Return value and its meaning.
4. Errors or exceptions raised and when.
5. Side effects (I/O, mutation, events published) and thread-safety.
6. An example for non-obvious usage.

```go
// Refund requests a refund for an order owned by tenantID.
//
// It returns ErrNotFound if the order does not exist for the tenant and
// ErrRefundWindowExpired if the order was placed more than 30 days ago.
// Refund is safe for concurrent use; concurrent calls for the same order
// are serialised by a row lock on the payment.
func (s *Service) Refund(ctx context.Context, tenantID, orderID string) (Refund, error)
```

```typescript
/**
 * Calculates the prorated charge for a mid-cycle plan change.
 *
 * @param change - Old and new plan prices in minor units, and the change date.
 * @returns The amount to charge now, in minor units. Never negative.
 * @throws {InvalidPlanChangeError} If the change date is outside the current billing period.
 */
export function prorate(change: PlanChange): number { ... }
```

### Task markers

Only these markers are allowed, always with a work item and a short reason:

| Marker | Meaning | Format |
| --- | --- | --- |
| `TODO` | Planned work that is acceptable to merge | `TODO(PROJ-231): remove the legacy endpoint after all clients use v2.` |
| `FIXME` | Known defect that must be fixed soon | `FIXME(PROJ-317): rounding is wrong for JPY (zero-decimal currency).` |
| `HACK` or `WORKAROUND` | Deliberate workaround for an external problem | `WORKAROUND(PROJ-402): driver 5.2 ignores statement_timeout; remove after upgrading to 5.3.` |
| `SECURITY` | Security-relevant note for reviewers | `SECURITY: value is attacker-controlled; validated by parse_order_id above.` |
| `NOTE` | Important context that is not a task | `NOTE: order matters; the cache must be invalidated before publishing the event.` |

No marker without a work item reference (except `SECURITY` and `NOTE`). No names instead of work items (`TODO(john)`). CI can list markers and fail on `FIXME` older than a threshold.

### Style of comments

- Full sentences, capitalised, ending with a period (short inline labels may omit the period).
- Same language as the codebase (English unless the organisation specifies otherwise).
- Professional, neutral tone. No slang, sarcasm, blame, profanity, or exclamation marks.
- Keep comments next to the code they describe and update them in the same change as the code. A wrong comment is worse than no comment.
- Wrap at the project's line length; no decorative banners (`/*******/`, `// ======`) or ASCII art.
- No personal data, secrets, internal hostnames or customer names in comments.
- License or copyright headers only if the organisation's policy requires them, in a single consistent format (SPDX identifiers preferred: `// SPDX-License-Identifier: Apache-2.0`).

## Part 3: Message wording (logs, errors, UI, commits)

### Log messages

- Constant event description plus structured fields: `"payment capture failed"` with `order_id`, `provider`, `error_code`. See `ccs-logging`.
- Lowercase start, no trailing period, no exclamation marks, no emojis, no ASCII art, no "!!!" or "ERROR ERROR".
- Describe what happened, not how the developer felt ("unexpected state" not "this should never happen lol").

### Error messages

- For developers (exceptions, returned errors): lowercase, no trailing punctuation in Go; sentence case in languages where that is the convention. State the operation and the identifiers: `load order ord_123: connection refused`.
- For users: clear, polite, actionable, no blame, no internal details: "We could not process your payment. Please check the card details or try another card." Never show stack traces, SQL, or codes without explanation.
- Never include secrets or unmasked personal data.

### User interface text

- Plain, professional language; sentence case for buttons and headings unless the design system specifies title case.
- No emojis, em dashes, or decorative symbols in UI strings; use icons from the design system with accessible labels when a visual cue is needed.
- Keep UI strings in resource files for translation.

### Commit messages and PRs

- Conventional Commits, imperative mood, summary under 72 characters, body explaining why (see `ccs-git-workflow`).
- No emojis (including gitmoji), no em dashes, no exclamation marks except the Conventional Commits breaking change marker (`feat!:`).
- PR descriptions follow the template; plain sentences and lists.

## Part 4: Documentation text

- Concise, authoritative, plain English; lead with the answer.
- Hyphens, commas or separate sentences instead of em dashes; "to" instead of arrows.
- No emojis in headings, lists, badges text or admonitions; use words such as "Note", "Warning", "Important".
- See `ccs-documentation` for structure and templates.

## Reviewing agent-generated text

AI assistants commonly produce em dashes, emojis, decorative headings, enthusiastic tone ("Great question!"), and redundant comments. When reviewing agent output:
- Run the checker on the diff.
- Remove narrating comments and keep only the why.
- Rewrite enthusiastic or casual phrasing into neutral, precise statements.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "An emoji in the log makes errors easy to spot." | Log levels and alerting do that reliably; emojis break parsers and look unprofessional in audits. |
| "The em dash reads better." | It breaks tools and is a hallmark of unreviewed generated text. A hyphen, comma or new sentence reads just as well. |
| "Commented-out code might be needed later." | Git history keeps it. Dead code in files misleads readers and rots. |
| "The code is self-explanatory, no doc comment needed." | Public APIs need contracts: errors, units, side effects and thread safety are not visible from a signature. |
| "It is only a TODO." | Without a work item it is never done. Reference a ticket or do it now. |

## Verification checklist

- [ ] `check_text_style.py` passes on all changed files and the commit message.
- [ ] No em dashes, en dashes, emojis, arrows, smart quotes or invisible characters anywhere in the diff.
- [ ] Comments explain why; no narration, history, jokes or commented-out code.
- [ ] Public APIs have complete doc comments.
- [ ] TODO, FIXME and WORKAROUND markers reference work items.
- [ ] Log, error and UI messages follow the wording rules and contain no secrets or personal data.
