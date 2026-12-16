# KWZ → MP4 変換（ローカルWebサーバー版）

Flipnote Studio 3D の `.kwz` を MP4 に変換する、ブラウザで使えるローカルツール。
サーバーは自分のPCの中だけで動き、ファイルは外部にアップロードされません。

## 特長
- ブラウザUI：kwzをドラッグ＆ドロップ → サムネで確認 → 出力名を付けて変換
- 複数ファイル一括・進捗バー付き
- レイヤー深度対応（うごメモ準拠の重ね順）／枠消し／音声ミックス
- ffmpeg同梱（`imageio-ffmpeg`）なので別途インストール不要

## 使い方

### Windows
`起動.bat` をダブルクリック（初回だけ依存を自動インストール→サーバー起動→ブラウザが開く）

### Mac / Linux
```bash
chmod +x 起動_mac.command   # 初回だけ
./起動_mac.command
```
または手動で：
```bash
pip install -r requirements.txt
python app.py
```
→ ブラウザで http://127.0.0.1:5000 を開く

## 必要なもの
- Python 3.9+（Windowsは「Add to PATH」にチェックして入れる）
- 依存は `requirements.txt`（flask / numpy / pillow / imageio-ffmpeg）を自動インストール

## 仕組み
- `app.py` … Flaskサーバー（アップロード受け取り・変換ジョブ・ダウンロード）
- `kwzconv.py` … 変換ロジック（kwz→mp4）
- `kwz.py` … kwzパーサー
- `static/index.html` … ブラウザUI
- 入出力の一時ファイルはOSのテンポラリに作られます（`download` で保存）
