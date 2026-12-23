---
name: ccs-antt
description: AnTT proof standard - specifications, lemmas, holes, axioms, tactics, checker verdicts for Rattle proofs. Use when writing or reviewing .antt files, specs, proofs or loop invariants.
---

# AnTT Proof Standard

Rules for definitions and proofs in AnTT, the cubical type theory and proof assistant in which Rattle contracts are written. AnTT also works alone, to prove a model of an algorithm. Code, contracts and adoption rules are in `ccs-rattle`, including the status rule: this is a research preview, not for production assurance. A complete checked example is in `references/worked-proof.md`.

## Before you write

- Load the official `skills/antt/SKILL.md` from the pinned Rattle checkout. It has the syntax, the tactic table and the common errors. This skill adds policy and review rules.
- AnTT looks like Agda and has tactic names from Lean, but it is neither. Text that looks right is often refused or, worse, accepted with another meaning. Check after every definition.
- Function arrows and the other AnTT operators have no ASCII form. They are allowed in `.antt` and `.rt` files and in fences tagged `antt` or `rattle`; prose and commit messages stay under the normal style rules.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | The `antt/` folder of the pinned Rattle commit, built with the toolchain in its `rust-toolchain.toml` (about 15 minutes and 9 GiB) |
| Build flags | Keep `overflow-checks = true` in every profile and host; without it, wrapped arithmetic could prove falsehood |
| Project file | `antt-project.json` beside `src/`; add the `nat` extension for `omega` and `grind`. A Rattle crate has no project file |
| Edit loop | `antt check --allow-holes src/Foo.antt`; in a Rattle crate, `bazel run //PACKAGE:NAME.dev` |
| Gate | `antt check --no-cache src` exits with 0 |
| Important theorem | Empty cache, `antt check src`, then `antt-core --allow-native-ext nat --show NAME CACHE_DIR`, which rechecks with the second kernel and prints the statement |
| Format | `antt fmt FILE` |

Exit codes: 0 accepted, 1 refused, 2 wrong call, 3 a limit was met. Only 0 is a pass; 3 says nothing about whether the statement is true. `--allow-holes` exits with 0 even when a hole is left, so it is never a gate. A file that no `mod` line names is not checked, so list each new file in its parent module.

## Specifications

1. Write each definition so that a reviewer can confirm it by reading. Prefer recursion on the list or number over indices and flags.
2. Put a comment above each definition that says what it means in one sentence, in the domain's words.
3. Test the specification. Add small examples proved by `refl` for a normal case, a boundary and an empty input. A wrong definition then fails before anyone builds a proof on it.
4. Prove at least one property that a caller would rely on, such as a bound, monotonicity or behaviour over `++`.
5. Keep constants in one place and refer to them by name in equations, never in patterns.
6. In a Rattle crate, `specs/` definitions are `abbrev pub` so that clauses and tactics can see inside them. Import what you use: a file of `specs/` gets nothing by default.
7. Never let `specs/` or a contract depend on `proofs/`.

```antt
-- How many readings are above the limit.
abbrev pub above : ℕ → List ℕ → ℕ
above _ [] = 0
above limit (x ∷ rest) = cond (ltb limit x) 1 0 + above limit rest

pub above-example : above 10 [ 7, 11, 10, 30 ] ≡ 2
above-example = refl

-- No tactic does induction: split by clauses and pass the recursive call.
pub above-append : (limit : ℕ) (xs ys : List ℕ) → above limit (xs ++ ys) ≡ above limit xs + above limit ys
above-append _ [] _ = grind
above-append limit (_ ∷ xs) ys = grind (above-append limit xs ys)
```

## Text that is accepted with another meaning

Each of these can check and still be wrong. `antt check` warns about a pattern variable spelled like a definition but exits with 0, and a Rattle build does not show the warning.

| Written | Actually means |
| --- | --- |
| A constant, a typo or an unimported constructor in a pattern | A fresh variable that matches everything |
| `n+1` or `x∷[]` in a pattern | One variable that matches everything, with no warning. In an expression `n+1` is refused as an unknown name; operators need spaces |
| `a - b` on naturals | 0 when `b` is larger |
| `a / 0` | 0 |
| `A × B × C` | One flat triple with `.0`, `.1` and `.2`, not nested pairs |
| `(x : A) × P x` proved by `grind` or `search` | The tactic may choose its own witness; write the witness yourself |
| `std.Nat.ℕ` beside `Prim.Native.Nat.ℕ` | Two different types; use the native one for programs and arithmetic |

## Proofs

1. State the lemma, write the left side with its binders and a named hole (`= ?goal`), check, and read the goal.
2. Try `omega` for linear arithmetic, then `grind`. For induction, split by clauses and pass the recursive call as a fact.
3. "The goal does not follow" prints values that break it. Real values mean that the statement is false: fix the statement or the code. Impossible values mean that a fact is missing.
4. At a limit, cut the goal into lemmas with typed steps, pass fewer facts with `only (..)`, and open fewer definitions. Do not start by raising `--step-limit`.
5. Keep definitions shut: add `unfolding f` to the lemma that needs it, and use `abbrev` only for contract vocabulary and what a type has to compute with.
6. Search for a library lemma before you prove one, and name new ones the way the library does: `add_comm`, `length-append`.
7. Keep a proof to a few short lemmas. A long tactic call that nobody can repair after a small code change is debt.

## Trust rules

- No holes in committed files.
- No axiom without approval. `lem` (excluded middle) and `ac` (choice) are opt-in per project, and each use is recorded with an owner and a reason. AnTT tracks an allowed axiom by name, so one whose statement changes stays allowed: compare the printed statement on every change. Write a project's own axiom with no inferred parts.
- What a native extension (`nat`) computes is trusted, not checked. Name the enabled extensions in the report.
- The cache is trusted, and most known false acceptances came through it. Do not share a cache with people or jobs you do not trust, and use `--no-cache` or an empty `ANTT_CACHE_DIR` for a verdict that matters.
- After you move or change a library or an allowed axiom, delete the old files and all checked files, then check again.
- Read `antt/docs/soundness-record.md` at the pinned commit before you rely on a result, and state which checks you ran.
- An accepted theorem is worth its statement. Print it (`antt print --standalone FILE NAME`) and compare it with the intent in words.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The checker accepted it, so the spec is right." | It proved what you wrote. Examples by `refl` and a reviewer show that you wrote what you meant. |
| "One axiom will unblock me." | One false axiom proves everything. State the missing lemma and prove it, or report it as open. |
| "I will leave the hole and say it is nearly done." | A hole is an unproved claim. Report BLOCKED with the goal and the facts. |
| "`grind` failed, so the lemma is false." | It does no induction and has limits. Split the cases first, then read the countervalues. |
| "The cached run passed." | A cached verdict trusts files on disk. Run the gate without the cache. |

## Review checklist

- [ ] Every specification definition reads as its comment says, and has `refl` examples for normal, boundary and empty input.
- [ ] No pattern names a constant; no warning about a pattern variable was ignored.
- [ ] No holes and no unapproved axioms; approved ones list an owner and a reason.
- [ ] `antt check --no-cache src` (or the crate's `bazel build`) exited with 0, with quoted output.
- [ ] A deliberately false variant of the main theorem or definition was refused.
- [ ] Important theorems were rechecked with `antt-core` and their printed statements compared with the intent.
- [ ] The report names the commit, axioms, extensions and any goal left open.
