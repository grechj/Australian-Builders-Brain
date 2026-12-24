#!/usr/bin/env bash
# Give the skills a Python with python-docx, openpyxl, PyYAML and pdfplumber.
# Builds a private environment in the plugin's data folder (kept across plugin
# updates) the first time, and again only when requirements_runtime.txt changes
# or its Python stops working. Installs only the versions listed there, from PyPI.
#
# Says nothing when all is well. Otherwise prints, in plain words, what's wrong
# and what to do, and exits 1. Usage: setup_python.sh [data folder]
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA="${1:-${CLAUDE_PLUGIN_DATA:-}}"
REQS="$ROOT/hooks/requirements_runtime.txt"
NEEDS='import docx, openpyxl, pdfplumber, yaml'

if [ -z "$DATA" ]; then
  python3 -c "$NEEDS" >/dev/null 2>&1 && exit 0
  echo "The Python packages are missing. Run: python3 -m pip install -r requirements.txt"
  exit 1
fi

VENV="$DATA/venv"
cmp -s "$REQS" "$VENV/.requirements.txt" && "$VENV/bin/python" -c "" 2>/dev/null && exit 0

GET_PYTHON="Install Python 3 from python.org/downloads, then start a new session."
# On a Mac without Apple's developer tools, /usr/bin/python3 only opens an install window.
if ! command -v python3 >/dev/null 2>&1 ||
   { [ "$(uname)" = Darwin ] && [ "$(command -v python3)" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; }; then
  echo "Python isn't installed on this computer. $GET_PYTHON"
  exit 1
fi
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
  echo "The Python on this computer is too old. $GET_PYTHON"
  exit 1
fi

# Build beside the old one and swap it in, so a failed or interrupted build leaves nothing half made.
NEW="$DATA/venv_new_$$"
trap 'rm -rf "$NEW"' EXIT
mkdir -p "$DATA"
if python3 -m venv "$NEW" >/dev/null 2>&1 &&
   "$NEW/bin/python" -m pip install --quiet --disable-pip-version-check --retries 1 -r "$REQS" >/dev/null 2>&1 &&
   cp "$REQS" "$NEW/.requirements.txt"; then
  rm -rf "$VENV"
  mv "$NEW" "$VENV"
  exit 0
fi
python3 -c "$NEEDS" >/dev/null 2>&1 && exit 0
echo "The document tools couldn't be downloaded. Check the internet connection (some work networks block pypi.org), then start a new session."
exit 1
