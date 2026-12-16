# -*- coding: utf-8 -*-
# KWZ → MP4 変換ロジック（Web版バックエンド共通）
# ・レイヤー深度対応（深度が小さいレイヤーを手前）
# ・枠消し(整数crop)＋リサイズ＋音声ミックスを1パス
# ・音声は -t で動画長に区切る（apad無限ハング対策）

import os
import wave
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import imageio_ffmpeg
from PIL import Image

from kwz import KWZParser, PALETTE

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
PAL = [bytes(c) for c in PALETTE]
PAL_ARR = np.array(PALETTE, dtype=np.uint8)
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def render_thumb(kwz_path, w=96, h=72) -> Image.Image:
    with open(kwz_path, "rb") as fp:
        p = KWZParser(fp)
        idx = getattr(p, "thumb_index", 0) or 0
        if idx >= p.frame_count:
            idx = 0
        colors = p.get_frame_palette(idx)
        img = np.empty((240, 320, 3), dtype=np.uint8)
        img[:] = PAL_ARR[colors[0]]
        layers = p.decode_frame(idx)
        depths = p.frame_meta[idx][4:7]
        idxmap = np.zeros((240, 320), dtype=np.uint8)
        for li in np.argsort(depths)[::-1]:
            idxmap[layers[li] == 1] = 1 + li * 2
            idxmap[layers[li] == 2] = 2 + li * 2
        for k in range(1, 7):
            img[idxmap == k] = PAL_ARR[colors[k]]
        return Image.fromarray(img).resize((w, h))


def _extract_wav(parser, out_wav):
    if not hasattr(parser, "track_lengths"):
        return False
    for tid in range(len(parser.track_lengths)):
        try:
            if parser.track_lengths[tid] <= 0:
                continue
            data = parser.get_audio_track(tid)
            if data is None or len(data) == 0:
                continue
            w = wave.open(str(out_wav), "wb")
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16364)
            w.writeframes(data.tobytes()); w.close()
            if Path(out_wav).exists() and Path(out_wav).stat().st_size > 44:
                return True
        except Exception:
            pass
    return False


def convert(kwz_path, out_mp4, aspect="4:3", frame_cb=None):
    """KWZ→最終MP4を1パスで出力。frame_cb(done,total)で進捗通知。"""
    kwz_path = Path(kwz_path); out_mp4 = Path(out_mp4)
    with open(kwz_path, "rb") as fp:
        parser = KWZParser(fp)
        fc = parser.frame_count
        fr = parser.framerate

        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "a.wav"
            has_audio = _extract_wav(parser, wav)

            final_scale = "scale=1280:960" if aspect == "4:3" else "scale=1280:720"
            vchain = ("scale=640:480:flags=neighbor,crop=620:451:10:14," + final_scale)

            cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x240",
                   "-r", str(fr), "-thread_queue_size", "600", "-i", "pipe:0"]
            if has_audio:
                cmd += ["-i", str(wav),
                        "-filter_complex", f"[0:v]{vchain}[v];[1:a]apad[a]",
                        "-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
            else:
                cmd += ["-vf", vchain]
            cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-preset", "veryfast", "-tune", "animation", "-threads", "0"]
            dur = fc / fr if fr else 0
            if dur > 0:
                cmd += ["-t", f"{dur:.3f}"]
            cmd += [str(out_mp4)]

            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                    creationflags=NO_WINDOW)
            image = np.zeros((240, 320), dtype="V3")
            step = max(1, fc // 50)
            try:
                for fi in range(fc):
                    colors = parser.get_frame_palette(fi)
                    image.fill(PAL[colors[0]])
                    layers = parser.decode_frame(fi)
                    depths = parser.frame_meta[fi][4:7]
                    for li in np.argsort(depths)[::-1]:
                        image[layers[li] == 1] = PAL[colors[1 + li * 2]]
                        image[layers[li] == 2] = PAL[colors[2 + li * 2]]
                    proc.stdin.write(image.tobytes())
                    if frame_cb and (fi % step == 0):
                        frame_cb(fi + 1, fc)
                proc.stdin.close()
            except Exception:
                try: proc.kill()
                except Exception: pass
                raise
            err = proc.stderr.read()
            proc.wait()
            if proc.returncode != 0:
                raise RuntimeError("ffmpeg: " + (err.decode("utf-8", "replace") if err else "")[:400])
            if frame_cb:
                frame_cb(fc, fc)
