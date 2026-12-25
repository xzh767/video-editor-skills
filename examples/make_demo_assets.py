#!/usr/bin/env python3
"""make_demo_assets.py — build a tiny self-contained demo project so you can smoke-test the
whole pipeline without any real material (0 network, 0 keys).

  python3 examples/make_demo_assets.py examples/demo
  cd examples/demo/project && python3 build.py

Creates:
  demo/project/build.py + timeline.json   (copied from templates/)
  demo/assets/photos/*.jpg  (3 bright synthetic stills, 1920x1080)
  demo/assets/video/*.mp4   (1 moving synth loop, 4 s)
  demo/assets/gen/*.png     (1 still for the keyword card)
  demo/assets/audio/ref.wav (22.5 s, 120 BPM clicks + pad -> also good for beatgrid.py)
"""
import json
import math
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("failed: %s\n%s" % (" ".join(cmd), r.stderr[-600:]))


def make_audio(path, dur=22.5, bpm=120.0, sr=44100):
    n = int(dur * sr)
    beat = 60.0 / bpm
    w = wave.open(str(path), "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    frames = bytearray()
    for i in range(n):
        t = i / sr
        # soft pad (two sines)
        v = 0.10 * math.sin(2 * math.pi * 220 * t) + 0.07 * math.sin(2 * math.pi * 330 * t)
        # kick on every beat: decaying low sine
        ph = t % beat
        if ph < 0.12:
            v += 0.6 * math.exp(-ph * 28) * math.sin(2 * math.pi * 80 * ph)
        # hat on the off-beat
        ph2 = (t + beat / 2) % beat
        if ph2 < 0.03:
            v += 0.12 * math.exp(-ph2 * 90) * math.sin(2 * math.pi * 6000 * ph2)
        frames += struct.pack("<h", max(-32767, min(32767, int(v * 32767))))
    w.writeframes(bytes(frames))
    w.close()


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else (HERE / "demo")).resolve()
    proj = out / "project"
    for d in ("project", "assets/photos", "assets/video", "assets/gen", "assets/audio", "assets/fonts"):
        (out / d).mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / "templates/build.py", proj / "build.py")

    # three bright stills: gradients with different palettes
    specs = [("01_bridge_morning.jpg", "0x7FC8F8", "0xFFF6E5"),
             ("04_ocean_wide.jpg", "0x1E6FA8", "0xAEE7FF"),
             ("05_wheat.jpg", "0xFFD37A", "0xFFF3C4")]
    for name, c0, c1 in specs:
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
             "-i", "gradients=s=1920x1080:c0=%s:c1=%s:n=2" % (c0, c1),
             "-frames:v", "1", "-q:v", "2", str(out / "assets/photos" / name)])
    # keyword-card still
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", "gradients=s=1920x1080:c0=0xE9E4D8:c1=0xFFF6E5:n=2", "-frames:v", "1",
         str(out / "assets/gen/03_flag.png")])
    # moving clip
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", "testsrc2=s=1920x1080:r=30:d=4", "-c:v", "libx264", "-crf", "23", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", str(out / "assets/video/02_clouds_loop.mp4")])
    make_audio(out / "assets/audio/ref.wav")

    # karaoke lyric burn-in (QRC -> ASS) so the smoke test covers the subtitle path too
    run([sys.executable, str(REPO / "scripts/lrc2ass.py"), str(REPO / "examples/sample.qrc"),
         "-o", str(proj / "lyrics.ass")])

    tl = {
        "width": 1920, "height": 1080, "fps": 30, "crossfade_s": 0,
        "audio": "assets/audio/ref.wav", "out_name": "demo_final.mp4",
        "subs_ass": "project/lyrics.ass", "subs_band": 0.45,
        "scenes": [
            {"id": "01", "asset": "photo:01_bridge_morning", "start": 0.0, "end": 7.0, "kb": "in"},
            {"id": "02", "asset": "video:02_clouds_loop", "start": 7.0, "end": 13.0},
            {"id": "03", "asset": "gen:03_flag", "start": 13.0, "end": 17.0, "text": "1921", "style": {"rule": "top"}},
            {"id": "04", "asset": "photo:04_ocean_wide", "start": 17.0, "end": 22.5, "kb": "panr"},
        ],
    }
    (proj / "timeline.json").write_text(json.dumps(tl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("demo project ready at", out)
    print("  cd %s && python3 build.py" % proj)


if __name__ == "__main__":
    main()
