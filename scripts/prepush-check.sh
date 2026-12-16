#!/usr/bin/env bash
# Pre-push guard: no data files tracked, no secrets anywhere in history.
# Usage: bash scripts/prepush-check.sh (from repo root, .env present)
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

fail=0

tracked_hits=$(git ls-files | grep -Ei '\.(zst|jsonl|parquet|sqlite|duckdb)$|stl-hackathon-2026-grid-starter' || true)
if [ -n "$tracked_hits" ]; then
  echo "FAIL: data files tracked:"; echo "$tracked_hits"; fail=1
fi

if ! git check-ignore -q .env; then
  echo "FAIL: .env is not git-ignored"; fail=1
fi

if [ -f .env ]; then
  while IFS='=' read -r name value; do
    case "$name" in ''|\#*) continue;; esac
    [ -z "$value" ] && continue
    if git log --all -p --no-color | grep -qF -- "$value"; then
      echo "FAIL: value of $name found in git history"; fail=1
    fi
    if git grep -I -qF -- "$value" -- . 2>/dev/null; then
      echo "FAIL: value of $name found in tracked files"; fail=1
    fi
  done < .env
fi

if git ls-files -z | xargs -0 grep -lP '\x{2014}' 2>/dev/null | grep -q .; then
  echo "FAIL: em dash found in tracked files:"
  git ls-files -z | xargs -0 grep -lP '\x{2014}' || true
  fail=1
fi

if [ "$fail" -eq 0 ]; then echo "prepush-check: OK"; fi
exit $fail