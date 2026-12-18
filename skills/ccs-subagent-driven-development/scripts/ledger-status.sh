#!/usr/bin/env bash
# Summarise a task ledger in a few lines so the orchestrator does not re-read the whole file.
#
# Ledger lines it understands (see references/briefs-and-ledger.md):
#   Plan: <path>                      Start commit: <sha>
#   Task N: pending - <name>          Task N: base <sha>, dispatched (...)
#   Task N: review - ...              Task N: fix round R/5 (...)
#   Task N: minor (deferred): ...     Task N: complete (...)
#   Task N: drift - <what>            Ruling: ...
# A task is complete once it has a "complete" line, pending while it has only "pending"
# lines, and in progress otherwise. Deferred-minor lines do not change a task's state.
#
# Usage: bash ledger-status.sh SCRATCH_DIR [TAIL_LINES]
# Exit codes: 0 success, 2 usage error or missing ledger.
set -euo pipefail

[[ $# -ge 1 && $# -le 2 ]] || { echo "usage: bash ledger-status.sh SCRATCH_DIR [TAIL_LINES]" >&2; exit 2; }
ledger="$1/ledger.md"
tail_n=${2:-3}
[[ "${tail_n}" =~ ^[0-9]+$ ]] || { echo "ledger-status: TAIL_LINES must be a number" >&2; exit 2; }
[[ -f "${ledger}" ]] || { echo "ledger-status: no ledger at ${ledger}" >&2; exit 2; }

awk '
  /^Plan:/ { plan = $0 }
  /^Ruling:/ { rulings++ }
  /\(deferred\)/ { deferred++ }
  /parked/ { parked++ }
  /^Task +[0-9]+ *:/ {
    n = $0; sub(/^Task +/, "", n); sub(/ *:.*/, "", n)
    if (!(n in state)) { order[++count] = n; state[n] = "pending" }
    line = $0; sub(/^Task +[0-9]+ *: */, "", line)
    if (line ~ /^complete/) { state[n] = "complete" }
    else if (line ~ /^pending/) { if (!(n in name)) { name[n] = line; sub(/^pending - /, "", name[n]) } }
    else if (line !~ /^minor/ && state[n] != "complete") { state[n] = "in progress"; last[n] = line }
  }
  END {
    for (i = 1; i <= count; i++) { s = state[order[i]]; tally[s]++ }
    if (plan != "") print plan
    printf "Tasks: %d complete, %d in progress, %d pending (of %d)\n", tally["complete"], tally["in progress"], tally["pending"], count
    for (i = 1; i <= count; i++) { n = order[i]; if (state[n] == "in progress") printf "In progress: Task %s - %s\n", n, last[n] }
    for (i = 1; i <= count; i++) { n = order[i]; if (state[n] == "pending") { printf "Next pending: Task %s - %s\n", n, name[n]; break } }
    printf "Rulings: %d, deferred minors: %d, parked lines: %d\n", rulings, deferred, parked
  }
' "${ledger}"
echo "Last ${tail_n} ledger lines:"
tail -n "${tail_n}" "${ledger}"
[[ -z "$(tail -c 1 "${ledger}")" ]] || echo
