# A worked AnTT proof

Every AnTT block here was accepted by `antt check --no-cache src` and by the second kernel (`antt-core`), with no axioms, on 2026-12-23. The checker was built from the Rattle repository at commit `3237c149`.

## Contents

1. Project
2. Specification, examples and lemmas
3. Definitions that mislead
4. Planted faults and what the checker says
5. Commands for the gate

## 1. Project

`antt-project.json`, where `ANTT` is the path of the `antt/` folder in the pinned checkout:

```json
{
  "name": "demo",
  "mounts": {"std": "ANTT/lib", "native": "ANTT/lib/native"},
  "native-extensions": ["nat"]
}
```

`src/Lib.antt` lists the modules. A file that no `mod` line names is not checked:

```antt
pub mod Limits
pub mod Misleading
```

## 2. Specification, examples and lemmas

`src/Limits.antt`. The definitions come first, then examples that test them, then properties for all inputs.

```antt
from Prim.Native.Nat use ℕ, ◌+◌, ◌≤◌
from native.Bool use ltb
from native.List use length
from std.Bool use Bool, cond, false, true
from std.List use List, [], ◌++◌, ◌∷◌
from std.Path use refl, ◌≡◌

-- The smaller of a value and its limit.
abbrev pub capped : ℕ → ℕ → ℕ
capped limit value = cond (ltb limit value) limit value

-- How many readings are above the limit.
abbrev pub above : ℕ → List ℕ → ℕ
above _ [] = 0
above limit (x ∷ rest) = cond (ltb limit x) 1 0 + above limit rest

-- Sanity checks on the specification itself: wrong definitions fail here.
pub capped-small : capped 10 7 ≡ 7
capped-small = refl

pub capped-large : capped 10 12 ≡ 10
capped-large = refl

pub above-example : above 10 [ 7, 11, 10, 30 ] ≡ 2
above-example = refl

pub above-empty : above 10 [] ≡ 0
above-empty = refl

-- The property that callers rely on, for every input.
pub capped-within : (limit value : ℕ) → capped limit value ≤ limit
capped-within limit value = grind

-- No tactic does induction: split by clauses and pass the recursive call.
pub above-append :
    (limit : ℕ) (xs ys : List ℕ) → above limit (xs ++ ys) ≡ above limit xs + above limit ys
above-append _ [] _ = grind
above-append limit (_ ∷ xs) ys = grind (above-append limit xs ys)

pub above-bounded : (limit : ℕ) (xs : List ℕ) → above limit xs ≤ length xs
above-bounded _ [] = grind
above-bounded limit (_ ∷ xs) = grind (above-bounded limit xs)

-- Whether every reading is at most the limit.
abbrev pub within : ℕ → List ℕ → Bool
within _ [] = true
within limit (x ∷ rest) = cond (ltb limit x) false (within limit rest)

pub within-example : within 10 [ 7, 10 ] ≡ true
within-example = refl

pub within-fails : within 10 [ 7, 11 ] ≡ false
within-fails = refl

-- The two specifications agree: if every reading is within the limit, none is above it.
pub within-above : (limit : ℕ) (xs : List ℕ) → within limit xs ≡ true → above limit xs ≡ 0
within-above _ [] _ = refl
within-above limit (x ∷ xs) h = grind (within-above limit xs)
```

Notes:

- `refl` examples run the definition, so they test the specification and not a proof about it.
- `grind` closes each case, but the split into `[]` and `x ∷ xs` and the recursive call are written by hand.
- `within-above` relates two definitions that were written separately. Such a cross-check finds a spec that is wrong in one of them.

## 3. Definitions that mislead

`src/Misleading.antt` is accepted, with one warning.

```antt
from Prim.Native.Nat use ℕ, ◌-◌, ◌/◌
from std.Option use Option, none, some
from std.Path use refl, ◌≡◌

limit : ℕ
limit = 10

-- Reads as "the value is the limit".
wrong : Option ℕ → Type 0
wrong none = ⊥
wrong (some limit) = Unit {0}

wrong-accepts-three : wrong (some 3)
unfolding wrong
wrong-accepts-three = tt

right : Option ℕ → Type 0
right value = value ≡ some limit

sub-stops : 3 - 5 ≡ 0
sub-stops = refl

div-zero : 7 / 0 ≡ 0
div-zero = refl
```

`wrong` reads as "the value is the limit" but holds for `some 3`, because `limit` in the pattern is a new variable. `antt check` prints `this pattern binds a variable spelled like a definition` and still exits with 0. A Rattle build does not show that warning, so read it with `antt check` or catch the pattern in review. `right` states an equation, and `right (some 3)` is refused.

## 4. Planted faults and what the checker says

| Fault planted in `Limits.antt` | Result |
| --- | --- |
| Swap the branches of `capped` | `capped-small`, `capped-large` and `capped-within` refused, exit 1 |
| Claim `value ≤ capped limit value` for all inputs | `grind` refuses and prints `limit = 0`, `value = 2` as values that break it, exit 1 |
| Leave a hole, `= ?goal` | `antt check src` exits 1, but `antt check --allow-holes` exits 0 |

The last row is why `--allow-holes` must never appear in a gate.

## 5. Commands for the gate

```bash
set -euo pipefail
antt check --no-cache src

# Important theorems: an empty cache, then the second kernel. Read the printed statement.
ANTT_CACHE_DIR="$(mktemp -d)"
export ANTT_CACHE_DIR
antt check src
antt-core --allow-native-ext nat --show demo.Limits.above-append "$ANTT_CACHE_DIR"
```

`antt-core` ends with a line such as `it rests on 145 other items; ... axioms: none` and then `passed`. It reads no project file, so extensions and axioms are passed as options. Answers that a native extension such as `nat` computes are trusted, not checked; record the extensions in the report.
