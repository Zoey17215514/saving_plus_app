@echo off
rem Builds ONE file: dist\SavingPlus.exe  (people only need that file)
rem Use Python 3.12 or 3.13 for the build (newer versions may not work with pywebview yet).
cd /d "%~dp0"
python -m pip install -r requirements-desktop.txt
python -m PyInstaller --noconfirm --clean --onefile --windowed --name SavingPlus ^
  --icon assets\icon.ico ^
  --add-data "saving_plus\web\templates;saving_plus\web\templates" ^
  --add-data "saving_plus\web\static;saving_plus\web\static" ^
  --add-data "assets;assets" ^
  --hidden-import waitress --collect-submodules webview ^
  desktop_app.py
echo.
echo Done: dist\SavingPlus.exe
pause
