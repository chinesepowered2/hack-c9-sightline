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

secret_patterns=$(mktemp)
trap 'rm -f "$secret_patterns"' EXIT
if [ -f .env ]; then
  while IFS='=' read -r name value; do
    case "$name" in ''|\#*) continue;; esac
    [ -z "$value" ] && continue
    printf '%s\n' "$value" >> "$secret_patterns"
    if git log --all -p --no-color | grep -cF -- "$value" >/dev/null; then
      echo "FAIL: value of $name found in git history"; fail=1
    fi
    if git grep -I -qF -- "$value" -- . 2>/dev/null; then
      echo "FAIL: value of $name found in tracked files"; fail=1
    fi
  done < .env
fi

emdash_hits=""
while IFS= read -r -d '' f; do
  case "$f" in
    *.gz)
      if gzip -dc -- "$f" | grep -cP '\x{2014}' >/dev/null; then emdash_hits+="$f"$'\n'; fi
      if [ -s "$secret_patterns" ] && gzip -dc -- "$f" | grep -cFf "$secret_patterns" >/dev/null; then
        echo "FAIL: secret value found in decoded $f"; fail=1
      fi
      ;;
    *)
      if grep -qP '\x{2014}' -- "$f" 2>/dev/null; then emdash_hits+="$f"$'\n'; fi
      ;;
  esac
done < <(git ls-files -z)
if [ -n "$emdash_hits" ]; then
  echo "FAIL: em dash found in tracked files (gzip scanned decoded):"
  printf '%s' "$emdash_hits"
  fail=1
fi

if [ "$fail" -eq 0 ]; then echo "prepush-check: OK"; fi
exit $fail