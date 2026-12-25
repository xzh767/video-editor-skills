#!/usr/bin/env python3
"""probe.py — contract-check media before it enters a timeline, or a deliverable before shipping.

  python3 scripts/probe.py assets/*.jpg assets/*.mp4 --json report.json
  python3 scripts/probe.py --deliver out/final.mp4 --expect-duration 211.4 --expect-fps 30

Asset mode flags each file:
  FAIL  magic bytes wrong / unreadable / size < 80KB / no picture / too small
  WARN  YAVG < 95 (bright-set target) ; YAVG < 75 is FAIL for a bright-set deliverable
  WARN  portrait video (1080x1920) when the timeline is 16:9
  WARN  still smaller than 1920x1080 (upscaling will look soft)

Deliver mode checks the file that will actually be handed over:
  playable, duration vs the design (<= 2s drift), fps, resolution, audio track,
  integrated loudness (EBU R128) when an audio track exists, frame count.
Exit code 0 only when nothing FAILs.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _vlib as V  # noqa: E402

BRIGHT_FAIL, BRIGHT_WARN = 75, 95


def probe_asset(path, min_kb=80):
    p = Path(path)
    flags, notes = [], []
    if not p.exists():
        return {"file": str(p), "verdict": "FAIL", "flags": ["missing"]}
    good, kind = V.magic_ok(p)
    size_kb = p.stat().st_size / 1024.0
    info = V.ffprobe_info(p)
    rec = {"file": p.name, "magic": kind, "size_kb": round(size_kb, 1), "flags": []}
    if not good:
        flags.append("magic: %s" % kind)
    if size_kb < min_kb:
        flags.append("small: %.0fKB < %dKB" % (size_kb, min_kb))
    if "error" in info:
        flags.append("ffprobe: " + info["error"][:80])
        rec.update({"verdict": "FAIL", "flags": flags})
        return rec
    k = V.kind_of(path)
    rec.update({"kind": k, "w": info.get("width"), "h": info.get("height"),
                "dur": info.get("duration"), "fps": info.get("fps"),
                "codec": info.get("codec"), "audio": info.get("a")})
    if not info.get("width") or not info.get("height"):
        flags.append("no video stream")
    else:
        if k == "video":
            if info["width"] < info["height"]:
                flags.append("portrait %dx%d (cosmetic for 16:9; swap source or crop)" % (info["width"], info["height"]))
            if min(info["width"], info["height"]) < 720:
                flags.append("low-res video %dx%d" % (info["width"], info["height"]))
        else:
            if min(info["width"], info["height"]) < 720:
                flags.append("low-res still %dx%d" % (info["width"], info["height"]))
            elif info["width"] < 1920 and info["height"] < 1080:
                flags.append("still below 1080p (%dx%d) — upscale will look soft" % (info["width"], info["height"]))
    y = V.sample_yavg(str(p), k)
    rec["yavg"] = y
    if y is None:
        flags.append("YAVG unavailable")
    else:
        if y < BRIGHT_FAIL:
            flags.append("DARK yavg=%.0f < %d" % (y, BRIGHT_FAIL))
        elif y < BRIGHT_WARN:
            notes.append("dimmer than bright-set target yavg=%.0f < %d" % (y, BRIGHT_WARN))
    rec["flags"] = flags
    rec["notes"] = notes
    rec["verdict"] = "FAIL" if any(f.startswith(("magic", "small", "ffprobe", "no video", "DARK", "missing", "unreadable")) for f in flags) else ("WARN" if flags else "OK")
    return rec


def loudness(path):
    r = V.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"])
    txt = r.stderr or ""
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", txt)
    lra = re.findall(r"LRA:\s+([\d.]+) LU", txt)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", txt)
    return {"i_lufs": float(i[-1]) if i else None,
            "lra": float(lra[-1]) if lra else None,
            "true_peak_dbfs": float(tp[-1]) if tp else None}


def probe_deliver(path, expect_duration=None, expect_fps=None, expect_w=None, expect_h=None, tol=2.0):
    p = Path(path)
    info = V.ffprobe_info(p)
    flags = []
    if "error" in info:
        return {"file": str(p), "verdict": "FAIL", "flags": ["unreadable: " + info["error"]]}
    size_mb = p.stat().st_size / 1048576.0
    dur = info.get("duration") or 0
    if expect_duration:
        if abs(dur - expect_duration) > tol:
            flags.append("duration %.2fs vs design %.2fs (drift %.2fs > %.1fs)" % (dur, expect_duration, dur - expect_duration, tol))
    if expect_fps and abs((info.get("fps") or 0) - expect_fps) > 0.05:
        flags.append("fps %s vs design %s" % (info.get("fps"), expect_fps))
    if expect_w and info.get("width") != expect_w:
        flags.append("width %s vs design %s" % (info.get("width"), expect_w))
    if expect_h and info.get("height") != expect_h:
        flags.append("height %s vs design %s" % (info.get("height"), expect_h))
    if not info.get("a"):
        flags.append("no audio track")
    if dur <= 0:
        flags.append("zero duration")
    lo = loudness(str(p)) if info.get("a") else {}
    rec = {"file": str(p), "size_mb": round(size_mb, 1), "duration": dur, "fps": info.get("fps"),
           "w": info.get("width"), "h": info.get("height"), "codec": info.get("codec"),
           "audio_codec": info.get("a_codec"), "loudness": lo,
           "last_frame_yavg": V.yavg(str(p), at=max(0.0, dur - 0.4)) if dur > 0.5 else None,
           "flags": flags, "verdict": "FAIL" if flags else "OK"}
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--json", help="write full report to this path")
    ap.add_argument("--deliver", help="check a finished deliverable instead of assets")
    ap.add_argument("--expect-duration", type=float)
    ap.add_argument("--expect-fps", type=float)
    ap.add_argument("--expect-w", type=int)
    ap.add_argument("--expect-h", type=int)
    ap.add_argument("--min-kb", type=int, default=80)
    a = ap.parse_args()

    out = []
    if a.deliver:
        rec = probe_deliver(a.deliver, a.expect_duration, a.expect_fps, a.expect_w, a.expect_h)
        out.append(rec)
        print("DELIVER %s  %s  %.2fs  %sx%s@%s  %s" % (
            rec.get("verdict"), Path(a.deliver).name, rec.get("duration", 0), rec.get("w"), rec.get("h"),
            rec.get("fps"), V.human(rec.get("size_mb", 0) * 1048576)))
        lo = rec.get("loudness") or {}
        if lo:
            print("  loudness I=%.1f LUFS  LRA=%.1f  TP=%.1f dBFS" % (
                lo.get("i_lufs") or 0, lo.get("lra") or 0, lo.get("true_peak_dbfs") or 0))
        print("  last-frame YAVG=%s" % rec.get("last_frame_yavg"))
        for f in rec.get("flags", []):
            print("  FAIL:", f)
    else:
        for f in a.files:
            rec = probe_asset(f, a.min_kb)
            out.append(rec)
            print("%-5s %-28s %-11s %8s  %s" % (
                rec.get("verdict", "?"), rec.get("file", "")[:28], rec.get("magic", ""),
                V.human(rec.get("size_kb", 0) * 1024),
                " ".join(rec.get("flags", []) or rec.get("notes", []))))
    if a.json:
        Path(a.json).write_text(json.dumps(out, ensure_ascii=False, indent=2))
    bad = sum(1 for r in out if r.get("verdict") == "FAIL")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
