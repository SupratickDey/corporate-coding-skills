#!/usr/bin/env bash
# Run a command, keep its full output in a log file, and print only what decides the next step.
#
# Success: one status line plus the last few lines (where most tools print their summary).
# Failure: the whole output when it is short; otherwise the matching error lines and the tail,
# with the log path so the agent can read more. Failure detail is never dropped silently.
#
# Usage: bash run-quiet.sh [-n TAIL_LINES] [-m MAX_FULL_LINES] [-o LOG_FILE] -- COMMAND [ARGS...]
#   -n  lines of tail to print (default 5 on success, 40 on failure)
#   -m  print the complete output on failure when it has at most this many lines (default 200)
#   -o  log file path (default: a new file under ${TMPDIR:-/tmp})
# Exit code: the command's exit code (127 if it cannot be started, 2 for usage errors).
set -uo pipefail

tail_n=""
max_full=200
log=""

usage() {
  echo "usage: bash run-quiet.sh [-n TAIL_LINES] [-m MAX_FULL_LINES] [-o LOG_FILE] -- COMMAND [ARGS...]" >&2
  exit 2
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -n) [[ "${2:-}" =~ ^[0-9]+$ ]] || usage; tail_n=$2; shift 2 ;;
    -m) [[ "${2:-}" =~ ^[0-9]+$ ]] || usage; max_full=$2; shift 2 ;;
    -o) [[ -n "${2:-}" ]] || usage; log=$2; shift 2 ;;
    --) shift; break ;;
    *) usage ;;
  esac
done
[[ $# -gt 0 ]] || usage

if [[ -z "${log}" ]]; then
  log=$(mktemp "${TMPDIR:-/tmp}/run-quiet.XXXXXX") || { echo "run-quiet: cannot create log file" >&2; exit 2; }
fi
: > "${log}" || { echo "run-quiet: cannot write ${log}" >&2; exit 2; }

"$@" > "${log}" 2>&1
code=$?
lines=$(wc -l < "${log}" | tr -d ' ')

if [[ ${code} -eq 0 ]]; then
  echo "OK exit=0 lines=${lines} log=${log}"
  tail -n "${tail_n:-5}" "${log}"
  exit 0
fi

echo "FAIL exit=${code} lines=${lines} log=${log}"
if [[ ${lines} -le ${max_full} ]]; then
  cat "${log}"
else
  echo "--- matching error lines (first 60) ---"
  grep -n -i -E 'error|fail|exception|traceback|panic|assert|fatal|denied|not found|undefined|cannot' "${log}" | head -n 60
  echo "--- last ${tail_n:-40} lines ---"
  tail -n "${tail_n:-40}" "${log}"
  echo "--- full output: ${log} (read a range with sed -n 'START,ENDp') ---"
fi
exit "${code}"
