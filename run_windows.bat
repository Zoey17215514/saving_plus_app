@echo off
rem Double-click to start Saving Plus. The first run sets itself up (needs internet once).
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Setting up Saving Plus for the first time, please wait...
    %PY% -m venv .venv || goto :nopython
    ".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
    ".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt || goto :failed
)
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0

:nopython
echo.
echo Python 3.9 or newer is needed. Install it from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" in the installer, then run this file again.
pause
exit /b 1

:failed
echo.
echo Could not install the required package. Check your internet connection and try again.
pause
exit /b 1
