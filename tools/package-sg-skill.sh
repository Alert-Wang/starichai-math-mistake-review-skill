#!/bin/sh
# Package sg-math-mistake-review/ as a zip for claude.ai (Customize > Skills > Upload)
# or for the Claude API Skills endpoint (POST /v1/skills).
# Usage: sh tools/package-sg-skill.sh        -> dist/sg-math-mistake-review.zip
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="sg-math-mistake-review"
OUT="${ROOT}/dist/${NAME}.zip"

[ -f "${ROOT}/${NAME}/SKILL.md" ] || { echo "ERROR: ${NAME}/SKILL.md not found" >&2; exit 1; }

# The tests must pass before anything is packaged.
python3 -m unittest discover -s "${ROOT}/tests" >/dev/null 2>&1 || {
    echo "ERROR: tests failed; run: python3 -m unittest discover -s tests -v" >&2
    exit 1
}

mkdir -p "${ROOT}/dist"
rm -f "$OUT"
cd "$ROOT"
zip -qr "$OUT" "$NAME" -x "*/__pycache__/*" "*.pyc" "*/.DS_Store"
echo "Packaged: $OUT"
unzip -l "$OUT" | tail -n +4 | sed '$d' | sed '$d' | awk '{print "  " $4}'
