#!/usr/bin/env bash
# Project Mnemosyne v2 Launcher (Linux/macOS)
cd "$(dirname "$(readlink -f "$0")")"

# Subcommand: stop
if [ "$1" = "stop" ]; then
    PID=$(pgrep -f "run\.py" || true)
    if [ -z "$PID" ]; then
        PID=$(ss -lptn 'sport = :8050' 2>/dev/null | grep -o 'pid=[0-9]*' | cut -d= -f2 | head -n1 || true)
    fi
    if [ -n "$PID" ]; then
        echo "Stopping Project Mnemosyne (PID: $PID)..."
        kill -15 $PID 2>/dev/null || true
        sleep 1
        if kill -0 $PID 2>/dev/null; then
            kill -9 $PID 2>/dev/null || true
        fi
        echo "Mnemosyne server stopped."
    else
        echo "Mnemosyne is not running."
    fi
    exit 0
fi

# Subcommand: status
if [ "$1" = "status" ]; then
    PID=$(pgrep -f "run\.py" || true)
    if [ -z "$PID" ]; then
        PID=$(ss -lptn 'sport = :8050' 2>/dev/null | grep -o 'pid=[0-9]*' | cut -d= -f2 | head -n1 || true)
    fi
    if [ -n "$PID" ]; then
        echo "Project Mnemosyne: RUNNING (PID: $PID, http://localhost:8050)"
    else
        echo "Project Mnemosyne: STOPPED"
    fi
    exit 0
fi

# Subcommand: setup / install
if [ "$1" = "setup" ] || [ "$1" = "install" ]; then
    if [ -f "venv/bin/python" ]; then
        PYTHON_BIN="venv/bin/python"
    elif [ -f ".venv/bin/python" ]; then
        PYTHON_BIN=".venv/bin/python"
    elif command -v python3 &>/dev/null; then
        PYTHON_BIN="python3"
    else
        PYTHON_BIN="python"
    fi
    shift
    $PYTHON_BIN setup.py "$@"
    exit 0
fi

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

if [ "$1" = "desktop" ]; then
    shift
    set -- --desktop "$@"
fi

$PYTHON_BIN run.py "$@"

