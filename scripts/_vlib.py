#!/usr/bin/env python3
"""Shared helpers for the video-editor-skills scripts.

Zero third-party dependencies: Python 3 stdlib + ffmpeg/ffprobe on PATH.
Everything here is deliberately small so a school laptop can run it.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}

FONT_CANDIDATES = [
    # env override first
    os.environ.get("VIDEO_FONT", ""),
    # project-local bundled font
    os.environ.get("VIDEO_FONT_DIR", ""),
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "~/.local/share/fonts/NotoSansSC.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyh.ttf",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
]


def run(cmd, timeout=None, check=False):
    """Run a command (list). Returns CompletedProcess with text output."""
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        sys.stderr.write("command failed: %s\n%s\n" % (" ".join(cmd), r.stderr[-2000:]))
        raise SystemExit(1)
    return r


def find_font(explicit=None):
    """Locate a CJK-capable font. Returns path or None."""
    if explicit and Path(explicit).exists():
        return explicit
    for c in FONT_CANDIDATES:
        if not c:
            continue
        p = Path(os.path.expanduser(c))
        if p.is_dir():
            for f in sorted(p.iterdir()):
                if f.suffix.lower() in (".ttf", ".otf", ".ttc"):
                    return str(f)
            continue
        if p.exists():
            return str(p)
    # last resort: ask fc-list
    r = run(["fc-list", ":lang=zh", "file"])
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout.splitlines()[0].split(":")[0].strip()
    return None


def kind_of(path):
    ext = Path(path).suffix.lower()
    if ext in IMAGE_EXT:
        return "image"
    if ext in VIDEO_EXT:
        return "video"
    return "other"


def magic_ok(path):
    """Sniff magic bytes so a .jpg that is really an HTML error page is caught."""
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return False, "unreadable"
    if head.startswith(b"\xff\xd8\xff"):
        return True, "jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return True, "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return True, "webp"
    if head[:4] == b"RIFF" and head[8:12] in (b"AVI ", b"WAVE"):
        return True, "riff"
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return True, "mp4"
    if head[:4] == b"\x1aE\xdf\xa3":
        return True, "webm/mkv"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return True, "gif"
    if head.lstrip()[:1] in (b"<", b"{", b"["):
        return False, "looks like text/html/json, not media"
    return False, "unknown magic %r" % head[:8]


def ffprobe_info(path):
    """Return basic stream facts for an image or video."""
    args = ["ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(path)]
    r = run(args)
    if r.returncode != 0:
        return {"error": r.stderr.strip()[:300]}
    try:
        d = json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        return {"error": "ffprobe json parse failed"}
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    out = {"format": d.get("format", {}).get("format_name", ""), "a": a is not None}
    try:
        out["duration"] = round(float(d.get("format", {}).get("duration") or 0), 3)
    except (TypeError, ValueError):
        out["duration"] = 0.0
    if v:
        out.update({
            "width": int(v.get("width") or 0),
            "height": int(v.get("height") or 0),
            "codec": v.get("codec_name", ""),
            "pix_fmt": v.get("pix_fmt", ""),
            "fps": _frac(v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/0"),
            "nb_frames": int(v.get("nb_frames") or 0) if str(v.get("nb_frames", "")).isdigit() else 0,
        })
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(float(sd["rotation"]))
        if not rot and v.get("tags", {}).get("rotate"):
            rot = int(float(v["tags"]["rotate"]))
        out["rotation"] = rot
        if abs(rot) in (90, 270):
            out["width"], out["height"] = out["height"], out["width"]
        if a:
            out["a_codec"] = a.get("codec_name", "")
            out["a_channels"] = int(a.get("channels") or 0)
    return out


def _frac(s):
    try:
        n, dd = s.split("/")
        return round(float(n) / float(dd or 1), 3) if float(dd or 1) else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def yavg(path, at=None):
    """Mean luma (0-255) of one frame (or the frame at `at` seconds). signalstats."""
    vf = "signalstats,metadata=print:file=-"
    args = ["ffmpeg", "-v", "error", "-hide_banner"]
    if at is not None:
        args += ["-ss", "%.3f" % at]
    args += ["-i", str(path), "-frames:v", "1", "-vf", vf, "-f", "null", "-"]
    r = run(args)
    m = re.search(r"signalstats\.YAVG=([\d.]+)", r.stdout or "")
    return round(float(m.group(1)), 1) if m else None


def sample_yavg(path, kind, points=3):
    """Average YAVG across `points` evenly spaced frames (videos) or the single frame."""
    if kind != "video":
        return yavg(path)
    info = ffprobe_info(path)
    dur = info.get("duration") or 0
    if dur <= 0:
        return yavg(path)
    vals = []
    for i in range(points):
        t = dur * (i + 0.5) / points
        v = yavg(path, at=t)
        if v is not None:
            vals.append(v)
    return round(sum(vals) / len(vals), 1) if vals else None


def grab_frame(path, kind, at, out_png, width=None, height=None):
    """Write one frame (mid-frame for videos) to out_png, optionally cover-cropped."""
    args = ["ffmpeg", "-v", "error", "-y"]
    if kind == "video":
        args += ["-ss", "%.3f" % max(0.0, at)]
    args += ["-i", str(path), "-frames:v", "1"]
    vf = []
    if width and height:
        vf.append("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (width, height, width, height))
    if vf:
        args += ["-vf", ",".join(vf)]
    args += [str(out_png)]
    r = run(args)
    return r.returncode == 0 and Path(out_png).exists()


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return "%.1f%s" % (n, u)
        n /= 1024
    return "%.1fGB" % n
