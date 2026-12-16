#!/usr/bin/env bash
# Headless JetBrains inspections for both IDEs, project profile Sightline.
# Usage: scripts/inspect.sh [output-root]   (default: .inspect-out/<timestamp>)
# Close any running PyCharm/WebStorm instance on this project first.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYCHARM_HOME="${PYCHARM_HOME:-$HOME/ide/pycharm-2026.3.1}"
WEBSTORM_HOME="${WEBSTORM_HOME:-$HOME/ide/WebStorm-263.8311.213}"
OUT="${1:-$ROOT/.inspect-out/$(date +%Y%m%d-%H%M%S)}"
PROFILE="$ROOT/.idea/inspectionProfiles/Sightline.xml"
mkdir -p "$OUT"
export DISPLAY="${DISPLAY:-:9}"
echo "PyCharm: pipeline sources -> $OUT/pycharm"
"$PYCHARM_HOME/bin/inspect.sh" "$ROOT" "$PROFILE" "$OUT/pycharm" -d "$ROOT/pipeline/src" -v2
echo "PyCharm: pipeline tests -> $OUT/pycharm-tests"
"$PYCHARM_HOME/bin/inspect.sh" "$ROOT" "$PROFILE" "$OUT/pycharm-tests" -d "$ROOT/pipeline/tests" -v2
echo "PyCharm: docs -> $OUT/pycharm-docs"
"$PYCHARM_HOME/bin/inspect.sh" "$ROOT" "$PROFILE" "$OUT/pycharm-docs" -d "$ROOT/docs" -v2
echo "WebStorm: first-party sources -> $OUT/webstorm"
"$WEBSTORM_HOME/bin/inspect.sh" "$ROOT" "$PROFILE" "$OUT/webstorm" -d "$ROOT/web/src" -v2
echo "WebStorm: web tests -> $OUT/webstorm-tests"
"$WEBSTORM_HOME/bin/inspect.sh" "$ROOT" "$PROFILE" "$OUT/webstorm-tests" -d "$ROOT/web/tests" -v2
echo "reports in $OUT"
