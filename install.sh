#!/bin/sh
# Installs the libraries in venv/, then: ./venv/bin/python main.py
set -e
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
"$PYTHON" -c 'import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 13))' || {
    echo "Python 3.11 to 3.13 is needed. Choose one with: PYTHON=python3.12 ./install.sh"
    exit 1
}
"$PYTHON" -m venv venv
./venv/bin/python -m pip install --quiet -r requirements.txt
echo "Done. Play with: ./venv/bin/python main.py"
