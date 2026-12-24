#!/usr/bin/env bash
# Start Saving Plus on macOS / Linux:  ./run_mac_linux.sh
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
    echo "Setting up Saving Plus for the first time, please wait..."
    python3 -m venv .venv || { echo "Python 3.9+ with tkinter is needed (Linux: sudo apt install python3-tk python3-venv)"; exit 1; }
    .venv/bin/python -m pip install --quiet -r requirements.txt || exit 1
fi
exec .venv/bin/python main.py
