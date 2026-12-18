---
name: ccs-bash
description: Bash and POSIX shell standard - strict mode, quoting, ShellCheck, shfmt, traps, safe temp files. Use when writing or reviewing shell scripts.
---

# Bash and Shell Standard

Shell is glue: excellent for orchestrating commands, terrible for logic. Keep scripts short, strict and safe. The Google Shell Style Guide and ShellCheck are the foundation.

## When to use shell

- Use shell for: small wrappers, CI steps, bootstrap and install scripts, orchestrating CLI tools.
- Switch to Python or Go when a script exceeds about 100 lines, needs data structures beyond simple arrays, parses JSON or structured text extensively, needs robust error handling or unit tests, or must run on Windows.

## Baseline

| Concern | Standard |
| --- | --- |
| Shebang | `#!/usr/bin/env bash` for bash scripts; `#!/bin/sh` only for strictly POSIX scripts |
| Bash version | 4.4+ required (`inherit_errexit`); current upstream is 5.3; macOS ships 3.2, so install newer bash or stay POSIX for portable scripts |
| Lint | ShellCheck with zero warnings, version pinned in CI or pre-commit (disable specific checks inline only with a reason) |
| Format | `shfmt -i 2 -ci -bn` |
| Tests | bats-core for non-trivial scripts |
| File naming | `kebab-case.sh`, executable bit set, no extension for user-facing CLIs on PATH |

## Script template

```bash
#!/usr/bin/env bash
#
# rotate-logs.sh - Compress and prune application logs older than N days.
#
# Usage: rotate-logs.sh [-d days] [-n] <log_dir>

set -Eeuo pipefail
IFS=$'\n\t'
if ((BASH_VERSINFO[0] < 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 4))); then
  printf 'bash 4.4 or newer is required (found %s)\n' "${BASH_VERSION}" >&2
  exit 1
fi
shopt -s inherit_errexit

readonly SCRIPT_NAME="${0##*/}"
readonly DEFAULT_DAYS=14

log()  { local level="$1"; shift; printf '%s [%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${level}" "$(IFS=' '; printf '%s' "$*")" >&2; }
info() { log INFO "$@"; }
err()  { log ERROR "$@"; }
die()  { err "$@"; exit 1; }

usage() {
  cat <<EOF
Usage: ${SCRIPT_NAME} [-d days] [-n] <log_dir>
  -d days   Delete compressed logs older than this many days (default ${DEFAULT_DAYS})
  -n        Dry run: print actions without executing
  -h        Show help
EOF
}

cleanup() {
  local exit_code=$?
  [[ -n "${tmp_dir:-}" && -d "${tmp_dir}" ]] && rm -rf -- "${tmp_dir}"
  exit "${exit_code}"
}
trap cleanup EXIT
trap 'err "failed at line ${LINENO}: ${BASH_COMMAND}"' ERR

main() {
  local days="${DEFAULT_DAYS}" dry_run=false opt
  while getopts ':d:nh' opt; do
    case "${opt}" in
      d) days="${OPTARG}" ;;
      n) dry_run=true ;;
      h) usage; exit 0 ;;
      :) die "option -${OPTARG} requires an argument" ;;
      *) usage; exit 2 ;;
    esac
  done
  shift $((OPTIND - 1))
  [[ $# -eq 1 ]] || { usage; exit 2; }

  local log_dir="$1"
  [[ -d "${log_dir}" ]] || die "not a directory: ${log_dir}"
  [[ "${days}" =~ ^[0-9]+$ ]] || die "days must be a non-negative integer: ${days}"

  tmp_dir="$(mktemp -d)"

  info "compressing logs in ${log_dir}"
  find "${log_dir}" -type f -name '*.log' -mtime +0 -print0 |
    while IFS= read -r -d '' file; do
      if [[ "${dry_run}" == true ]]; then info "would gzip ${file}"; else gzip -- "${file}"; fi
    done

  info "pruning compressed logs older than ${days} days"
  if [[ "${dry_run}" == true ]]; then
    find "${log_dir}" -type f -name '*.log.gz' -mtime +"${days}" -print
  else
    find "${log_dir}" -type f -name '*.log.gz' -mtime +"${days}" -delete
  fi
}

main "$@"
```

## Strict mode and errors

- `set -Eeuo pipefail` at the top: exit on errors (`-e`), on unset variables (`-u`), on failures anywhere in a pipeline (`pipefail`), and propagate `ERR` traps into functions (`-E`).
- Know the `set -e` gaps: it is disabled in conditions (`if cmd`, `cmd || true`, `cmd && ...`) and in command substitutions in older bash without `inherit_errexit`. Check critical commands explicitly.
- Declare then assign when the command can fail: `local out; out=$(cmd)`. `local out=$(cmd)` returns the status of `local`, so `set -e` never sees the failure (ShellCheck SC2155).
- `trap cleanup EXIT` for temporary resources; `trap ... ERR` for diagnostics.
- Exit codes: `0` success, `1` general failure, `2` usage error; document others.
- Errors and logs go to stderr; only program output goes to stdout.
- Unattended scripts (cron, CI jobs shipped to a log platform) emit JSON lines per `ccs-logging` (for example `jq -cn --arg level "${level}" --arg message "$(IFS=' '; printf '%s' "$*")" '{level: $level, message: $message}'`); the text `log()` in the template is for interactive tools.

## Quoting and variables

- **Quote every expansion**: `"${var}"`, `"$@"`, `"$(cmd)"`. Unquoted variables split on whitespace and expand globs.
- Use `"$@"` to pass arguments through, never `$*` or unquoted `$@`.
- Braces for clarity: `"${var}"`; defaults with `"${var:-default}"`; required with `"${var:?must be set}"`.
- `local` for function variables; `readonly` for constants; `UPPER_SNAKE` for exported environment variables and constants, `lower_snake` for locals.
- Arrays for lists of arguments: `args=(--verbose --output "${out}")` then `cmd "${args[@]}"`.
- `[[ ... ]]` for tests in bash (no word splitting, supports regex); `(( ... ))` for arithmetic.
- `$(...)` for command substitution, never backticks.
- `printf` instead of `echo` for anything other than fixed strings.

## Files and commands

- Temporary files with `mktemp`/`mktemp -d`, cleaned in an EXIT trap. Never predictable names in `/tmp`.
- Iterate over files with `find -print0 | while IFS= read -r -d ''` or globs with `nullglob`; never parse `ls`.
- `--` before file arguments to stop option parsing (`rm -- "${file}"`).
- Guard destructive commands: validate variables are non-empty before `rm -rf "${dir:?}/"`; prefer moving to a trash location for user data; dry-run flags for scripts that delete or modify.
- Check that required tools exist: `command -v jq >/dev/null || die "jq is required"`.
- Use `jq` for JSON and `yq` for YAML; do not parse them with `grep`/`sed`.
- Make scripts idempotent: safe to run twice (check before create, `mkdir -p`, `ln -sfn`, `install`).
- Set timeouts on network calls (`curl --fail --silent --show-error --max-time 30 --retry 3`).

## Portability

- GNU vs BSD differences (`sed -i`, `date`, `readlink -f`, `grep -P`, `stat`) break scripts on macOS. Either target bash on Linux only (document it) or use portable constructs.
- Use `#!/bin/sh` only if you avoid bashisms (`[[`, arrays, `local` is widely supported but not POSIX); check with `shellcheck -s sh` (it reports `[[` as SC3010) and test with `dash`.

## Security

- Never `eval` untrusted input; avoid `eval` entirely if possible.
- Never build commands by string concatenation; use arrays.
- Validate inputs with patterns (`[[ "${name}" =~ ^[a-z0-9-]+$ ]]`).
- Do not put secrets on command lines (visible in `ps` and shell history); pass via environment variables or files with restricted permissions (`umask 077`), and never `set -x` while secrets are in scope.
- Do not `curl | bash` from the internet in production paths; download, verify checksum or signature, then execute.
- Use absolute paths or a controlled `PATH` in privileged scripts; avoid running as root unless required.

## Makefiles and CI steps

- Makefile recipes: `SHELL := bash` and `.SHELLFLAGS := -eu -o pipefail -c`; `.PHONY` targets; keep logic in scripts, call them from make.
- CI `run:` steps longer than a few lines move into versioned scripts that can be run locally.
- Dockerfile `RUN` chains with `set -eux;` and `&&`, cleaning package caches in the same layer.

## Testing

- bats-core tests for scripts with logic: argument parsing, error paths, dry-run output.
- ShellCheck and shfmt in pre-commit and CI.

```bash
#!/usr/bin/env bats

@test "fails with usage error when no directory given" {
  run ./rotate-logs.sh
  [ "$status" -eq 2 ]
  [[ "$output" == *"Usage:"* ]] || false
}
```

## Review checklist

- [ ] Correct shebang; `set -Eeuo pipefail`; ShellCheck and shfmt clean; no `local x=$(cmd)` for fallible commands.
- [ ] All expansions quoted; arrays for argument lists; `local` in functions.
- [ ] Inputs validated; usage message; meaningful exit codes; logs to stderr.
- [ ] Temporary files via `mktemp` with EXIT trap; destructive operations guarded with dry run.
- [ ] No `eval`, no secrets on command lines, no parsing `ls`, JSON via `jq`.
- [ ] Script under about 100 lines or rewritten in a proper language.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Quoting is noisy." | Unquoted variables break on spaces and can delete the wrong files. Quote everything. |
| "It is only a quick script." | Quick scripts run in CI and production for years. ShellCheck takes seconds. |
| "`set -e` catches everything." | It has well-known gaps. Check critical commands explicitly. |
