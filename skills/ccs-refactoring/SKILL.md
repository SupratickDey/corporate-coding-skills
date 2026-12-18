---
name: ccs-refactoring
description: Safe refactoring - characterization tests, small behaviour-preserving steps, smells, seams, legacy code. Use when restructuring code without changing behaviour.
---

# Refactoring and Legacy Code

Refactoring is changing the structure of code without changing its behaviour. Done well, it is a sequence of tiny, verified steps. Done badly, it is a rewrite with bugs.

## When to use

- Code is hard to understand or change for a task you are doing now.
- A function, class or module has grown beyond one responsibility.
- Duplicated logic has caused bugs.
- Working in code without tests.
- Migrating a framework, library major version or architecture.

## When not to refactor

- Code that works, is rarely changed, and is not blocking anything. Leave it.
- Unrelated code while doing a feature or bug fix (scope creep). File a work item instead.
- Without tests, unless the first step is adding characterization tests.
- During an incident.

## The rules

1. **Separate refactoring from behaviour change.** Never in the same commit; preferably not in the same PR.
2. **Tests first.** Behaviour must be locked down by tests before you change structure. Run them before you start (green baseline).
3. **Small steps.** Each step is one named refactoring, keeps the build green and the tests passing, and is committed.
4. **Use the tools.** Prefer IDE or language-server automated refactorings (rename, extract, move, inline, change signature) over manual edits.
5. **Stop if surprised.** If a test fails unexpectedly, revert to the last green commit rather than debugging a pile of changes.
6. **Public contracts are frozen.** Signatures, wire formats, error types, config keys and database schemas visible outside the module change only through parallel change (below), never inside a refactoring commit.
7. **Mechanical bulk changes** (formatter upgrade, mass rename, codemod) go in their own commit, listed in `.git-blame-ignore-revs` (`ccs-git-workflow`).

## Code smells and the refactoring that fixes them

| Smell | Signal | Refactoring |
| --- | --- | --- |
| Long function | Over ~40 lines, multiple levels of abstraction, comments separating sections | Extract Function, Replace Temp with Query, Decompose Conditional |
| Large class / god module | Many responsibilities, many unrelated fields, huge imports | Extract Class, Move Function, Split Module |
| Long parameter list | 4+ parameters, boolean flags | Introduce Parameter Object, Replace Flag with separate functions |
| Duplicated code | Same logic in several places, bugs fixed in one only | Extract Function, Pull Up Method, Consolidate |
| Feature envy | A function uses another object's data more than its own | Move Function |
| Primitive obsession | Strings and ints for money, emails, IDs, units | Introduce Value Object / newtype |
| Switch on type repeated | Same `switch`/`if` chain on a type tag in several places | Replace Conditional with Polymorphism or a dispatch table |
| Shotgun surgery | One change requires edits in many files | Move Function, Combine into Module |
| Divergent change | One module changes for many unrelated reasons | Split by responsibility |
| Dead code | Unused functions, flags permanently on/off | Remove (after usage search, telemetry, and a check for reflection, plugin loading, serialization and public API consumers) |
| Deep nesting | Arrow-shaped code | Guard Clauses, Extract Function |
| Mutable shared state | Globals, singletons with state | Encapsulate Variable, inject dependencies |
| Comments explaining what | Comment needed to understand a block | Extract Function with an intention-revealing name |

## Working with legacy (untested) code

The legacy code dilemma: to change code safely we need tests; to add tests we often need to change code. Break it like this:

1. **Identify change points**: where you need to modify.
2. **Find test points**: where you can observe behaviour (return values, outputs, side effects).
3. **Break dependencies with minimal, safe edits** to create seams:
   - Extract an interface for a hard dependency and inject it (constructor or parameter).
   - Wrap a static or global call in an overridable method or function parameter.
   - Pass the clock, random generator and environment in rather than reading them directly.
4. **Write characterization tests**: tests that record what the code currently does (even if it looks wrong), using real inputs and capturing outputs. Approval/snapshot testing (ApprovalTests, `insta`, Jest snapshots, `syrupy`) is effective here.
5. **Make the change** under test protection.
6. **Refactor** toward the target design, step by step.

If current behaviour looks like a bug, do not fix it during characterization. Record it, finish the refactor, then fix it as a separate, tested behaviour change.

## Large migrations

### Strangler fig
Route traffic for one capability at a time from the old system to the new one behind a facade (API gateway, router, adapter). Retire the old path when traffic is zero.

### Branch by abstraction
1. Introduce an abstraction (interface) over the component to replace.
2. Move all callers to the abstraction.
3. Build the new implementation behind it, toggled by a feature flag.
4. Switch over gradually; compare results in shadow mode where possible.
5. Delete the old implementation and, if no longer needed, the abstraction.

### Parallel change (expand and contract)
For interfaces and schemas: add the new form alongside the old (expand), migrate all callers and data, then remove the old form (contract). Each phase is a separate deployable change.

## Dependency and framework upgrades

- Upgrade one major dependency per PR.
- Read the changelog and migration guide fully before starting.
- Run official codemods where available (for example `npx @next/codemod`, OpenRewrite for Java, `ruff check --select UP --fix` for Python, `go fix` for Go 1.26+ modernizers, `cargo fix --edition`, .NET Upgrade Assistant). Review the codemod diff like hand-written code.
- Fix deprecation warnings on the old version first, then upgrade.
- Run the full test suite plus a smoke test in a production-like environment.
- Keep the lockfile change in the same PR.

## Measuring improvement

Track before and after where it matters: cyclomatic complexity (`ruff check --select C901`, `gocyclo`, ESLint `complexity`, `lizard`), function length, test coverage, build time, number of files touched by typical changes. Do not refactor to improve a metric that nobody is hurt by.

## Refactoring with AI agents

- Give the agent one named refactoring per step and the exact test command. Reject any step whose diff changes a test assertion or a public signature.
- Run the tests yourself after each step; do not accept "behaviour preserved" without output.

## Example

Extracting tax calculation from an untested 600-line `OrderService.place()`: first add characterization tests that pin current outputs for representative orders, including rounding cases; then extract `TaxCalculator` in small commits with the tests green after each and no behaviour change mixed in. A rounding bug found on the way gets its own failing test and a separate commit.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It will be faster to rewrite it from scratch." | Rewrites lose years of embedded bug fixes and edge cases, and usually take three times the estimate. Refactor incrementally or strangle. |
| "I will refactor and add the feature in one go." | Mixed changes are impossible to review and dangerous to revert. Separate them. |
| "There are no tests, so I will be careful." | Careful is not verifiable. Add characterization tests first. |
| "This abstraction will help in the future." | Future needs are guesses. Refactor toward today's real duplication. |

## Verification checklist

- [ ] Tests were green before the first step and after every step.
- [ ] Refactoring commits contain no behaviour change; behaviour changes are separate.
- [ ] Characterization tests cover the code before structural changes.
- [ ] Diff reviewed for accidental semantic changes (ordering, error types, null handling, defaults, public signatures).
- [ ] Performance-sensitive paths benchmarked before and after.
