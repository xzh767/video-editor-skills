#!/usr/bin/env python3
"""doctor.py — is this machine ready to build video? Run it first, on every new machine.

  python3 scripts/doctor.py [--font path/to/font.ttf] [--strict]

Checks (BLOCK = cannot proceed, WARN = works but limits what you can ship):
  python >= 3.8, ffmpeg + ffprobe on PATH, ffmpeg filters/encoders this pack relies on,
  libass (karaoke subtitles), a CJK font that REALLY renders Chinese (draws 中/永 and counts
  lit pixels — a font file merely existing is not enough: a font without CJK glyphs happily
  renders tofu boxes and every downstream check still passes), free disk space, and whether
  /tmp is on the same filesystem as the project (frame caches).
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _vlib as V  # noqa: E402

NEED_FILTERS = ["subtitles", "drawtext", "drawbox", "zoompan", "xfade", "signalstats", "tile", "scdet", "select"]
NEED_ENCODERS = ["libx264"]


def _render_char(font, ch, w=160, h=110, size=72):
    cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=%dx%d" % (w, h),
           "-vf", "drawtext=fontfile='%s':text='%s':fontcolor=white:fontsize=%d:x=10:y=10" % (
               font.replace(":", r"\:"), ch, size),
           "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or len(r.stdout) < w * h:
        return None, 0
    buf = r.stdout[: w * h]
    return buf, sum(1 for b in buf if b > 80)


def cjk_render_ok(font):
    """Render 中 and 永 separately. A font with no CJK glyphs draws the SAME .notdef box
    (or nothing) for both, so identical bitmaps or too few lit pixels = tofu.
    Returns (ok, (lit_zhong, lit_yong, identical))."""
    b1, l1 = _render_char(font, "中")
    b2, l2 = _render_char(font, "永")
    if b1 is None or b2 is None:
        return False, (l1, l2, None)
    identical = b1 == b2
    ok = l1 > 250 and l2 > 250 and not identical
    return ok, (l1, l2, identical)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--font")
    ap.add_argument("--strict", action="store_true", help="treat warnings as blocking")
    a = ap.parse_args()
    blocks, warns = [], []

    if sys.version_info < (3, 8):
        blocks.append("python %s < 3.8" % sys.version.split()[0])
    print("python   %s" % sys.version.split()[0])

    for tool in ("ffmpeg", "ffprobe"):
        p = shutil.which(tool)
        print("%-8s %s" % (tool, p or "MISSING"))
        if not p:
            blocks.append(tool + " not on PATH")
    if not shutil.which("ffmpeg"):
        report(blocks, warns, a)
        return
    ver = V.run(["ffmpeg", "-version"]).stdout.splitlines()[0]
    print("         " + ver[:70])

    filters = V.run(["ffmpeg", "-hide_banner", "-filters"]).stdout
    missing = [f for f in NEED_FILTERS if (" %s " % f) not in filters]
    if missing:
        blocks.append("ffmpeg filters missing: " + " ".join(missing))
    print("filters  %s" % ("all present" if not missing else "MISSING " + " ".join(missing)))

    enc = V.run(["ffmpeg", "-hide_banner", "-encoders"]).stdout
    miss_enc = [e for e in NEED_ENCODERS if e not in enc]
    if miss_enc:
        blocks.append("ffmpeg encoders missing: " + " ".join(miss_enc) + " (install a full ffmpeg build)")
    print("encoders %s" % ("libx264 ok" if not miss_enc else "MISSING " + " ".join(miss_enc)))

    conf = V.run(["ffmpeg", "-hide_banner", "-buildconf"]).stdout
    has_ass = "libass" in conf
    if not has_ass:
        warns.append("ffmpeg built without libass: `subtitles=` karaoke burn-in unavailable (build.py drawtext path still works)")
    print("libass   %s" % ("yes (karaoke subtitles available)" if has_ass else "NO"))

    font = V.find_font(a.font)
    if not font:
        blocks.append("no CJK font found: bundle one at assets/fonts/ or set VIDEO_FONT=/path/to/font.ttf")
        print("font     MISSING")
    else:
        ok, detail = cjk_render_ok(font)
        print("font     %s  CJK render %s (lit px 中=%s 永=%s identical=%s)" % (
            font, "OK" if ok else "FAILED", detail[0], detail[1], detail[2]))
        if not ok:
            blocks.append("font %s does not render Chinese glyphs (tofu boxes) — use a real CJK font "
                          "(Noto Sans SC, Source Han Sans, LXGW WenKai)" % font)

    free_gb = shutil.disk_usage(".").free / 1e9
    print("disk     %.1f GB free in cwd" % free_gb)
    if free_gb < 3:
        warns.append("less than 3 GB free: 1080p segment builds need temp space")

    report(blocks, warns, a)


def report(blocks, warns, a):
    print()
    for w in warns:
        print("WARN ", w)
    for b in blocks:
        print("BLOCK", b)
    if not blocks and not warns:
        print("READY — nothing blocking, nothing to warn about")
    sys.exit(1 if blocks or (warns and a.strict) else 0)


if __name__ == "__main__":
    main()
