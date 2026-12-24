@echo off
rem Builds dist\SavingPlus.exe - a single file you can give to anyone (no Python needed).
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv || goto :failed
)
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt pyinstaller || goto :failed
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed --onefile ^
    --name SavingPlus --icon assets\icon.ico --add-data "assets;assets" ^
    --collect-all customtkinter main.py || goto :failed
echo.
echo Done!  Your app is: dist\SavingPlus.exe
echo (Optional installer: open installer.iss with Inno Setup and press Compile.)
pause
exit /b 0

:failed
echo.
echo Build failed. Make sure Python 3.9+ is installed and you are online.
pause
exit /b 1
