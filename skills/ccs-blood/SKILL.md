---
name: ccs-blood
description: Blood standard - needs and fails rows, services and layers, package.blood capabilities, ownership, traps, requires and ensures. Use when writing or reviewing Blood (.blood files), or deciding whether to adopt it.
---

# Blood Standard

Rules for code in Blood, the compiled language published at `github.com/anomalyco/blood`. A Blood signature states what a function needs from the outside world, how it can fail and what it borrows, and the compiler checks all three. Most rules here are about keeping those statements narrow and honest. Tested example code is in `references/examples.md`; manifests, dependencies, foreign code and CI are in `references/packages-and-ci.md`.

## Status: read this first

Checked on 2026-12-30 against release 0.0.27. Upstream calls Blood early pre-alpha: no backward compatibility before 1.0, an ownership checker that still accepts some unsafe programs, and unaudited cryptography and TLS that it asks people not to use in production.

- Do not use Blood for production services, for customer or regulated data, or to sandbox untrusted code. Use `ccs-rust` or `ccs-go` for those.
- Allowed uses: research, prototypes and internal tools whose failure costs little.
- Each use needs an ADR that names the owner, the pinned version, who does upgrades, and the exit plan (`ccs-documentation`).
- Never protect real secrets with `std.crypto`, BLAKE3 in `std.hash`, or the TLS, JWT and cryptography packages (`pkg/tls`, `pkg/http/tls`, `pkg/jwt`, `pkg/secp256k1`, `pkg/bls`, `pkg/kzg`, `pkg/merkle`). Handle TLS in a reviewed proxy, for outgoing calls too.
- Blood is newer than most models' training data. Do not write it from Rust, Go or Swift habits. Load the official skill that ships with the pinned compiler, `~/.blood/toolchains/vX.Y.Z/share/skill/SKILL.md`, and look names up as shown below. On syntax the official skill wins; on policy this skill wins.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | `toolchain: "X.Y.Z"` in the root manifest; only the latest release gets fixes, so plan upgrades |
| Platform | macOS 15 or later on Apple silicon; Linux x86-64 with AVX2 or arm64, glibc 2.27 or later, Clang 16 or later. Windows is experimental |
| Finish gate | `blood check`, `blood lint`, `blood test`, `blood test --release`, `blood build`, each with exit code 0 |
| Look up a name | `blood map --sig 'std.tasks.*'`, `blood show NAME --docs` |
| Look up a rule | `blood guide list`, `blood guide TOPIC` |
| Find a package | `blood pkg search WORDS` before writing a reusable helper |

- `blood test` checks only the code that tests reach. Always run `blood check` too.
- `blood lint` exits with 0 when it has only advice and with 1 for a warning. Fix warnings; read advice.
- `blood test` exits with 2 when a filter matches nothing or a test is refused. Neither is a pass; read the `skipped` and `refused` counts too.
- The compiler lists every refusal with a fix hint. Read the whole message, fix the first cause, and run it again. A suggested fix that adds a capability or `.clone()` is a decision, not a formality.

## Needs, failures and services

1. Write rows after the return type, `-> T needs { .. } fails { .. }`, and keep them as small as the body. A row that grows in a diff is an interface change; say so in the review.
2. Keep logic free of `needs`. Read files, the clock and the environment at the edge and pass values in.
3. Put each outside system behind a `service` with its own failure type. Provide real layers with `provide { .. }` only in `main`, and test layers only in tests.
4. Fail with a named `struct` or `enum` that carries what the caller needs, such as a line number, not only a free-text message.
5. Name the failures that a `catch` expects. `catch { _ => 0 }` hides new failures when a callee changes; `blood lint` reports it as `silent_catch`. Translating every failure into your own (`catch { _ => fail .BadLine { line } }`) is fine.
6. `value ?? fallback` also hides the reason. Use it only where every reason means the same to the caller.
7. Map each failure to a message and a non-zero exit code in `main`.

```blood
/// Reads and parses one file.
pub fn load(path: str) -> Vec<Order> needs { std.sys.Fs } fails { std.sys.IoError, std.Malformed, Error } {
    parse_orders(std.sys.Fs.read_text(path)?)?
}
```

## Ownership and cost

- A plain parameter borrows, `mut` borrows with permission to change, and `move` takes ownership. Use `move` only when the function keeps or consumes the value.
- `.clone()` is a visible cost. When the compiler reports a borrow problem, first shorten the view or return an index; add `.clone()` when the copy is meant.
- Some calls clone without saying so: `Vec.get`, `Vec.find`, `Vec.filter`, `Map.get`. In hot code use `get_view`, `find_index` or `retain`.
- Mark handles and tokens that must be closed `linear`, so that forgetting to consume one is a compile error.
- A compile that passes does not prove memory safety in this release. Run `blood test --asan` in CI, and report a crash in safe code upstream in private.

## Traps, arithmetic and contracts

A trap is a bug, not a failure: it ends the program with exit code 101, no `catch` sees it, and **`defer` does not run**.

| Written | Traps when | For outside input use |
| --- | --- | --- |
| `v[i]` | The index is out of range | `v.get_view(i)`, which returns an `Option` |
| `s[a..b]` on text | It is out of range, or cuts a UTF-8 character | `std.text.get_view(s, a, b)`, which returns an `Option` |
| `a + b`, `a - b`, `a * b` | The result overflows, in release builds too | `checked_*`, or `wrapping_*` when wrapping is meant |
| `a / b`, `a % b` | The divisor is zero, or a signed `MIN` is divided by `-1` | `checked_div`, `checked_rem` |
| `a << n`, `a >> n` | `n` is at least the bit width | Validate `n` |
| `requires cond` | The caller breaks the rule | Validate and `fail` |
| `ensures { r => cond }` | The function breaks its promise | Nothing; this is your own bug |

- Integer conversions do **not** trap: `300` converted with `to_u8()` is 44. Compare outside input with the target's `MIN` and `MAX` first, and `fail` when it does not fit.
- `requires` and `ensures` are not proofs. The compiler refuses only calls whose arguments always break a `requires`; the rest is checked at run time. Test values at the edge of the rule, and test that the validation in front of it fails cleanly. (`ccs-rattle` covers a language that proves contracts.)
- Do not put cleanup that must happen, such as removing a lock file, only in `defer`. Make the next start recover from a leftover.
- `std.Map`, `std.Set` and `std.OrderedMap` hash without a random seed. Use `std.SecureMap` when keys come from users, files or the network (`ccs-secure-coding`).
- Hold secrets in `std.Redacted`, and call `expose` only where the value is used.

## Capabilities and foreign code

- Set `caps` in **every** `package.blood`, to the smallest list that works. Without it, a local package may use everything, and `blood new` leaves it out.
- `caps` limits what a package may provide and what its `main` may need. It does not limit a service that a caller passes in, and it is not an operating system sandbox.
- Grant a dependency only what `blood pkg add NAME --dry-run` lists, and record why it needs `.Net`, `.Process` or `.Fs`.
- `ffi`, `allow_ffi: true` and `std.Unsafe` switch the guarantees off: native code runs with all of the program's rights. Keep them in one small package, with a reviewer who knows the C side (`ccs-c`).
- Delete a `.blood/` folder that came with somebody else's repository as upstream's security policy asks. Since 0.0.23 the cache is in `~/.cache/blood` and that folder is ignored by default.

## Concurrency

- Start work inside `scope`, `all` or `race`, which join or cancel their children before they return.
- Bound parallel work: `scope(max_concurrency = N)`, or `std.tasks.for_n_bounded` for a limit known at run time.
- Put `with_timeout` around every wait on something outside the process, and handle `std.tasks.Timeout`. It cancels and then waits for the work, so work that ignores cancellation can outlast the limit: use the `_timeout` form of `Semaphore.acquire` and `Latch.wait`, and the C library's own timeout for foreign calls.
- Test timing with `std.tasks.Tasks.Deterministic` instead of real sleeps. Those tests run only on the VM: `--release` refuses them, and `--asan` and `--tsan` skip them. Tag them `@tag("vm")`, run release with `--skip-tag vm`, and cover shared-state code with a `std.tasks.PoolTasks` test under `--tsan` as well. See `ccs-concurrency-parallelism`.

## Style

- Write `pub` or `priv` on every item and struct field. A bare item is public today.
- Put a `///` comment on each public item: what it promises, not how it works.
- Files and functions `snake_case`, types `PascalCase`, tests in `NAME_tests.blood` next to `NAME.blood`.
- Name conversions by cost: `as_` borrows, `to_` copies, `into_` consumes, `from_` builds.
- Prefer an `enum` that cannot hold an impossible state to several `bool` fields.

## Testing

- Test each failure as well as success: `assert (try parse(..)) == .Err(.BadLine { line: 3 })`.
- Replace the outside world with layers: `std.sys.MemFs`, `std.sys.Random.Fixed`, `std.sys.Clock.Test`, or your own.
- Write a property test (`(seed: u64, mut tape: std.Tape)`) for parsers, arithmetic and round trips. The default is 8 seeds, so run `blood test --seeds 0:1000` or `--fuzz 30s` before a merge. Keep the replay token from a failure in the bug report, and add a plain test for the case.
- Break the code on purpose once, see the test fail, and restore it.
- Build and run the program itself. Tests do not cover `main`, its layers or its exit codes.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The compiler accepted it, so it is memory safe." | Upstream says that the checker still accepts some unsafe programs. Run the tests with `--asan`. |
| "It has contracts, so it is verified." | They are run-time checks. They only cover the inputs that you ran. |
| "`caps` is missing, but the code only reads one file." | Without `caps` nothing stops the next change from opening the network. |
| "The hint said to add `.clone()`." | A hint makes it compile. Check first whether a shorter borrow does. |
| "Tests are green, so I skipped `blood check`." | Code that no test reaches was never checked. |
| "It is only a patch release, so I will bump it." | Any release may break code before 1.0. Read `UPGRADE.md` first. |

## Review checklist

- [ ] The use is allowed, has an ADR, and pins `toolchain`; `package.lock` is committed if there are dependencies.
- [ ] Every `package.blood` sets `caps`, and each capability and grant has a reason.
- [ ] `blood check`, `blood lint`, `blood test`, `blood test --release` (with `--skip-tag vm` if there are VM tests) and `blood build` exited with 0 on the final text, with quoted output.
- [ ] `needs` and `fails` rows are minimal; real layers appear only in `main`.
- [ ] No catch-all hides a failure; outside input cannot reach a trap; untrusted keys use `std.SecureMap`.
- [ ] Failures, limits and one property are tested, and a planted fault was caught.
- [ ] The built program was run on good and bad input, and its exit codes were checked.
- [ ] No Blood cryptography or TLS protects real data; foreign code is isolated and reviewed.
