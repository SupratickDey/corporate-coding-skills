# Rattle examples

Status of this file: the AnTT definitions in section 1 were checked with `antt` built from commit `3237c149`. The Rattle code and the files that depend on generated modules were written from the official guide, reference and skill at that commit but not compiled, because the compiler needs 32 GiB of memory to build. Build them before you copy them.

## Contents

1. A small crate, file by file
2. Reviewing a contract
3. Report template

## 1. A small crate, file by file

The crate is named `limits`. `BUILD.bazel` is in `build-and-ci.md`, section 2.

`specs/Lib.antt` holds the vocabulary. The same definitions are proved correct on examples in the `ccs-antt` skill's `references/worked-proof.md`.

```antt
from Prim.Native.Nat use ℕ
from native.Bool use ltb
from std.Bool use Bool, cond, false, true
from std.List use List, [], ◌∷◌

-- The smaller of a value and its limit.
abbrev pub capped : ℕ → ℕ → ℕ
capped limit value = cond (ltb limit value) limit value

-- Whether every reading is at most the limit.
abbrev pub within : ℕ → List ℕ → Bool
within _ [] = true
within limit (x ∷ rest) = cond (ltb limit x) false (within limit rest)
```

`src/lib.rt` holds the code. The spec recurs on the list, so the loop runs over the slice and not over an index.

```rattle
#![targets("x86_64-linux")]

/// Returns `value`, or `limit` when `value` is larger.
#[total]
pub fn cap(value: u32, limit: u32) -> u32
    ensures { result ≡ specs.capped limit value }
{
    if limit < value { limit } else { value }
}

/// Whether every reading is at most `limit`.
#[total]
pub fn all_within(readings: &[u32], limit: u32) -> bool
    ensures { result ≡ specs.within limit readings.now }
{
    for &x in readings {
        if limit < x {
            return false;
        }
    }
    true
}
```

`proofs/Invariants.antt` says what each turn of the loop keeps: the answer for the readings that are left is the answer for all of them. The field is named after the loop variable, and `x-iterator` is the list of what is left.

```antt
from RattleGenerated.Prelude use ThisTarget
mod invariants ⦃this_target : ThisTarget⦄ where

from Rattle.limits.crate.given use all_within-given
from Rattle.limits.specs use within
from std.Path use ◌≡◌

abbrev pub all_within {𝓁} : all_within-given {𝓁, _}
all_within = record {
  loop-x = λ now. within now.limit now.x-iterator ≡ within now.limit now.readings.now;
}
```

`proofs/Lib.antt` starts with only the default tactic. Run `NAME.dev`, and add an answer for each goal that it leaves open.

```antt
from RattleGenerated.Prelude use ThisTarget
mod proofs ⦃this_target : ThisTarget⦄ where

pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic
```

## 2. Reviewing a contract

A search that returns the index of a reading above the limit. This contract is true of a body that always returns `None`:

```rattle
#[total]
pub fn first_above(readings: &[u32], limit: u32) -> Option<usize>
    ensures { (i : ℕ) → result ≡ Some i → i < length readings.now }
```

Ask one question for each outcome and give each answer a name:

| Question | Clause to require |
| --- | --- |
| What does `Some i` promise? | `ensures hit`: the reading at `i` is above the limit |
| What does `None` promise? | `ensures miss`: no reading is above the limit |
| Is it the first one, or any one? | `ensures first`: every earlier reading is at most the limit |
| Can it panic or run forever? | `#[total]` |
| Can the body ignore an input and still pass? | Plant that body and see it refused |

The official skill's `find` function shows the exact syntax for `hit` and `miss` clauses over `get_elem?`.

## 3. Report template

```text
Claim: all_within returns true exactly when every reading is at most the limit (contract in src/lib.rt).
Commit: Rattle <SHA>, crate <SHA>.
Verdict: bazel build //limits exited 0; bazel test //limits/... exited 0 (output attached).
Axioms: none. Unproved modules: none. Foreign code: none.
Planted fault: returned true from the loop; the build refused goal <name>.
Ran: the proved executable on <inputs>, largest <size>.
Not covered: speed, memory and stack limits, timing, the trusted base in the Rattle threat model.
```
