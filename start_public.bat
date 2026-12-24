@echo off
rem Starts Saving Plus AND shares it on the internet with a Cloudflare tunnel.
cd /d "%~dp0"
python -m pip install -r requirements-web.txt
rem Optional: only people who know this word can create an account. Edit or delete the next line.
rem set SAVING_PLUS_INVITE_CODE=change-me
rem set GEMINI_API_KEY=your-key   (free key from aistudio.google.com; turns on the AI Assistant tab)
start "Saving Plus server" cmd /k python server.py
timeout /t 3 >nul
echo Look for the https://....trycloudflare.com link below. That is your public address.
cloudflared tunnel --url http://localhost:5000
pause
