# -*- coding: utf-8 -*-
# KWZ → MP4 変換  ローカルWebサーバー（Flask）
# 起動: python app.py  → ブラウザで http://127.0.0.1:5000

import io
import re
import uuid
import base64
import threading
import tempfile
import webbrowser
from pathlib import Path

from flask import Flask, request, jsonify, send_file, send_from_directory

import kwzconv

APP_DIR = Path(__file__).resolve().parent
WORK = Path(tempfile.gettempdir()) / "kwzweb"
UPLOAD = WORK / "upload"; UPLOAD.mkdir(parents=True, exist_ok=True)
OUTPUT = WORK / "output"; OUTPUT.mkdir(parents=True, exist_ok=True)

app = Flask(__name__, static_folder="static", static_url_path="")

# job_id -> {state, pct, name, out, error}
JOBS = {}


def safe_name(s, fallback):
    s = (s or "").strip()
    s = re.sub(r'[\\/:*?"<>|]', "_", s)
    return s or fallback


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/upload", methods=["POST"])
def upload():
    """kwzを受け取り、保存＆サムネを返す。"""
    out = []
    for f in request.files.getlist("files"):
        if not f.filename.lower().endswith(".kwz"):
            continue
        fid = uuid.uuid4().hex
        path = UPLOAD / f"{fid}.kwz"
        f.save(path)
        try:
            im = kwzconv.render_thumb(path)
            buf = io.BytesIO(); im.save(buf, "PNG")
            thumb = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        except Exception:
            thumb = ""
        stem = Path(f.filename).stem
        out.append({"id": fid, "filename": f.filename, "stem": stem, "thumb": thumb})
    return jsonify(out)


def _run_job(job_id, fid, name, aspect):
    j = JOBS[job_id]
    try:
        src = UPLOAD / f"{fid}.kwz"
        out = OUTPUT / f"{job_id}.mp4"
        kwzconv.convert(src, out, aspect,
                        frame_cb=lambda d, t: j.update(pct=int(d / t * 100) if t else 0))
        j.update(state="done", pct=100, out=str(out))
    except Exception as e:
        j.update(state="error", error=str(e)[:300])


@app.route("/api/convert", methods=["POST"])
def convert():
    data = request.get_json(force=True)
    fid = data.get("id");
    if not (UPLOAD / f"{fid}.kwz").exists():
        return jsonify({"error": "ファイルが見つかりません"}), 400
    name = safe_name(data.get("name"), data.get("stem") or "output")
    aspect = "16:9" if data.get("aspect") == "16:9" else "4:3"
    job_id = uuid.uuid4().hex
    JOBS[job_id] = {"state": "running", "pct": 0, "name": name, "out": None, "error": None}
    threading.Thread(target=_run_job, args=(job_id, fid, name, aspect), daemon=True).start()
    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def status(job_id):
    j = JOBS.get(job_id)
    if not j:
        return jsonify({"state": "error", "error": "不明なジョブ"}), 404
    res = {"state": j["state"], "pct": j["pct"]}
    if j["state"] == "done":
        res["url"] = f"/download/{job_id}"
        res["name"] = j["name"]
    if j["state"] == "error":
        res["error"] = j["error"]
    return jsonify(res)


@app.route("/download/<job_id>")
def download(job_id):
    j = JOBS.get(job_id)
    if not j or j["state"] != "done":
        return "not ready", 404
    return send_file(j["out"], as_attachment=True, download_name=f"{j['name']}.mp4")


if __name__ == "__main__":
    url = "http://127.0.0.1:5000"
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    print(f"\n=== KWZ→MP4 変換サーバー 起動 ===\nブラウザで {url} を開いてください\n（終了: このウィンドウで Ctrl+C）\n")
    app.run(host="127.0.0.1", port=5000, threaded=True)
