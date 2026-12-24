#!/usr/bin/env bash
# Builds dist/SavingPlus for this operating system (Windows users: use build_exe.bat)
cd "$(dirname "$0")"
python3 -m pip install -r requirements-desktop.txt
python3 -m PyInstaller --noconfirm --clean --onefile --name SavingPlus \
  --add-data "saving_plus/web/templates:saving_plus/web/templates" \
  --add-data "saving_plus/web/static:saving_plus/web/static" \
  --add-data "assets:assets" \
  --hidden-import waitress \
  desktop_app.py
echo "Done: dist/SavingPlus"
