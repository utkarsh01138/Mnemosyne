#!/usr/bin/env bash
# Project Mnemosyne v2 Launcher (Linux/macOS)
cd "$(dirname "$0")"

echo "================================================================"
echo "  Project Mnemosyne v2 — Personal Time Tracking Engine"
echo "================================================================"

if [ -f "venv/bin/python" ]; then
    PYTHON_BIN="venv/bin/python"
elif [ -f ".venv/bin/python" ]; then
    PYTHON_BIN=".venv/bin/python"
elif command -v python3 &>/dev/null; then
    PYTHON_BIN="python3"
else
    PYTHON_BIN="python"
fi

$PYTHON_BIN run.py "$@"

