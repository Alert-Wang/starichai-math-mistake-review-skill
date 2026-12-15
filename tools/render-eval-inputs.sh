#!/bin/sh
# Render the evaluation "worksheet photos" (evals/sg/inputs/*.html) to PNG with headless Chrome.
# Usage: sh tools/render-eval-inputs.sh [output-dir]   (default: evals/sg/inputs)
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IN="${ROOT}/evals/sg/inputs"
OUT="${1:-$IN}"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
[ -x "$CHROME" ] || { echo "ERROR: Chrome not found; set CHROME=/path/to/chrome" >&2; exit 1; }
mkdir -p "$OUT"
for f in "$IN"/*.html; do
    name="$(basename "$f" .html)"
    "$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=840,720 \
        --screenshot="$OUT/$name.png" "file://$f" >/dev/null 2>&1
    [ -s "$OUT/$name.png" ] || { echo "ERROR: failed to render $name" >&2; exit 1; }
    echo "rendered $OUT/$name.png"
done
