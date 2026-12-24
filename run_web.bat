@echo off
cd /d "%~dp0"
python -m pip install -r requirements-web.txt
python server.py
pause
