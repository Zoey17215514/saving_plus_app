#!/usr/bin/env bash
# Starts Saving Plus AND shares it on the internet with a Cloudflare tunnel.
cd "$(dirname "$0")"
python3 -m pip install -r requirements-web.txt
# Optional: only people who know this word can create an account.
# export SAVING_PLUS_INVITE_CODE=change-me
# export GEMINI_API_KEY=your-key   # free key from aistudio.google.com; turns on the AI Assistant tab
python3 server.py &
SERVER=$!
trap 'kill $SERVER' EXIT
sleep 3
echo "Look for the https://....trycloudflare.com link below. That is your public address."
cloudflared tunnel --url http://localhost:5000
