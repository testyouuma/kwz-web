#!/bin/bash
# 初回のみ: chmod +x 起動_mac.command
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt
python3 app.py
