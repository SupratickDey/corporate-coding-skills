#!/usr/bin/env bash
# Write a review package for a commit range into the task scratchpad and print its path.
#
# The package holds the commit list, a stat summary and the full diff with ten lines of
# context, so a reviewer reads one file instead of re-deriving the diff, and the diff never
# passes through the orchestrator's context. Use the BASE recorded before the task started,
# never HEAD~1, which drops all but the last commit of a multi-commit task.
#
# Usage: bash review-package.sh [-C DIR] SCRATCH_DIR BASE HEAD
# Output file: SCRATCH_DIR/review-<base7>..<head7>.diff (one file per range, so a re-review
# after fixes gets a fresh file).
# Exit codes: 0 success, 2 usage or bad revision, 3 range is empty or HEAD is not after BASE.
set -euo pipefail

usage() {
  echo "usage: bash review-package.sh [-C DIR] SCRATCH_DIR BASE HEAD" >&2
  exit 2
}

if [[ "${1:-}" == "-C" ]]; then
  [[ -d "${2:-}" ]] || { echo "review-package: not a directory: ${2:-}" >&2; exit 2; }
  cd "$2"
  shift 2
fi
[[ $# -eq 3 ]] || usage

scratch=$1
base=$2
head=$3

[[ -d "${scratch}" && -w "${scratch}" ]] || { echo "review-package: scratchpad not found or not writable: ${scratch}" >&2; exit 2; }
git rev-parse --show-toplevel >/dev/null 2>&1 || { echo "review-package: not inside a git working tree" >&2; exit 2; }
git rev-parse --verify --quiet "${base}^{commit}" >/dev/null || { echo "review-package: bad BASE: ${base}" >&2; exit 2; }
git rev-parse --verify --quiet "${head}^{commit}" >/dev/null || { echo "review-package: bad HEAD: ${head}" >&2; exit 2; }

# A HEAD from the wrong branch gives an empty range or one not rooted at BASE; refuse both.
git merge-base --is-ancestor "${base}" "${head}" || { echo "review-package: HEAD is not a descendant of BASE: ${base}..${head}" >&2; exit 3; }
commits=$(git rev-list --count "${base}..${head}")
[[ "${commits}" -gt 0 ]] || { echo "review-package: empty commit range: ${base}..${head}" >&2; exit 3; }

out="${scratch}/review-$(git rev-parse --short "${base}")..$(git rev-parse --short "${head}").diff"
{
  echo "# Review package: ${base}..${head}"
  echo
  echo "## Commits"
  git log --format=medium "${base}..${head}"
  echo
  echo "## Files changed"
  git diff --stat "${base}..${head}"
  echo
  echo "## Diff"
  git diff -U10 "${base}..${head}"
} > "${out}"

echo "wrote ${out}: ${commits} commit(s), $(wc -c < "${out}" | tr -d ' ') bytes"
