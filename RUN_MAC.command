#!/bin/bash
set -eu
cd "$(dirname "$0")"

py=''
for candidate in "${P2_PYTHON:-}" "$PWD/.venv/bin/python" "$HOME/.venvs/p2-motion-py312/bin/python" python3.12 python3; do
  [ -n "$candidate" ] || continue
  if "$candidate" -c 'import sys, numpy; sys.exit(0 if sys.version_info >= (3, 11) and numpy.__version__ == "2.3.5" else 1)' >/dev/null 2>&1; then
    py=$candidate
    break
  fi
done

if [ "${1:-}" = --probe ]; then
  [ -n "$py" ] || exit 3
  printf '%s\n' "$py"
  exit 0
fi
if [ -z "$py" ]; then
  echo 'Do testów potrzebny jest Python 3.11+ z NumPy 2.3.5. Instrukcja przygotowania środowiska jest w README_PL.md.' >&2
  exit 3
fi

export PYTHONDONTWRITEBYTECODE=1
mkdir -p outputs
target=$(mktemp -d "$PWD/outputs/run-XXXXXXXX")
"$py" -m unittest discover -s tests -v
"$py" examples/roles.py > "$target/roles.txt"
"$py" tools/evidence.py > "$target/archived_statistics.json"
"$py" -m p2 demo --out "$target/demo"
"$py" tools/verify_demo.py "$target/demo/summary.json"
echo "Wyniki: $target"
