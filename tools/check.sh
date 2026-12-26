#!/bin/bash
# Checks the manual: structure, then every Kotlin example and the result it claims.
# usage: tools/check.sh [--fill] [chapter.md...]     --fill writes observed values where the text has "// => ?"
set -euo pipefail
T=$(cd "$(dirname "$0")" && pwd); cd "$T/.."
"$T/setup.sh"; export JAVA_HOME=$T/.work/jdk
fill=(); [ "${1:-}" = --fill ] && { fill=(--fill); shift; }
if [ $# -gt 0 ]; then exec python3 "$T/examples.py" "${fill[@]}" "$T/side" "$@"; fi
python3 "$T/structure.py"
cp CHEATSHEET.md "$T/.work/out/99-cheatsheet.md"
python3 "$T/examples.py" "${fill[@]}" "$T/side" docs/*.md "$T/.work/out/99-cheatsheet.md"
