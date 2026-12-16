#!/usr/bin/env bash
# Headless JetBrains formatter using the project code style (Sightline).
# Usage: scripts/format.sh pycharm <path>...   |   scripts/format.sh webstorm <path>...
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IDE="${1:?usage: format.sh pycharm|webstorm <path>...}"
shift
case "$IDE" in
  pycharm)
    IDE_HOME="${PYCHARM_HOME:-$HOME/ide/pycharm-2026.3.1}"
    MASK="*.py,*.pyi"
    ;;
  webstorm)
    IDE_HOME="${WEBSTORM_HOME:-$HOME/ide/WebStorm-263.8311.213}"
    MASK="*.ts,*.tsx,*.css,*.html"
    ;;
  *)
    echo "unknown ide: $IDE" >&2
    exit 2
    ;;
esac
STYLE="$(mktemp --suffix=.xml)"
trap 'rm -f "$STYLE"' EXIT
sed -n '/<code_scheme/,/<\/code_scheme>/p' "$ROOT/.idea/codeStyles/Project.xml" > "$STYLE"
export DISPLAY="${DISPLAY:-:9}"
"$IDE_HOME/bin/format.sh" -r -s "$STYLE" -m "$MASK" "$@"
