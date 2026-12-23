---
name: ccs-rattle
description: Rattle standard - verified Rust-like language, requires and ensures contracts, invariants, unproved code, axioms, Bazel verdicts. Use when writing or reviewing Rattle (.rt files), or deciding whether to adopt it.
---

# Rattle Standard

Rules for code in Rattle, the Rust-like, dependently typed language published at `github.com/anthropics/rattle`, whose compiler checks proofs that a program meets its contract. (It is unrelated to the R data-mining GUI of the same name.) A proof is only as good as the contract it proves, so most of these rules are about contracts, trust and honest reporting. Proof files are covered by `ccs-antt`; worked examples are in `references/examples.md`; build, CI and foreign code are in `references/build-and-ci.md`.

## Status: read this first

Checked on 2026-12-23 against commit `3237c149` (the initial release, 2026-12-17). Upstream calls Rattle a research preview: not maintained, not accepting contributions, not security audited, with known soundness holes, and it asks people not to use it for production.

- Do not ship Rattle to production or use it to vet untrusted code. Use `ccs-rust` for systems code that has to run.
- Allowed uses: research, prototypes, internal experiments, and proving a model of an algorithm whose production version is in another language.
- Each use needs an ADR that names the owner, the pinned commit, what is being proved, and the exit plan (`ccs-documentation`).
- Before you write code, load the official skills from the pinned checkout: `skills/rattle/SKILL.md` and `skills/antt/SKILL.md`. They own syntax, goal names and lemma lists. If they disagree with this skill on syntax, they win; on policy, this skill wins.
- Rattle is newer than most models' training data. Do not write it from Rust, Lean or Agda habits, and never guess a name: copy it from the source, the guide or the compiler's output.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Pin the full commit SHA of the Rattle repository. There are no tags (checked 2026-12-23), package registry or package manager |
| Platform | x86-64 Linux with AVX2 only; 16 GiB of memory to use it, 32 GiB and 4 to 6 hours on 12 cores to build the compiler |
| Compiler | Check for `rattle/build/rattle` before starting a bootstrap; never run a prebuilt compiler from a third party |
| Build | Bazelisk with `.bazelversion` copied from upstream; rules `rattle_library`, `rattle_binary`, `rattle_test` |
| Edit loop | `bazel run //PACKAGE:NAME.dev -- --only PREFIX` (goals only, no verdict) |
| Gate | `bazel build` and `bazel test` exit with 0, then `scripts/check_proof_gates.py` |
| Format | `bazel run //tools/format/cli:rattle_format -- FILE..` from the Rattle checkout, with full paths |

## Crate layout

| Path | Contents | Reviewed by a person |
| --- | --- | --- |
| `src/` | Code and contracts in `.rt`; contract-free code may be `.rs` | Always |
| `specs/` | AnTT definitions that contracts use | Always |
| `lemmas/` | Proofs that other crates import | Always, like `specs/` |
| `proofs/` | Proofs and loop invariants; only `.antt` files | For upkeep, not for trust |
| `BUILD.bazel` | Rule, dependencies, axioms, unproved modules | Always |

- One crate per Bazel package. Keep a crate under about 1,000 lines, because a build proves the whole crate again after an edit.
- Start the crate root with `#![targets("x86_64-linux")]`, or every goal also has to hold for a 32-bit `usize`.

## Contracts

1. Write the contract before the body. State what the result means, not how it is computed.
2. Cover every outcome: each variant of `Option` and `Result`, the final state of each `&mut` (`x.new`), and what stays unchanged. Ask what a lazy or hostile body could return and still pass.
3. Mark functions `#[total]` (no panic, and it ends if no thread is starved) or at least `#[never_panics]`. No mark means that the function may panic or never return. Code that does IO cannot be total.
4. Name each clause (`ensures found { .. }`) once there is more than one.
5. Put vocabulary in `specs/` as short definitions a reviewer can read. If the spec is as long as the code, simplify it.
6. A `requires` is never checked at run time. At a boundary with unproved code, input or C, validate in code and return an error.
7. Keep IO at the edge. `println!` needs `#[unconfined]`, and an unconfined `main` can promise nothing; put the contract on a function that it calls.

```rattle
/// Returns `value`, or `limit` when `value` is larger.
#[total]
pub fn cap(value: u32, limit: u32) -> u32
    ensures { result ≡ specs.capped limit value }
{
    if limit < value { limit } else { value }
}
```

### Contracts that say less than they read

The compiler accepts all of these without a warning. Check each one in review.

| Written | Actually means | Write instead |
| --- | --- | --- |
| A constant in a pattern, `Some LIMIT` | Binds a new variable, so it matches any `Some` | `result ≡ Some types.LIMIT` |
| `Some 1u8` or a misspelled constructor in a pattern | Also binds a variable | An equation with the plain value |
| `a - b`, `a / 0` on naturals | Subtraction stops at 0, division by 0 gives 0 | A clause that rules the case out |
| `n+1` in a pattern | One variable that matches everything | An equation, `x ≡ n + 1` |
| A claim about a `Cell`, `Mutex` or atomic | Its content is invisible to clauses | A claim about the value returned |
| A `requires` that nobody can meet | Proves anything | A test or caller that satisfies it |
| `types.LIMIT` in a clause | Changes meaning when the constant is edited | Treat that edit as a contract change |

Prove that a contract has teeth: break the body on purpose, see the build refuse it, and restore it. Report the planted fault and the goal that failed.

## Proof integrity

Never get a pass by any of these unless the task explicitly asks for it. Each one is an entry in the exceptions file with an owner and a reason:

- `proved = False`, `proves_on_build = False`, `unproved = [..]`, `unproved_tests = [..]` or `rattle build --unproved` for anything but a local run. An unproved build has no guarantees; even safe code can corrupt memory.
- `axioms = [..]`, and foreign code, whose contracts are axioms. One false axiom voids every guarantee, including memory safety.
- Weakening an `ensures`, strengthening a `requires`, or removing `#[total]` to close a goal.
- `--define checked=take`, which accepts proofs that somebody else checked.

If a goal does not close, first ask whether it is true from the printed facts. If it is false, fix the code or strengthen the invariant or the callee's `ensures`. If it is true, prove a lemma (`ccs-antt`). If it stays open, report BLOCKED with the goal and the facts, not a weaker contract.

## Code rules that differ from Rust

- `+`, `-`, `*`, `/`, `<<`, `a[i]`, `as` and `f32`/`f64` arithmetic create proof goals and have no run-time check. Use `wrapping_*` or `checked_*` when wrapping or failure is intended.
- `mul_add`, `hypot` and iterator `sum` can still give a NaN in a proved program; only the operators and `sqrt` rule it out.
- Types are linear by default: add `#[derive(Drop)]` to types, and `T: Drop` or `+ Drop` to type parameters, closures and `dyn`, that may go out of scope.
- A panic aborts with no unwinding and no destructors. Do not rely on `Drop` for cleanup that must happen.
- Give each loop an invariant in `proofs/Invariants.antt`, and each `while` or `loop` in total code a decreasing measure. Label loops whose field name would be unclear.
- Prefer `for` over a slice, indices, generics and plain `match` arms. Iterator chains, `dyn`, `Cell` and closures that capture `&mut` are hard to prove things about.
- Avoid raw pointers. They need a handwritten separation-logic proof; use `Slot`, `split_at_mut`, `Simd` or library collections first.
- A plain `Mutex` may deadlock in a proved program. Use `Mutex<T, Leveled>`; only a `#[total]` `main` is proved free of deadlock.
- Rust-dialect code (`.rs` files, `#![dialect(Rust)]`) without contracts is proved memory safe only. It may still panic, loop or give wrong answers, so never call it "verified" without saying so.

## What a verdict does and does not say

- It covers MIR and, without foreign code, the executable. The front end that turns source into MIR is trusted and is known to miscompile some programs without an error.
- A program that overflows its stack or runs out of memory satisfies any contract. Always run the proved executable on real input, including large input.
- It assumes Linux that behaves as 6.18 intends on an x86-64-v3 processor, open descriptors 0 to 2, and no debugger; nothing checks this. A program that opens paths from input must refuse special files such as `/proc/self/mem`, also behind a symlink.
- It says nothing about speed, memory use, timing side channels, secrecy of old memory, or what ends up on disk.
- A library that builds may still have a false contract. Rely on its contract only through a proved program that uses it.
- Say "proved to meet CONTRACT at commit SHA, with axioms LIST", never just "verified", "secure" or "bug free".

## Testing

- Keep `#[test]` functions: they catch a wrong spec, which no proof can. Compare with an independent implementation on random and extreme input.
- `#[test]` functions are proved by the build but run only through a `rattle_test` rule. Add one for each crate with tests, and run `bazel test` in CI.
- Run unproved tests and binaries in a sandbox.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It is verified, so it needs no tests." | The proof covers the contract, not your intent. A wrong spec proves happily. |
| "I will set `proved = False` until later." | Safe code in that build can corrupt memory, and proved crates cannot depend on it. Report the open goal instead. |
| "The `ensures` was too strong, so I relaxed it." | You changed the promise to fit the code. Get the change approved as a contract change. |
| "It looks like Rust, so I know the syntax." | Types are linear, operators are goals and clauses are AnTT. Read the official skill first. |
| "The verdict is green, so we can ship it." | Upstream asks for no production use. The trusted base has known holes. |

## Review checklist

- [ ] The use is allowed, has an ADR, and pins the Rattle commit.
- [ ] A person read every contract, `specs/`, `lemmas/` and `BUILD.bazel` in the change, checked against the misleading-contract table.
- [ ] Contracts cover all outcomes and the new state; functions are `#[total]` or `#[never_panics]`, or the reason is stated.
- [ ] `bazel build` and `bazel test` exited with 0 on the final text, with quoted output; no file was saved during the build.
- [ ] `scripts/check_proof_gates.py` passes; every exception and axiom has an owner and a reason.
- [ ] A planted fault was refused, and the proved executable was run on real and large input.
- [ ] The report states the contract, commit, axioms and limits, and does not say "verified" without them.
