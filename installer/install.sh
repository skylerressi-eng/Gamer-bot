#!/usr/bin/env bash
# GamerBot Linux/macOS installer.
# Creates a .venv, installs deps, and prints how to launch.
set -euo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$HERE"

if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is required but not found on PATH." >&2
    exit 1
fi

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment in .venv ..."
    python3 -m venv .venv
fi

# shellcheck disable=SC1091
. .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -e .

cat <<'EOF'

GamerBot is installed.

Launch the GUI:
    . .venv/bin/activate && gamerbot

Run a profile headless:
    . .venv/bin/activate && gamerbot --headless diablo_arpg

Build a standalone binary:
    . .venv/bin/activate && python installer/build_installer.py

Panic key while running: F12.
EOF
