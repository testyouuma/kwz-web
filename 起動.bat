@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 初回だけ依存をインストール（既に入っていれば一瞬で終わる）
python -m pip install -q -r requirements.txt

rem サーバー起動（ブラウザも自動で開く）
python app.py
pause
