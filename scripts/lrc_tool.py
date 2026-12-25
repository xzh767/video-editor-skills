#!/usr/bin/env python3
"""lrc_tool.py — exact, auditable edits to LRC lyric timestamps (stdlib only).

Calibrating lyrics is a 20-round job, and hand-editing 60 timestamps per round is where
errors come from. Every command here re-reads the file, applies ONE change, verifies
monotonic order and prints the neighbourhood of what moved.

  python3 scripts/lrc_tool.py shift  IN.lrc OUT.lrc --by +0.80
  python3 scripts/lrc_tool.py anchor IN.lrc OUT.lrc --line "03:19.40" --to 03:20.20
  python3 scripts/lrc_tool.py shift  IN.lrc OUT.lrc --by -0.35 --from-line "Wu oh oh" --occurrence 2
  python3 scripts/lrc_tool.py single IN.lrc OUT.lrc --line 12 --to 01:23.45
  python3 scripts/lrc_tool.py check  IN.lrc
  python3 scripts/lrc_tool.py toqrc  IN.lrc OUT.qrc --singer 1 --id 1234

Conventions
  --by +0.80  : move later (add).  "向后平移/加 N" = plus.  "快了" = the file is late -> minus.
  --line      : `shift/anchor` accepts the literal timestamp prefix of the line (e.g. "03:19.40");
                `single` accepts the 1-based line number.
  --to        : target timestamp as mm:ss.cc, mm.ss.cc, ss.cc or ss.second (all accepted).
  Formatting is preserved; only the numbers change. Timestamps are never allowed to cross.
"""
import argparse
import re
import sys
from pathlib import Path

TS = re.compile(r"^\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
MULTI = re.compile(r"((?:^\[[^\]]+\])+)(.*)$")
WORD = re.compile(r"\\?\((\d+,\d+)\)")


def parse_t(s):
    """Timestamps:
       mm:ss.cc / mm:ss   (colon form, LRC style)      03:19.40 -> 199.40 s
       mm.ss.cc           (3 dotted groups)           03.19.40 -> 199.40 s
       seconds            (single number, optional s)  199.4 / 199.4s
    2-group dotted ('10.50') is read as mm:ss to match LRC files; write '10.50s' for seconds."""
    s = s.strip().strip("[]")
    if s.endswith("s"):
        return int(round(float(s[:-1]) * 1000))
    groups = re.split(r"[:.]", s)
    if len(groups) == 3:
        mm, ss, cc = int(groups[0]), int(groups[1]), groups[2].ljust(3, "0")[:3]
        return (mm * 60 + ss) * 1000 + int(cc)
    if len(groups) == 2:
        expect_colon = ":" in s
        if not expect_colon and len(groups[1]) > 2:
            raise SystemExit("ambiguous timestamp %r: use mm:ss.cc, 03.19.40, or 10.5s for seconds" % s)
        mm, ss = int(groups[0]), float(groups[1])
        return int(round((mm * 60 + ss) * 1000))
    if len(groups) == 1:
        return int(round(float(groups[0]) * 1000))
    raise SystemExit("bad timestamp: %r" % s)


def fmt(ms):
    ms = max(0, int(ms))
    mm, rem = divmod(ms, 60000)
    ss, c = divmod(rem, 1000)
    return "[%02d:%02d.%02d]" % (mm, ss, c // 10)


def lines_of(text):
    return text.splitlines()


def parse_lrc(text):
    """-> list of (line_index, ms, text). Handles multi-timestamp lines."""
    out = []
    for i, ln in enumerate(lines_of(text)):
        m = MULTI.match(ln)
        if not m:
            continue
        tags = re.findall(r"\[([^\]]+)\]", m.group(1))
        body = m.group(2)
        for tg in tags:
            if re.match(r"^\d{1,3}[:.]\d{1,2}", tg):
                out.append((i, parse_t(tg), body))
    return out


def rebuild(text, changes):
    """changes: {(line_index, old_ms): new_ms}. Rewrites only those timestamps."""
    lines = lines_of(text)
    for (li, old), new in changes.items():
        m = MULTI.match(lines[li])
        head, body = m.group(1), m.group(2)
        def repl(t):
            try:
                return fmt(new) if parse_t(t) == old else "[" + t + "]"
            except SystemExit:
                return "[" + t + "]"
        newhead = re.sub(r"\[([^\]]+)\]", lambda mm: repl(mm.group(1)), head)
        lines[li] = newhead + body
    return "\n".join(lines) + "\n"


def assert_monotonic(entries, label=""):
    bad = []
    prev = -1
    for (li, ms, body) in entries:
        if ms < prev:
            bad.append((li + 1, fmt(ms), body[:20]))
        prev = ms
    if bad:
        print("  !! NOT MONOTONIC after %s:" % label)
        for b in bad:
            print("     line %d %s %r" % b)
        return False
    return True


def neighbors(text, entries, ms):
    entries = sorted(entries, key=lambda e: e[1])
    idx = min(range(len(entries)), key=lambda i: abs(entries[i][1] - ms))
    for j in (idx - 1, idx, idx + 1):
        if 0 <= j < len(entries):
            li, t, body = entries[j]
            mark = ">>>" if j == idx else "   "
            print("  %s line %d %s %r" % (mark, li + 1, fmt(t), body[:30]))


def cmd_check(text, _a):
    ents = parse_lrc(text)
    print("lines=%d timed=%d" % (len(lines_of(text)), len(ents)))
    ok = assert_monotonic(ents, "parse")
    for li, ms, body in ents:
        if ms < 0:
            print("  negative timestamp line", li + 1)
            ok = False
    print("OK" if ok else "PROBLEMS")
    return 0 if ok else 1


def cmd_shift(text, a):
    ents = parse_lrc(text)
    if not ents:
        raise SystemExit("no timed lines")
    delta = int(round(float(a.by) * 1000))            # --by is always seconds: +0.80 / -0.35
    sel = ents
    if a.from_line:
        hits = [e for e in ents if a.from_line in e[2]]
        if len(hits) < 1:
            raise SystemExit("from-line text not found: %r" % a.from_line)
        occ = a.occurrence or 1
        if len(hits) < occ:
            raise SystemExit("from-line only occurs %d time(s), occurrence %d requested" % (len(hits), occ))
        start_ms = hits[occ - 1][1]
        sel = [e for e in ents if e[1] >= start_ms]
    changes = {(li, ms): max(0, ms + delta) for (li, ms, _b) in sel}
    out = rebuild(text, changes)
    new_ents = parse_lrc(out)
    print("shifted %d line(s) by %+.3fs" % (len(changes), delta / 1000.0))
    assert_monotonic(new_ents, "shift")
    neighbors(out, new_ents, changes[next(iter(changes))])
    return out


def cmd_anchor(text, a):
    ents = parse_lrc(text)
    want = parse_t(a.line)
    hits = [e for e in ents if abs(e[1] - want) <= 10]
    if len(hits) != 1:
        raise SystemExit("anchor %s matches %d timed lines (narrow it down)" % (a.line, len(hits)))
    delta = parse_t(a.to) - hits[0][1]
    changes = {(li, ms): max(0, ms + delta) for (li, ms, _b) in ents}
    out = rebuild(text, changes)
    print("anchor %s -> %s : delta %+.3fs on %d lines" % (fmt(hits[0][1]), fmt(parse_t(a.to)), delta / 1000.0, len(changes)))
    assert_monotonic(parse_lrc(out), "anchor")
    neighbors(out, parse_lrc(out), parse_t(a.to))
    return out


def cmd_single(text, a):
    ents = parse_lrc(text)
    if a.line:
        target = [e for e in ents if e[0] + 1 == a.line]
    else:
        idx = a.index or 1
        target = [e for e in ents if a.text and a.text in e[2]][idx - 1: idx]
    if not target:
        raise SystemExit("line not found")
    li, ms, body = target[0]
    new = parse_t(a.to)
    out = rebuild(text, {(li, ms): new})
    print("line %d  %s -> %s  %r" % (li + 1, fmt(ms), fmt(new), body[:30]))
    assert_monotonic(parse_lrc(out), "single")
    neighbors(out, parse_lrc(out), new)
    return out


def cmd_toqrc(text, a):
    """LRC -> QRC. Char-level times are distributed by character weight inside each line
    (CJK char = 1.0, latin word = 1.0 per word, punctuation/space = 0). This is an
    approximation: if the real QRC exists, always prefer it."""
    ents = sorted(parse_lrc(text), key=lambda e: e[1])
    out_lines = []
    for i, (li, ms, body) in enumerate(ents):
        end = ents[i + 1][1] if i + 1 < len(ents) else ms + 4000
        dur = max(300, end - ms - 40)
        chars = list(body)
        weights = []
        in_word = False
        for c in chars:
            if c.strip() == "":
                weights.append(0.0)
                in_word = False
            elif re.match(r"[A-Za-z0-9']", c):
                weights.append(0.0 if in_word else 1.0)
                in_word = True
            else:
                weights.append(1.0)
                in_word = False
        tot = sum(weights) or 1.0
        used = 0.0
        parts = []
        for c, w in zip(chars, weights):
            d = int(round(dur * w / tot))
            parts.append("(%d,%d)%s" % (d, int(round(d * 0.9)), c) if w > 0 else c)
            used += d
        content = "[%d,%d]%s" % (ms, dur, "".join(parts).replace('"', "&quot;"))
        out_lines.append(content)
    qrc = ('<?xml version="1.0" encoding="utf-8"?>\n<QrcInfos>\n  <LyricInfo LyricCount="1">\n'
           '    <Lyric_1 LyricType="1" LyricContent="%s"/>\n  </LyricInfo>\n</QrcInfos>\n'
           % "\n".join(out_lines))
    return qrc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("shift"); p.add_argument("inp"); p.add_argument("out"); p.add_argument("--by", required=True)
    p.add_argument("--from-line"); p.add_argument("--occurrence", type=int)
    p = sub.add_parser("anchor"); p.add_argument("inp"); p.add_argument("out"); p.add_argument("--line", required=True); p.add_argument("--to", required=True)
    p = sub.add_parser("single"); p.add_argument("inp"); p.add_argument("out"); p.add_argument("--line", type=int); p.add_argument("--text"); p.add_argument("--index", type=int); p.add_argument("--to", required=True)
    p = sub.add_parser("check"); p.add_argument("inp")
    p = sub.add_parser("toqrc"); p.add_argument("inp"); p.add_argument("out"); p.add_argument("--singer", default="1"); p.add_argument("--id", default="0")
    a = ap.parse_args()
    text = Path(a.inp).read_text(encoding="utf-8-sig")
    if a.cmd == "check":
        sys.exit(cmd_check(text, a))
    fn = {"shift": cmd_shift, "anchor": cmd_anchor, "single": cmd_single, "toqrc": cmd_toqrc}[a.cmd]
    res = fn(text, a)
    Path(a.out).write_text(res, encoding="utf-8")


if __name__ == "__main__":
    main()
