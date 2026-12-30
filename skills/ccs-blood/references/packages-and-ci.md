# Blood packages, foreign code and CI

Checked against Blood 0.0.27. The official text is `blood guide packages`, `blood guide ffi` and `blood guide upgrading`.

## Manifest

```blood
Package {
    name: "orders"
    entry: "orders.main"
    toolchain: "0.0.27"
    caps: [.Fs, .Env, .Stdio, .Random]
    deps: [Dep { name: "csv", source: .Blood }]
}
```

- `toolchain` goes in the root manifest: `workspace.blood` if there is one, otherwise `package.blood`. If that version is not installed, `blood` exits with 2 in CI and under an agent instead of downloading it.
- `caps` takes `.Fs`, `.Net`, `.Process`, `.Env`, `.Stdio`, `.Tty`, `.Clock`, `.Random`, `.Db` and `.Scheduler`. `blood new` does not write `caps`, so add it at once. Use `caps: []` for a pure library. What only tests need goes in `test_caps`.
- A workspace needs `caps` in each member, because one member does not limit another.
- Commit `package.lock`. Do not commit `.blood/`; `blood new` ignores it for you.

## Dependencies

There is no central registry. `source: .Blood` means a package from the Blood repository at the tag of your compiler. Anything else is a Git repository.

1. Run `blood pkg search WORDS`, then `blood pkg add NAME --dry-run`.
2. If the package needs host access, the command changes nothing, exits with 3 and prints the exact `caps` and `Grant` entries. Read them as a permission request. For `http` they include files, the network and processes.
3. Copy the entries by hand, each with a comment that says why.
4. Pin a third-party package to a full commit SHA, not to a branch. The lock file records the commit and a BLAKE3 hash. Review its source, licence and `ffi` use first (`ccs-secure-coding`).
5. `.Blood` packages follow the compiler's tag, so an upgrade must also update the lock file (see Upgrades).

A fetched package gets no host access until you grant it. `allow_ffi: true` is different: it trusts the package's native code with everything that your process can do.

## Foreign code

- Use one package per C library. List exact symbols in `Ffi { symbols: [..] }`; avoid a trailing `*`.
- Prebuilt archives need `https` and a `sha256`. Take the hash from the vendor, not from the file that you just downloaded.
- Mark a service `shareable` only if the C library documents that it is thread safe.
- Blood frees a buffer after its last use, even if C still holds the pointer. Keep it alive until C has finished.
- Turn a C error code into a `fails` type at the border, and give the rest of the program a safe wrapper.
- Run these tests with `--asan`, and in a separate run with `--ubsan` if the package has C sources.

## CI

GitHub Actions, with upstream's own action pinned to the commit of tag `v0.0.27`. It reads `toolchain` from the manifest and supports macOS arm64 and Linux x86-64.

```yaml
name: blood
on:
  pull_request:
  push:
    branches: [main]
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
permissions:
  contents: read
jobs:
  gate:
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@<full-commit-sha> # v7
        with:
          persist-credentials: false
      - uses: anomalyco/blood/.github/actions/setup-blood@635fdfc3b31d20361847ba01d5da6d3fd8193937 # v0.0.27
      - run: blood pkg fetch
      - run: blood --frozen check
      - run: blood --frozen lint
      - run: blood --frozen test
      - run: blood --frozen test --release --skip-tag vm
      - run: blood --frozen test --asan
      - run: blood --frozen build orders.main -o ./orders
      - run: ./orders testdata/good.csv
      - run: if ./orders testdata/missing.csv; then exit 1; fi
```

- `--asan` and `--tsan` need Clang's runtime library. On Ubuntu with Clang 18 that is the package `libclang-rt-18-dev`; without it every test is refused.
- `--skip-tag vm` leaves out tests that need virtual time, which only the default run supports.
- `--frozen` refuses to change the lock file or to download anything, so `blood pkg fetch` runs first. Leave that step out when there is no `package.lock`.
- Do not pass the action's `token` input on a shared or self-hosted runner: it signs `gh` in and leaves it signed in.
- Do not set `BLOOD_TOOLCHAIN_AUTO=1` in CI. It would hide a missing pin update.
- Release binaries need AVX2 on x86-64. For older machines build with `BLOOD_CPU=generic`, and test that build.

## Upgrades

Work in a pull request of its own. Replace `X.Y.Z` with the new version. The prefix matters: without it the old pin selects the old compiler.

1. Run `blood toolchain install X.Y.Z`. Read `share/migrations/UPGRADE.md` and `api-diff.txt` in its folder, and give the agent its version of the official skill.
2. On a clean branch run `BLOOD_TOOLCHAIN=X.Y.Z blood pkg update` if there is a `package.lock`, and commit it. `blood rewrite` refuses a stale lock file or an unclean tree.
3. Preview with `BLOOD_TOOLCHAIN=X.Y.Z blood rewrite --to X.Y.Z`, then repeat it with `--apply`. This also moves the `toolchain` pin.
4. Run the whole gate, review the rewritten code like any other change, and update the action's commit in CI.

## Build cache and logs

- Checked and built results are cached outside the project, in `~/.cache/blood`. Do not share that cache between people or trust levels, or restore it from an untrusted CI job.
- `~/.blood/calls.jsonl` exists only if somebody sets `BLOOD_CALLS`. It records arguments, paths and the host name, so do not turn it on where arguments carry secrets.
