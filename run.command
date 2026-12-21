#!/bin/sh
# Double-click on macOS, or run with sh on Linux.
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --disable-pip-version-check --no-cache-dir -q -r requirements.txt
.venv/bin/python -m unittest discover -s tests
.venv/bin/python pipeline.py
