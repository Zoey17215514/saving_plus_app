#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 -m pip install -r requirements-web.txt
python3 server.py
