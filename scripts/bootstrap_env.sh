#!/usr/bin/env bash
set -euo pipefail

VENV_DIR="${1:-.venv}"
INSTALL_TEST_DEPS="${INSTALL_TEST_DEPS:-0}"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

python3 - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ is required")
PY

if [[ ! -d "$VENV_DIR" ]]; then
  echo "Creating virtual environment in $VENV_DIR..."
  python3 -m venv "$VENV_DIR"
fi

PYTHON_EXE="$VENV_DIR/bin/python"
if [[ ! -x "$PYTHON_EXE" ]]; then
  echo "Virtual environment Python not found at $PYTHON_EXE" >&2
  exit 1
fi

echo "Upgrading pip/setuptools/wheel..."
"$PYTHON_EXE" -m pip install --upgrade pip setuptools wheel

echo "Installing runtime dependencies..."
"$PYTHON_EXE" -m pip install -r requirements.txt

if [[ "$INSTALL_TEST_DEPS" == "1" ]]; then
  echo "Installing test dependencies..."
  "$PYTHON_EXE" -m pip install -r requirements.test.txt
fi

echo
echo "Environment ready."
echo "Activate with:"
echo "  source $VENV_DIR/bin/activate"
