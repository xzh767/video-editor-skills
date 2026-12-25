#!/usr/bin/env bash
# smoke_test.sh — end-to-end self test with synthetic media (no network, no keys).
# Usage: bash examples/smoke_test.sh [workdir]
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${1:-$REPO/examples/demo}"
cd "$REPO"

echo "== 1/7 doctor"
python3 scripts/doctor.py

echo "== 2/7 synthetic demo project"
rm -rf "$WORK"
python3 examples/make_demo_assets.py "$WORK"

echo "== 3/7 asset contract (probe)"
python3 scripts/probe.py "$WORK"/assets/photos/*.jpg "$WORK"/assets/video/*.mp4 --min-kb 20 || echo "  (probe flagged small synthetic stills — expected for gradients)"

echo "== 4/7 contact sheet"
python3 scripts/contact_sheet.py --out "$WORK/project/out/assets_sheet.jpg" --cols 4 --page-size 8 --cell 400x225 \
        --title "demo assets" "$WORK"/assets/photos/*.jpg "$WORK"/assets/gen/*.png "$WORK"/assets/video/*.mp4

echo "== 5/7 beatgrid (120 BPM click track)"
python3 scripts/beatgrid.py "$WORK/assets/audio/ref.wav" --out "$WORK/project/out/ref_beatmap.json"
python3 - "$WORK/project/out/ref_beatmap.json" <<'PY'
import json, statistics, sys
d = json.load(open(sys.argv[1]))
errs = [abs(t - round(t / 0.5) * 0.5) for t in d["beats"]]
print("  bpm=%.2f beats=%d median_err=%.3fs max_err=%.3fs" % (
    d["bpm"], len(d["beats"]), statistics.median(errs), max(errs)))
assert abs(d["bpm"] - 120.0) < 0.6, "tempo detection failed"
assert statistics.median(errs) < 0.02, "beat grid off"
PY

echo "== 6/7 LRC tools + karaoke ASS"
python3 scripts/lrc_tool.py check examples/sample.lyrics.lrc
python3 scripts/lrc_tool.py shift examples/sample.lyrics.lrc "$WORK/project/out/shift.lrc" --by +0.80
python3 scripts/lrc_tool.py toqrc examples/sample.lyrics.lrc "$WORK/project/out/gen.qrc"
python3 scripts/lrc2ass.py examples/sample.qrc -o "$WORK/project/lyrics.ass"

echo "== 7/7 build (4 scenes, 22.5 s, karaoke subs burned)"
cd "$WORK/project"
python3 build.py
cd "$REPO"
python3 scripts/probe.py --deliver "$WORK/project/out/demo_final.mp4" --expect-duration 22.5 --expect-fps 30 --expect-w 1920 --expect-h 1080
echo "SMOKE TEST OK"
