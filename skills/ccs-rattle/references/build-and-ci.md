# Building Rattle and gating it in CI

Checked against the Rattle repository at commit `3237c149` on 2026-12-23. Commands run from the Rattle checkout unless stated.

## Contents

1. Get the compiler
2. Use Rattle from your own Bazel module
3. CI stages
4. Exceptions and axioms
5. Caches and isolation
6. Foreign code
7. Unproved builds

## 1. Get the compiler

- Clone `https://github.com/anthropics/rattle` and check out the full SHA recorded in the ADR. Keep symbolic links when you copy or unpack it: parts of the logic are links.
- Check for `rattle/build/rattle` first. A bootstrap (`./bootstrap.sh` in `rattle/`) takes four to six hours on 12 cores with 32 GiB of memory, needs rustup, network access, gcc and Bash 4.4 or later, and can be silent for an hour.
- Build once in a trusted job, store the result with its SHA-256 and the source commit, and let other jobs fetch that artifact. The compiler is part of the trusted base, so a binary from somebody else's repository can pass any proof.

## 2. Use Rattle from your own Bazel module

`MODULE.bazel`, with the checkout at a fixed path (for example a git submodule at the pinned commit):

```python
bazel_dep(name = "rattle")
local_path_override(
    module_name = "rattle",
    path = "third_party/rattle/rattle",
)
```

`BUILD.bazel`:

```python
load("@rattle//bazel:rules.bzl", "rattle_library")

rattle_library(
    name = "limits",
    deps = ["@rattle//library/std"],
)
```

- Copy upstream's `.bazelversion`. The rule's name is the crate's name, so it must be an identifier.
- Every rule in a package takes that package's `src/`, `specs/` and `proofs/`, so give a library and its binary a folder each.
- A second rule for the same source, such as a release build, is named `NAME.o3` and sets `o3 = True`.
- Depend only on Bazel modules you trust: a module can change the rules or the checked results, and so make any claim pass.

## 3. CI stages

| Stage | Command | Fails on |
| --- | --- | --- |
| Gates | `python3 check_proof_gates.py --exceptions rattle-exceptions.txt .` | Skipped proofs, unapproved axioms, stale exceptions |
| Prove | `bazel build //...` | An open goal, a refused proof |
| Test | `bazel test //...` | A failed `#[test]` in a crate that has a `rattle_test` rule |
| Axioms | Compare each `NAME.verdict.axioms` with the reviewed copy | A new or changed axiom |
| Run | The proved executable on real and large input, with a timeout | Overflow, abort, hang, wrong output |

- Go by the exit status of Bazel. `NAME.verdict` and `bazel-bin/PACKAGE/NAME` can remain from an earlier successful build after a failed one.
- `NAME.dev` gives no verdict. It is never a CI gate.
- Give runners at least 16 GiB of memory. The first build also checks the logic and the standard library.
- A crate without a `rattle_test` rule has its tests proved but not run. Targets tagged `manual` are left out of `//...`, so do not tag a crate that the gate has to cover.
- Never save files into the workspace during a build: the verdict may describe the earlier text. If it happens, delete the build's outputs and caches and build again. CI builds from a clean checkout of one commit.
- Path changes to `specs/`, `lemmas/`, `src/` and `BUILD.bazel` need a code owner who can read the contracts.

## 4. Exceptions and axioms

`scripts/check_proof_gates.py` in this skill reads the BUILD and `.bazelrc` files. It reports skipped proofs (`proved`, `proves_on_build`, `unproved`, `unproved_tests`), assumed facts (`axioms`, `cc_deps`, `rust_deps`), `rattle_join`, and the flags `checked=take` and `output_groups=code`. Copy it into the repository and keep the exceptions file beside it:

```text
# KIND  TARGET               VALUE            OWNER         REASON
axioms  math/shapes:shapes   Prim.Axiom.lem   @team-proofs  classical reals, ADR-012
proved  tools/viewer:viewer  False            @team-tools   foreign code calls into it, ADR-015
```

- An exception that no longer matches anything fails the gate, so the file cannot drift.
- The script reads literal attributes. Variables, `**kwargs`, positional arguments and aliased rules are reported as dynamic: write the attribute out by name instead of approving that.
- It exits with 2 when it finds no Rattle rule, so a wrong path cannot pass. Run it once for each Bazel workspace, from that workspace's root.
- It does not see macros in `.bzl` files, command-line options, `~/.bazelrc` or packages behind symbolic links. Review those by hand, and do not wrap the rules in a macro.
- A crate that lists an axiom forces every crate above it to list it too. Treat that as a reason to avoid it, not as boilerplate.

## 5. Caches and isolation

- A check does not defend against forged caches. Give each trust level its own Bazel output base, disk cache and AnTT cache; pull requests from forks never write to a cache that `main` reads.
- Never pass `--define checked=take` in CI: it accepts prechecked proofs without checking them again.
- For a release verdict, build with empty caches in a fresh container.
- After moving or changing a library or an allowed axiom, delete the checked files and `.cache` folders before building again.
- Building runs code from the workspace and its dependencies. Do not prove untrusted contributions on a runner that holds secrets (`ccs-ci-cd`).

## 6. Foreign code

Each foreign function's contract is an axiom, and a verdict with foreign code covers MIR only, not the executable.

- Avoid it. If it is needed, keep all `extern` items in one small crate and list them by path in `axioms`, never by a wildcard over a large module.
- Read the axioms that the build prints, in the resolved form, against the C documentation: sizes, null pointers, aliasing, thread safety and error returns.
- Pass `&mut` or sized slices, not raw pointers with a plain `requires`; an import with a raw pointer and no starred clause is assumed to touch nothing there.
- Do not rely on enum layouts across the boundary. Use `bool` or `repr(u32)`.
- A program that foreign code calls into needs `proved = False`, so it carries no guarantee. Say so in its README.

## 7. Unproved builds

`rattle build --unproved` and `proved = False` skip every proof. Operators that would be goals are not checked, a `requires` is not checked, and safe code can corrupt memory.

- Use them for local iteration, timing and comparison tests, in a sandbox, on trusted input.
- Never publish such a binary or quote its test results as evidence about the proved program.
