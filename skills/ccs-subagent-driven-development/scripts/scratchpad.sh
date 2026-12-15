#!/usr/bin/env bash
# Create, or reuse, the git-ignored scratchpad for one task and print its absolute path.
#
# Layout: <repo-root>/.agent-scratch/<task-slug>/ holding the ledger, briefs, reports and
# review packages for that task. Every subagent works in the same checkout and reads and
# writes files here, so no agent needs its own clone or worktree.
#
# The directory lives in the working tree rather than under .git/ because some agent tools
# refuse writes under .git/. A self-ignoring .gitignore keeps it out of git status and out
# of commits without editing any tracked file.
#
# Usage: bash scratchpad.sh [-C DIR] TASK_SLUG
#   TASK_SLUG  lowercase letters, digits and hyphens, 1 to 63 characters (for example proj-123-export)
#   -C DIR     run as if started in DIR, like git -C
# Exit codes: 0 success, 2 usage or environment error.
set -euo pipefail

usage() {
  echo "usage: bash scratchpad.sh [-C DIR] TASK_SLUG" >&2
  exit 2
}

if [[ "${1:-}" == "-C" ]]; then
  [[ -d "${2:-}" ]] || { echo "scratchpad: not a directory: ${2:-}" >&2; exit 2; }
  cd "$2"
  shift 2
fi
[[ $# -eq 1 ]] || usage

slug=$1
if [[ ! "${slug}" =~ ^[a-z0-9][a-z0-9-]{0,62}$ ]]; then
  echo "scratchpad: invalid task slug '${slug}' (use lowercase letters, digits and hyphens, 1 to 63 characters)" >&2
  exit 2
fi

if ! root=$(git rev-parse --show-toplevel 2>&1); then
  # Show git's own reason (for example "dubious ownership"), not a generic message.
  echo "scratchpad: git cannot use this directory: $(printf '%s\n' "${root}" | head -n 1)" >&2
  exit 2
fi
base="${root}/.agent-scratch"
dir="${base}/${slug}"

mkdir -p -- "${dir}"
[[ -w "${dir}" ]] || { echo "scratchpad: ${dir} is not writable" >&2; exit 2; }

# Create-only, and safe when two agents start at once: noclobber makes the second write fail quietly.
(set -C; printf '*\n' > "${base}/.gitignore") 2>/dev/null || true

if [[ -f "${dir}/ledger.md" ]]; then
  echo "scratchpad: existing ledger found; resume from ${dir}/ledger.md" >&2
else
  branch=$(git -C "${root}" branch --show-current 2>/dev/null || true)
  head=$(git -C "${root}" rev-parse --short HEAD 2>/dev/null || echo "unborn")
  (set -C; printf '# Ledger: %s\n\nStarted %s on branch %s at %s.\n\n' \
    "${slug}" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${branch:-detached}" "${head}" > "${dir}/ledger.md") 2>/dev/null || true
fi

printf '%s\n' "${dir}"
