#!/usr/bin/env bash
# Run a command, keep its full output in a log file, and print only what decides the next step.
#
# Success: one status line plus the last few lines (where most tools print their summary).
# Failure: the whole output when it is short (in lines and bytes); otherwise the matching
# error lines and the tail, with the log path so the agent can read more. Failure detail is
# never dropped silently. Output is capped in bytes too, so one huge line or a progress bar
# redrawn with carriage returns cannot flood the context.
#
# Usage: bash run-quiet.sh [-n TAIL_LINES] [-m MAX_FULL_LINES] [-b MAX_FULL_BYTES] [-o LOG_FILE] -- COMMAND [ARGS...]
#   -n  lines of tail to print (default 5 on success, 40 on failure)
#   -m  print the complete output on failure when it has at most this many lines (default 200)
#   -b  ... and at most this many bytes (default 20000)
#   -o  log file path (default: a new file under ${TMPDIR:-/tmp})
# Stdin is passed through; add < /dev/null for commands that may prompt.
# Exit code: the command's exit code (126 or 127 if it cannot be started, 2 for usage errors).
set -uo pipefail

tail_n=""
max_full=200
max_bytes=20000
log=""

usage() {
  echo "usage: bash run-quiet.sh [-n TAIL_LINES] [-m MAX_FULL_LINES] [-b MAX_FULL_BYTES] [-o LOG_FILE] -- COMMAND [ARGS...]" >&2
  exit 2
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -n) [[ "${2:-}" =~ ^[0-9]+$ ]] || usage; tail_n=$2; shift 2 ;;
    -m) [[ "${2:-}" =~ ^[0-9]+$ ]] || usage; max_full=$2; shift 2 ;;
    -b) [[ "${2:-}" =~ ^[0-9]+$ ]] || usage; max_bytes=$2; shift 2 ;;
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

# Run the command in the background so a signal to this wrapper also stops the command.
# Background jobs get /dev/null as stdin unless it is redirected explicitly, so pass it through.
exec 3<&0
"$@" <&3 > "${log}" 2>&1 &
child=$!
trap 'kill "${child}" 2>/dev/null; wait "${child}" 2>/dev/null; echo "run-quiet: interrupted, partial log: ${log}" >&2; exit 130' INT TERM
wait "${child}"
code=$?
trap - INT TERM

lines=$(wc -l < "${log}" | tr -d ' ')
bytes=$(wc -c < "${log}" | tr -d ' ')

if [[ ${code} -eq 0 ]]; then
  echo "OK exit=0 lines=${lines} bytes=${bytes} log=${log}"
  tail -n "${tail_n:-5}" "${log}" | tail -c 2000
  echo
  exit 0
fi

echo "FAIL exit=${code} lines=${lines} bytes=${bytes} log=${log}"
if [[ ${lines} -le ${max_full} && ${bytes} -le ${max_bytes} ]]; then
  cat "${log}"
else
  echo "--- matching error lines (first 60, each cut at 400 characters) ---"
  grep -a -n -i -E 'error|fail|exception|traceback|panic|assert|fatal|denied|not found|undefined|cannot' "${log}" | cut -c1-400 | head -n 60
  echo "--- last ${tail_n:-40} lines (at most 8000 bytes) ---"
  tail -n "${tail_n:-40}" "${log}" | tail -c 8000
  echo
  echo "--- full output: ${log} (read a range with sed -n 'START,ENDp') ---"
fi
exit "${code}"
