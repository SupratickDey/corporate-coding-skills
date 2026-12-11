#!/usr/bin/env bash
# Fails when docs/stats.json or the README statistics block is out of date.
# Run before every commit (including checkpoints); CI and the release workflow run it too.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/build_stats.py --no-png >/dev/null
if ! git diff --quiet -- docs/stats.json README.md; then
  echo "Statistics were stale and have been regenerated. Review and stage docs/stats.json and README.md, then commit again." >&2
  git --no-pager diff --stat -- docs/stats.json README.md >&2
  exit 1
fi
