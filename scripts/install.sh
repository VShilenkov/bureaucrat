#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPOSITORY_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"

if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v python >/dev/null 2>&1; then
    PYTHON=python
else
    echo "Python 3 was not found. Install Python 3 and rerun this script." >&2
    exit 1
fi

"$PYTHON" -m pip install --upgrade pip
"$PYTHON" -m pip install --upgrade "$REPOSITORY_DIR"
