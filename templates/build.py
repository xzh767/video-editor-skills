#!/usr/bin/env python3
"""build.py — render a music-synced photo/video slideshow (stage backdrop, lyric MV, event reel)
from timeline.json. Stdlib-only Python + ffmpeg: edit the JSON, run `python3 build.py`.

Project layout (the folder this script's parent is):
  timeline.json          the edit decision list (see templates/timeline.json)
  assets/photos/  assets/video/  assets/gen/  assets/audio/  assets/fonts/
  out/                   intermediate segments (hash-named, auto-invalidated) + final

Stages
  1. render each scene -> out/seg_<id>_<hash>.mp4
       photo:/gen:  still + Ken-Burns zoompan (source pre-scaled 1.125x so zoom stays sharp)
       video:       real clip, -stream_loop, NO Ken-Burns (it already moves)
       text         dim + optional scrim, then an animated title card (fade-in + rise)
     Cache key hashes the scene spec + asset bytes + global params, so editing build.py,
     timeline or an asset re-renders exactly the affected scenes (stale-cache bug impossible).
  2. combine -> hard-cut concat, or xfade dissolve with half-overlap extension so the total
     length still equals the song; optional subtitle burn-in (subs_ass, needs libass).
  3. mux audio (reference track or the real accompaniment), -c:v copy -shortest.

Run it in the background for 1080p 30+ scenes (~50 s/scene single-threaded; the script
renders scenes in parallel and skips cached ones).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJ = Path(__file__).resolve().parent
ROOT = PROJ.parent
OUT = PROJ / "out"
OUT.mkdir(exist_ok=True)
for d in ("photos", "video", "gen", "audio", "fonts"):
    (ROOT / "assets" / d).mkdir(parents=True, exist_ok=True)

FONT_CANDIDATES = [
    os.environ.get("VIDEO_FONT", ""),
    str(ROOT / "assets/fonts/NotoSansSC.ttf"),
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    str(Path.home() / ".local/share/fonts/NotoSansSC.ttf"),
    "/System/Library/Fonts/PingFang.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
]
FONT = next((c for c in FONT_CANDIDATES if c and Path(c).exists()), None)
if not FONT:
    raise SystemExit("No CJK font. Put one at assets/fonts/NotoSansSC.ttf or set VIDEO_FONT.")


def sh(cmd, timeout=None, quiet=False):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        print("CMD FAILED:\n%s\n%s" % (str(cmd)[-400:], r.stderr[-1200:]), flush=True)
        raise SystemExit(1)
    return r


def ffprobe_duration(p):
    r = sh(["ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(p)])
    try:
        return float((r.stdout or "0").strip() or 0)
    except ValueError:
        return 0.0


def asset_path(spec):
    kind, name = spec.split(":", 1)
    base = {"photo": ROOT / "assets/photos", "video": ROOT / "assets/video",
            "gen": ROOT / "assets/gen"}[kind]
    for ext in (".jpg", ".jpeg", ".png", ".mp4", ".mov"):
        p = base / (name + ext)
        if p.exists():
            return p
    raise SystemExit("asset missing: " + spec)


STATS = OUT / "asset_stats.json"
_ystats = json.loads(STATS.read_text()) if STATS.exists() else {}


def asset_yavg(path):
    key = str(path)
    if key not in _ystats:
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", key, "-frames:v", "1",
                            "-vf", "signalstats,metadata=print:file=-", "-f", "null", "-"],
                           capture_output=True, text=True)
        m = re.search(r"signalstats\.YAVG=([\d.]+)", r.stdout or "")
        _ystats[key] = round(float(m.group(1)), 1) if m else 0.0
        STATS.write_text(json.dumps(_ystats))
    return _ystats[key]


def units(s):
    return sum(0.3 if c == " " else (0.55 if ord(c) < 128 else 1.0) for c in s)


def kb_filter(preset, frames, W, H, HEAD, FPS):
    step = 0.12 / max(1, frames)
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if preset == "in":
        z = "min(1+%.6f*on,1.12)" % step
    elif preset == "out":
        z = "max(1.12-%.6f*on,1.0)" % step
    elif "panr" in preset or "panl" in preset:
        z = "1.10"
        maxx = HEAD[0] - HEAD[0] / 1.10
        sx = maxx / max(1, frames)
        cx = "%.6f*on" % sx if "panr" in preset else "(%.4f)-%.6f*on" % (maxx, sx)
    else:
        z = "min(1+%.6f*on,1.06)" % (0.06 / max(1, frames))
    return "zoompan=z='%s':x='%s':y='%s':d=1:s=%dx%d:fps=%d" % (z, cx, cy, W, H, FPS)


def text_filters(text, style, W, H):
    """Animated title card: fade-in 0.7 s + slight rise, optional thin accent rule.
    drawbox has NO text_w/text_h variables -> all positions are pre-computed numbers."""
    spaced = len(text) <= 4 and not text.isdigit()
    label = " ".join(list(text)) if spaced else text
    fs = int(H * (0.26 if text.isdigit() else 0.30))
    if "size" in style:
        fs = int(H * float(style["size"]))
    # auto-shrink if the label would exceed 82 % of the width
    maxw = W * 0.82
    while fs > 24 and units(label) * fs > maxw:
        fs -= 4
    col = style.get("color", "0xFFF6E5")
    a = "min(1,t/0.7)"
    aligned = style.get("align", "center")
    y = "(%d/2-text_h/2)+16*(1-min(1,t/0.7))" % H
    x = "(w-text_w)/2" if aligned == "center" else str(int(W * 0.06))
    out = ["drawtext=fontfile=%s:text='%s':fontcolor=%s:fontsize=%d:x='%s':y='%s':alpha='%s':"
           "shadowcolor=black@0.55:shadowx=4:shadowy=5" % (
               FONT.replace(":", r"\:"), label, col, fs, x, y, a)]
    rule = style.get("rule")
    if rule:
        rw, rh = int(W * 0.12), 3
        ry = int(H / 2 - fs / 2 - 34) if rule == "top" else int(H / 2 + fs / 2 + 34)
        out.append("drawbox=x='(w-%d)/2':y=%d:w=%d:h=%d:color=%s@0.85:t=fill:enable='gte(t,0.5)'" % (rw, ry, rw, rh, col))
    return out


def scrim_box(label, fs, W, H, alpha):
    bw = int(min(W * 0.92, units(label) * fs + fs * 1.2))
    bh = int(fs * 1.5)
    return "drawbox=x=%d:y=%d:w=%d:h=%d:color=black@%.2f:t=fill" % (
        (W - bw) // 2, int(H / 2 - bh / 2), bw, bh, alpha)


def scene_hash(sc, i, TL, W, H, FPS):
    key = {"i": i, "sc": sc, "W": W, "H": H, "FPS": FPS, "T": TL.get("crossfade_s", 0),
           "song": max(s["end"] for s in TL["scenes"]), "font": FONT,
           "build": Path(__file__).stat().st_mtime}
    try:
        p = asset_path(sc["asset"])
        key["asset"] = [p.name, p.stat().st_size, p.stat().st_mtime]
    except SystemExit:
        pass
    return hashlib.md5(json.dumps(key, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def render_scene(i, sc, TL, W, H, FPS, T):
    sid = sc.get("id", "%02d" % i)
    h = scene_hash(sc, i, TL, W, H, FPS)
    outp = OUT / ("seg_%s_%s.mp4" % (sid, h))
    if outp.exists() and outp.stat().st_size > 0:
        return outp
    for old in OUT.glob("seg_%s_*.mp4" % sid):
        old.unlink(missing_ok=True)
    song = max(s["end"] for s in TL["scenes"])
    kind, _name = sc["asset"].split(":", 1)
    ap = asset_path(sc["asset"])
    # half-overlap extension keeps the FINAL length equal to the song after (N-1) xfades
    rs = max(0.0, sc["start"] - (T / 2 if i > 0 else 0))
    re_ = min(song, sc["end"] + (T / 2 if i < len(TL["scenes"]) - 1 else 0))
    dur = round(re_ - rs, 3)
    frames = max(1, int(round(dur * FPS)))
    HEAD = (int(W * 1.125), int(H * 1.125))
    vf = []
    if kind == "video":
        seek = int(rs) % max(1, int(dur))
        inp = '-stream_loop -1 -ss %d -i "%s" -t %.3f' % (seek, ap, dur)
        vf.append("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,fps=%d" % (W, H, W, H, FPS))
    else:
        inp = '-loop 1 -framerate %d -i "%s" -t %.3f' % (FPS, ap, dur)
        vf.append("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (HEAD[0], HEAD[1], HEAD[0], HEAD[1]))
        vf.append(kb_filter(sc.get("kb", "in"), frames, W, H, HEAD, FPS))
    if sc.get("text"):
        style = sc.get("style", {})
        label = " ".join(list(sc["text"])) if (len(sc["text"]) <= 4 and not sc["text"].isdigit()) else sc["text"]
        fs = int(H * float(style.get("size", 0.26 if sc["text"].isdigit() else 0.30)))
        yavg = asset_yavg(ap)
        scrim = style.get("scrim")
        if scrim is None:
            scrim = 0.32 if yavg >= 110 else 0.0
        vf.append("eq=brightness=-0.10:saturation=0.92")
        if scrim > 0:
            vf.append(scrim_box(label, fs, W, H, scrim))
        vf += text_filters(sc["text"], style, W, H)
    vf.append("format=yuv420p,setsar=1")
    cmd = ('ffmpeg -v error -y %s -vf "%s" -r %d -c:v libx264 -crf 19 -preset veryfast '
           '-pix_fmt yuv420p "%s"' % (inp, ",".join(vf), FPS, outp))
    t0 = time.time()
    sh(cmd)
    print("  scene %s %-18s %6.1f-%6.1fs%s  (%.0fs)" % (
        sid, sc["asset"], rs, re_, ("  card='%s'" % sc["text"]) if sc.get("text") else "", time.time() - t0), flush=True)
    return outp


def combine(segs, TL, W, H, FPS, T):
    subs_ass = TL.get("subs_ass")
    subs = None
    if subs_ass:
        sp = (ROOT / subs_ass).resolve() if not Path(subs_ass).is_absolute() else Path(subs_ass)
        if not sp.exists():
            raise SystemExit("subs_ass not found: %s" % sp)
        sub_f = "subtitles='%s':fontsdir='%s'" % (str(sp).replace(":", r"\:"), str((ROOT / "assets/fonts").resolve()).replace(":", r"\:"))
        band = float(TL.get("subs_band", 0.0) or 0.0)
        if band > 0:
            # translucent band behind the subtitle strip: white type on bright footage is invisible
            # even with a halo (measured on 245-luma gradients) — the band is what makes it read.
            bh = int(H * 0.18)   # tall enough to cover glyphs sitting on the 7 % margin
            by = H - bh if TL.get("subs_pos", "bottom") == "bottom" else 0
            sub_f = "drawbox=x=0:y=%d:w=%d:h=%d:color=black@%.2f:t=fill,%s" % (by, W, bh, band, sub_f)
        subs = sub_f
    vout = OUT / "video.mp4"
    if T <= 0:
        lst = OUT / "concat.txt"
        lst.write_text("".join("file '%s'\n" % s.resolve() for s in segs))
        vf = "-vf \"%s\"" % subs if subs else ""
        if subs:
            sh('ffmpeg -v error -y -f concat -safe 0 -i "%s" %s -r %d -c:v libx264 -crf 19 -preset veryfast '
               '-pix_fmt yuv420p "%s"' % (lst, vf, FPS, vout))
        else:
            sh('ffmpeg -v error -y -f concat -safe 0 -i "%s" -c:v libx264 -crf 19 -preset veryfast '
               '-pix_fmt yuv420p "%s"' % (lst, vout))
        return vout
    durs = [ffprobe_duration(s) for s in segs]
    inp = " ".join('-i "%s"' % s for s in segs)
    chain, acc, prev = [], "0:v", durs[0]
    for k in range(1, len(segs)):
        off = round(prev - T, 3)
        nxt = "v%d" % k
        chain.append("[%s][%d:v]xfade=transition=fade:duration=%.3f:offset=%.3f[%s]" % (acc, k, T, off, nxt))
        acc, prev = nxt, prev + durs[k] - T
    if subs:
        chain.append("[%s]%s[vout]" % (acc, subs))
        acc = "vout"
    sh('ffmpeg -v error -y %s -filter_complex "%s" -map "[%s]" -r %d -c:v libx264 -crf 19 -preset veryfast '
       '-pix_fmt yuv420p "%s"' % (inp, ";".join(chain), acc, FPS, vout))
    return vout


def main():
    TL = json.loads((PROJ / "timeline.json").read_text(encoding="utf-8"))
    W, H, FPS = TL.get("width", 1920), TL.get("height", 1080), TL.get("fps", 30)
    T = float(TL.get("crossfade_s", 0.0))
    scenes = TL["scenes"]
    only = [s for s in sys.argv[1:]] if len(sys.argv) > 1 else None
    wanted = [(i, sc) for i, sc in enumerate(scenes) if (not only or sc.get("id", "%02d" % i) in only)]

    audio = TL.get("audio", "assets/audio/ref.mp3")
    apath = Path(audio) if Path(audio).is_absolute() else ROOT / audio
    if not apath.exists() and not only:
        raise SystemExit("audio missing: %s" % apath)

    print("building %d scene(s) at %dx%d@%d  xfade=%.2fs  workers=%d" % (
        len(wanted), W, H, FPS, T, min(4, (os.cpu_count() or 2))), flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 2)) as ex:
        futs = {ex.submit(render_scene, i, sc, TL, W, H, FPS, T): (i, sc) for i, sc in wanted}
        segs_map = {}
        for f in futs:
            i, sc = futs[f]
            segs_map[i] = f.result()
    if only:
        print("partial build done (%.0fs); run without scene ids to combine" % (time.time() - t0))
        return
    segs = [segs_map[i] for i in range(len(scenes))]
    print("combining %d segments..." % len(segs), flush=True)
    video = combine(segs, TL, W, H, FPS, T)
    final = OUT / TL.get("out_name", "final.mp4")
    gain = TL.get("audio_gain_db", 0)
    af = "-af volume=%.2fdB" % gain if gain else ""
    if TL.get("mute_audio"):
        shutil.copy(video, final)
    else:
        sh('ffmpeg -v error -y -i "%s" -i "%s" -map 0:v -map 1:a %s -c:v copy -c:a aac -b:a 192k -shortest "%s"'
           % (video, apath, af, final))
    d = ffprobe_duration(final)
    song = max(s["end"] for s in scenes)
    print("DONE %s  %.2fs (design %.2fs, drift %+.2fs)  %.1f MB  in %.0fs" % (
        final, d, song, d - song, final.stat().st_size / 1048576.0, time.time() - t0))


if __name__ == "__main__":
    main()
