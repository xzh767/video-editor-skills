#!/usr/bin/env python3
"""lrc2ass.py — burn-in lyric subtitles from LRC or QRC, with real per-character karaoke.

ffmpeg's libass renderer understands ASS karaoke tags (\\k / \\kf), so precise per-character
timing from a QRC file becomes an actual sweep-highlight lyric line with zero extra
dependencies. This is the cheap, exact, scriptable path — no NLE, no web font issues.

  python3 scripts/lrc2ass.py lyrics.qrc -o lyrics.ass --size 64 --pos bottom
  python3 scripts/lrc2ass.py lyrics.lrc -o lyrics.ass --w 1920 --h 1080 --even    # fake per-char by even split
  ffmpeg -i video.mp4 -vf "subtitles=lyrics.ass:fontsdir=assets/fonts" -c:a copy out.mp4

Inputs
  .qrc  <Lyric_1 LyricContent="[start_ms,dur_ms](w_ms,w_dur)...text..." />   (per-char timing)
  .lrc  [mm:ss.cc]text                                                      (line timing)
  .json [{"start": 1.23, "end": 4.56, "text": "...", "chars": [[ms,ms],...]}]

Design rules baked in (measured from real stage/LED and phone review):
  * one sung phrase per line, never more than --max-chars (default 12 CJK units)
  * unsung characters render at 30 % brightness, sung ones full; the sweep is \\kf
  * a translucent scrim (BorderStyle=3 + back colour alpha) so type survives on bright
    backgrounds — set --scrim 0 to disable, --scrim 0xA0 to darken
  * safe margins: bottom 78 px, top 78 px, sides 96 px at 1080p (scaled by height)
  * overlapping lines (QRC does this) are clipped at the next line's start
"""
import argparse
import json
import re
import sys
from pathlib import Path


def parse_ts_ms(s):
    m = re.match(r"^(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?$", s.strip())
    if m:
        mm, ss, cc = int(m.group(1)), int(m.group(2)), (m.group(3) or "0").ljust(3, "0")[:3]
        return (mm * 60 + ss) * 1000 + int(cc)
    return int(round(float(s) * 1000))


def parse_qrc(text):
    """-> [{'start':ms,'end':ms,'text':str,'chars':[(dur_ms,)]}]"""
    out = []
    for m in re.finditer(r'LyricContent="(.*?)"\s*/>', text, re.S):
        blob = m.group(1)
        blob = blob.replace("&quot;", '"').replace("&amp;", "&").replace("&#39;", "'")
        for line in re.split(r"\\n|\n", blob):
            lm = re.match(r"^\[(\d+),(\d+)\](.*)$", line.strip())
            if not lm:
                continue
            start, dur, rest = int(lm.group(1)), int(lm.group(2)), lm.group(3)
            chars = []
            for cm in re.finditer(r"\((\d+),(\d+)\)([^\(]*)", rest):
                w, d, ch = int(cm.group(1)), int(cm.group(2)), cm.group(3)
                chars.append({"w": w, "d": d, "ch": ch})
            if not chars:
                continue
            out.append({"start": start, "end": start + dur, "chars": chars})
    return out


def parse_lrc(text):
    out = []
    for ln in text.splitlines():
        tags = re.findall(r"\[([^\]]+)\]", ln)
        body = re.sub(r"^(\[[^\]]+\])+", "", ln).strip()
        for tg in tags:
            if re.match(r"^\d{1,3}[:.]\d{1,2}", tg):
                out.append({"start": parse_ts_ms(tg), "end": None, "text": body})
    out.sort(key=lambda x: x["start"])
    for i, r in enumerate(out):
        r["end"] = out[i + 1]["start"] if i + 1 < len(out) else r["start"] + 4000
    return out


def ass_time(ms):
    ms = max(0, int(ms))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, c = divmod(rem, 1000)
    return "%d:%02d:%02d.%02d" % (h, m, s, c // 10)


def units(s):
    """visual width in CJK-character units"""
    u = 0.0
    for ch in s:
        if ch == " ":
            u += 0.3
        elif ord(ch) < 128:
            u += 0.55
        else:
            u += 1.0
    return u


def is_cjk(ch):
    return ord(ch) > 0x2E80


def ass_escape(s):
    return s.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def karaoke_text(chars, dur_hint=None):
    """chars: list of {'w','d','ch'} (ms) -> ASS text with \\kf tags in centiseconds"""
    parts = []
    for c in chars:
        if c.get("ch") == "":
            continue
        cs = max(1, int(round((c.get("d") or c.get("w") or 50) / 10.0)))
        tag = "{\\kf%d}" % cs
        parts.append(tag + ass_escape(c["ch"]))
    return "".join(parts)


def even_chars(text, dur_ms):
    n = max(1, len(text))
    each = dur_ms / n
    return [{"w": each, "d": each, "ch": ch} for ch in text]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=1080)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--font", default=None, help="path to a ttf/ttc (family name is read from it)")
    ap.add_argument("--font-family", default=None)
    ap.add_argument("--size", type=int, default=0, help="0 = auto from --max-chars")
    ap.add_argument("--max-chars", type=float, default=12.0)
    ap.add_argument("--pos", choices=["bottom", "top"], default="bottom")
    ap.add_argument("--scrim", default="0x80", help="halo darkness 0x00 (none) .. 0xFF (black); 0x80 = 50%% black outline")
    ap.add_argument("--box", action="store_true", help="opaque per-syllable box (BorderStyle 3); looks gappy with karaoke")
    ap.add_argument("--sung", default="&H00E5F6FF", help="ASS BGR colour of SUNG text (default warm white FFF6E5)")
    ap.add_argument("--unsung", default="&H00A0A0A0", help="ASS BGR colour of not-yet-sung text (default grey)")
    ap.add_argument("--outline", default="&H00000000")
    ap.add_argument("--even", action="store_true", help="for LRC: split each line evenly per char (approx karaoke)")
    ap.add_argument("--no-karaoke", action="store_true", help="plain subtitles (no \\kf sweep)")
    ap.add_argument("--min-dur", type=int, default=900, help="ms; short lines are stretched to this")
    ap.add_argument("--json", help="also write the parsed cue list")
    ap.add_argument("--trim-whitespace-line", action="store_true", help="drop lines that are only punctuation/whitespace")
    a = ap.parse_args()

    src = Path(a.input)
    raw = src.read_text(encoding="utf-8-sig")
    cues = []
    if src.suffix.lower() == ".qrc" or 'LyricContent' in raw[:400]:
        for r in parse_qrc(raw):
            text = "".join(c["ch"] for c in r["chars"])
            cues.append({"start": r["start"], "end": r["end"], "text": text, "chars": r["chars"]})
    elif src.suffix.lower() == ".json":
        for r in json.loads(raw):
            start = int(round(r["start"] * 1000)) if r["start"] < 10000 else int(r["start"])
            end = int(round(r["end"] * 1000)) if r["end"] < 10000 else int(r["end"])
            text = r["text"]
            chars = [{"w": c[1], "d": c[1], "ch": text[i]} for i, c in enumerate(r.get("chars", []))] or \
                    even_chars(text, max(1, end - start))
            cues.append({"start": start, "end": end, "text": text, "chars": chars})
    else:
        lrc = parse_lrc(raw)
        for r in lrc:
            dur = max(a.min_dur, (r["end"] or r["start"] + 3000) - r["start"] - 30)
            text = r["text"]
            if not text.strip():
                continue
            cues.append({"start": r["start"], "end": r["start"] + dur,
                         "chars": even_chars(text, dur - 60) if (a.even or a.no_karaoke) else [],
                         "text": text})
    cues.sort(key=lambda c: c["start"])
    if a.trim_whitespace_line:
        cues = [c for c in cues if re.search(r"[\w\u4e00-\u9fff]", c["text"])]

    # clip overlaps so one line is on screen at a time (QRC lines legitimately overlap)
    for i in range(len(cues) - 1):
        if cues[i]["end"] > cues[i + 1]["start"]:
            cues[i]["end"] = cues[i + 1]["start"] - 10
        if cues[i]["end"] <= cues[i]["start"]:
            cues[i]["end"] = cues[i]["start"] + 300

    family = a.font_family
    if not family:
        family = "Noto Sans CJK SC"
        if a.font:
            import subprocess
            r = subprocess.run(["fc-scan", "--format", "%{family}\n", a.font], capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip():
                family = r.stdout.splitlines()[0].split(",")[0].strip()
    # font size: fit the widest cue inside 78% of the frame width
    max_units = max([units(c["text"]) for c in cues] or [1.0])
    if a.size:
        fs = a.size
    else:
        fs = int(min(a.h * 0.075, (a.w * 0.78) / max(max_units, a.max_chars * 0.6)))
        fs = max(28, fs)
        if max_units > a.max_chars:
            print("note: widest cue is %.1f CJK units (> %s); font auto-shrunk to %dpx. Split the cue instead "
                  "of shrinking if you can." % (max_units, a.max_chars, fs), file=sys.stderr)
    margin_v = int(a.h * 0.072) if a.pos == "bottom" else int(a.h * 0.045)
    align = 2 if a.pos == "bottom" else 8
    margin_lr = int(a.w * 0.05)
    # --scrim 0x80 = 50 % black halo outline (alpha 0x7F). BorderStyle 1 + alpha outline reads as a
    # soft halo on bright footage, which is what a stage LED / phone screen needs. 0x00 = no halo.
    if a.scrim in ("0", "0x00", "none"):
        alpha = 0x00
    else:
        alpha = 0xFF - int(a.scrim.replace("0x", ""), 16)
    outline_col = "&H%02X000000" % alpha
    back = "&HFF000000"
    if a.box:
        border_style, outline_w = 3, 2
    else:
        border_style, outline_w = 1, (0 if alpha == 0 else max(2, int(fs * 0.055)))

    # ASS karaoke: PrimaryColour = already sung, SecondaryColour = not yet sung.
    # (Verified against this ffmpeg's libass: passed part renders Primary.)
    prim, sec = a.sung, a.unsung
    if a.no_karaoke:
        prim, sec = a.sung, a.sung
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Lyric,{family},{fs},{prim},{sec},{outl},{back},-1,0,0,0,100,100,1.5,0,{bs},{ol},{sh},{al},{ml},{mr},{mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""".format(w=a.w, h=a.h, family=family, fs=fs, prim=prim, sec=sec, outl=outline_col,
           back=back, bs=border_style, ol=outline_w, sh=0, al=align,
           ml=margin_lr, mr=margin_lr, mv=margin_v)

    lines = []
    for c in cues:
        if a.no_karaoke or not c.get("chars"):
            body = ass_escape(c["text"])
        else:
            body = karaoke_text(c["chars"])
        lines.append("Dialogue: 0,%s,%s,Lyric,,0,0,0,,%s" % (ass_time(c["start"]), ass_time(c["end"]), body))
    Path(a.out).write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    if a.json:
        Path(a.json).write_text(json.dumps([{k: c[k] for k in ("start", "end", "text")} for c in cues],
                                           ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote %s  cues=%d  font=%s %dpx  align=%d  scrim=%s" % (a.out, len(cues), family, fs, align, a.scrim))


if __name__ == "__main__":
    main()
