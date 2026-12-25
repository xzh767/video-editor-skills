#!/usr/bin/env python3
"""audio_match_check.py — prove WHICH audio file is inside an exported MP4.

Needed when two candidate audio files are near-identical in loudness (old/new mix of the
same song, a re-recorded accompaniment), so volumedetect/loudnorm cannot tell them apart.

  python3 scripts/audio_match_check.py NEW.mp3 EXPORTED.mp4 [OLD.mp3 ...]

Prints, per candidate: 1 s RMS envelope correlation, then sample-level correlation after
aligning on the envelope lag.

Reading the numbers
  envelope corr ~1.0 against every candidate  -> same song/tempo (no help)
  exactly 1.0000 (sample corr ~1.00)          -> that is the audio in the export
  sample corr ~0 against another mp3 of equal length -> different master, not a rename
  the file whose sample corr is ~1 is the one that shipped.
"""
import array
import math
import subprocess
import sys

AR = 8000


def pcm(path, ar=AR):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1",
                        "-ar", str(ar), "-f", "s16le", "-"], capture_output=True)
    if r.returncode != 0:
        sys.stderr.write("decode failed: %s\n" % path)
        return array.array("h")
    a = array.array("h")
    a.frombytes(r.stdout[: len(r.stdout) // 2 * 2])
    if sys.byteorder != "little":
        a.byteswap()
    return a


def envelope(a, n):
    out = []
    for i in range(0, len(a) - n + 1, n):
        seg = a[i:i + n]
        out.append(math.sqrt(sum(x * x for x in seg) / n))
    return out


def corr(x, y):
    n = min(len(x), len(y))
    if n < 2:
        return 0.0
    x, y = x[:n], y[:n]
    mx, my = sum(x) / n, sum(y) / n
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    dx = math.sqrt(sum((a - mx) ** 2 for a in x))
    dy = math.sqrt(sum((b - my) ** 2 for b in y))
    return num / (dx * dy) if dx and dy else 0.0


def sample_corr_at(a, b, offset):
    """corr of a[t] vs b[t+offset] over 5 s windows, averaged"""
    win = AR * 5
    vals = []
    n = min(len(a), len(b) - max(0, offset)) - max(0, -offset)
    step = max(win, n // 6)
    for t0 in range(max(0, -offset), max(0, -offset) + max(0, n - win), step):
        i = t0
        j = t0 + offset
        if i < 0 or j < 0 or i + win > len(a) or j + win > len(b):
            continue
        x, y = a[i:i + win], b[j:j + win]
        vals.append(corr(x, y))
    return (sum(vals) / len(vals)) if vals else 0.0


def align_offset(a, b, max_s=2):
    """coarse alignment on 1 s RMS envelopes, then refine at 10 ms resolution"""
    ea, eb = envelope(a, AR), envelope(b, AR)
    best, lag_s = -1, 0
    for lag in range(-max_s, max_s + 1):
        x = ea[max(0, lag):]
        y = eb[max(0, -lag):]
        c = corr(x, y)
        if c > best:
            best, lag_s = c, lag
    # refine: 10 ms steps around lag_s
    ea2 = envelope(a, AR // 100)
    eb2 = envelope(b, AR // 100)
    best2, lag_f = -1, lag_s * 100
    for k in range(-20, 21):
        lag = lag_f + k
        x = ea2[max(0, lag):]
        y = eb2[max(0, -lag):]
        c = corr(x, y)
        if c > best2:
            best2, lag_f = c, lag
    return lag_f * (AR // 100)


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    src, exp = sys.argv[1], sys.argv[2]
    others = sys.argv[3:]
    a = pcm(src)
    b = pcm(exp)
    ea, eb = envelope(a, AR), envelope(b, AR)
    print("%s -> export: env corr %.4f  len %.1fs/%.1fs" % (src.split("/")[-1], corr(ea, eb), len(a) / AR, len(b) / AR))
    off = align_offset(a, b)
    sc = sample_corr_at(a, b, off)
    print("  sample corr (aligned, offset %+.2fs): %+.4f  %s" % (
        off / AR, sc, "<== this is the audio in the export" if abs(sc) > 0.9 else ""))
    for o in others:
        c = pcm(o)
        ec = envelope(c, AR)
        off2 = align_offset(c, b)
        sc2 = sample_corr_at(c, b, off2)
        print("other %s: env corr %.4f  sample corr %+.4f (offset %+.2fs) %s" % (
            o.split("/")[-1], corr(ec, eb), sc2, off2 / AR,
            "<== matches export" if abs(sc2) > 0.9 else ""))
    # different-master check between candidates
    for i, o in enumerate(others):
        c = pcm(o)
        sc3 = sample_corr_at(a, c, 0)
        print("  src vs %s sample corr %+.4f %s" % (
            o.split("/")[-1], sc3, "(different master, not a rename)" if abs(sc3) < 0.2 else ""))


if __name__ == "__main__":
    main()
