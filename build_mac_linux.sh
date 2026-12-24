#!/usr/bin/env bash
# Builds a standalone app in dist/ for the system you run it on.
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] || python3 -m venv .venv || exit 1
.venv/bin/python -m pip install --quiet -r requirements.txt pyinstaller || exit 1
.venv/bin/python -m PyInstaller --noconfirm --clean --windowed --onefile \
    --name SavingPlus --icon assets/icon.png --add-data "assets:assets" \
    --collect-all customtkinter main.py || exit 1
echo "Done! Your app is in dist/"
