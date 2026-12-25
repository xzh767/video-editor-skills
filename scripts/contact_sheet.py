#!/usr/bin/env python3
"""contact_sheet.py — paged, LABELLED contact sheets for review (stdlib + ffmpeg only).

A contact sheet is both an audit tool and a deliverable: clients who cannot play the video
still read the cut from it. Every cell carries a label (shot id / time range / asset / lyric
anchor) so the sheet can be checked against the timeline.

  python3 scripts/contact_sheet.py --out review_01-14.jpg assets/*.jpg
  python3 scripts/contact_sheet.py --out shots_01-14.jpg --spec shots.json --cols 3 --page-size 14 --cell 533x300
  python3 scripts/contact_sheet.py --out out.jpg clip.mp4 --t 3.0        # grab a frame at 3.0s

--spec JSON: [{"file": "a.jpg", "label": "#03 12.0-16.5  bridge_night.jpg", "sub": "春风又绿江南岸"}, ...]
Writes <out>.json next to each sheet with the page -> items mapping.
"""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _vlib as V  # noqa: E402


def cell(args, item, out_png):
    path = item["file"]
    k = V.kind_of(path)
    t = item.get("t")
    if t is None:
        if k == "video":
            t = (V.ffprobe_info(path).get("duration") or 0) * item.get("frac", 0.5)
        else:
            t = 0
    w, h = args.cell
    label = item.get("label") or Path(path).stem
    sub = item.get("sub") or ""
    tf1 = out_png.with_suffix(".txt")
    tf1.write_text(label, encoding="utf-8")
    outs = [out_png]
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if k == "video":
        cmd += ["-ss", "%.3f" % max(0.0, t)]
    cmd += ["-i", str(path), "-frames:v", "1",
            "-vf", "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (w, h, w, h)]
    vf_extra = []
    if args.font:
        fs = args.font_size
        band = fs + 10
        # translucent bar + text so the label reads over any picture
        vf_extra.append("drawbox=x=0:y=0:w=%d:h=%d:color=black@0.62:t=fill" % (w, band))
        vf_extra.append("drawtext=fontfile='%s':textfile='%s':fontcolor=white:fontsize=%d:x=8:y=5" % (
            args.font.replace(":", r"\:"), str(tf1).replace(":", r"\:"), fs))
        if sub:
            tf2 = out_png.with_suffix(".sub.txt")
            tf2.write_text(sub, encoding="utf-8")
            vf_extra.append("drawbox=x=0:y=%d:w=%d:h=%d:color=black@0.5:t=fill" % (h - fs - 8, w, fs + 8))
            vf_extra.append("drawtext=fontfile='%s':textfile='%s':fontcolor=0xFFE9B0:fontsize=%d:x=8:y=%d" % (
                args.font.replace(":", r"\:"), str(tf2).replace(":", r"\:"), fs - 2, h - fs - 3))
    if vf_extra:
        cmd += ["-vf", ",".join(vf_extra + ["scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (w, h, w, h)])]
    cmd += [str(out_png)]
    r = V.run(cmd)
    return r.returncode == 0 and out_png.exists()


def build_page(args, items, page_idx, total_pages, out_jpg, tmp):
    cols, rows = args.cols, (len(items) + args.cols - 1) // args.cols
    rows = max(rows, 1)
    # pad to full grid with black cells
    cells_dir = tmp / ("p%02d" % page_idx)
    cells_dir.mkdir(exist_ok=True)
    n = 0
    for it in items:
        ok = cell(args, it, cells_dir / ("c_%03d.png" % n))
        if not ok:
            print("  ! cell failed:", it.get("file"))
            V.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=%dx%d" % args.cell,
                   "-frames:v", "1", str(cells_dir / ("c_%03d.png" % n))])
        n += 1
    for _ in range(cols * rows - len(items)):
        V.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=%dx%d" % args.cell,
               "-frames:v", "1", str(cells_dir / ("c_%03d.png" % n))])
        n += 1
    pattern = str(cells_dir / "c_%03d.png")
    vf = "tile=%dx%d" % (cols, rows)
    if args.title:
        ttl = tmp / ("title_%02d.txt" % page_idx)
        ttl.write_text("%s  (%d/%d)" % (args.title, page_idx + 1, total_pages), encoding="utf-8")
        # header strip above the grid: pad then drawtext
        vf = ("pad=%d:%d:0:%d:black,drawtext=fontfile='%s':textfile='%s':fontcolor=white:fontsize=%d:x=12:y=8,%s" % (
            cols * args.cell[0], rows * args.cell[1] + args.title_h, args.title_h,
            (args.font or "").replace(":", r"\:"), str(ttl).replace(":", r"\:"), args.font_size + 4, vf))
    r = V.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", pattern, "-frames:v", "1",
               "-vf", vf, "-q:v", "3", str(out_jpg)])
    if r.returncode != 0:
        print("  ! page failed:", r.stderr[-400:])
        return False
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("items", nargs="*")
    ap.add_argument("--spec")
    ap.add_argument("--out", required=True, help="output jpg; pages get _p2, _p3 ... if >1 page")
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--page-size", type=int, default=14)
    ap.add_argument("--cell", default="533x300")
    ap.add_argument("--title", default="")
    ap.add_argument("--title-h", type=int, default=40)
    ap.add_argument("--t", type=float, default=None, help="timestamp for video items without --spec")
    ap.add_argument("--font", default=None)
    ap.add_argument("--font-size", type=int, default=16)
    a = ap.parse_args()
    a.cell = tuple(int(x) for x in a.cell.lower().split("x"))
    a.font = V.find_font(a.font)
    if not a.font:
        print("note: no font found, labels will be omitted (set VIDEO_FONT)")
    if a.spec:
        items = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    else:
        items = []
        for f in a.items:
            it = {"file": f}
            if a.t is not None:
                it["t"] = a.t
            items.append(it)
    if not items:
        raise SystemExit("no items")
    pages = [items[i:i + a.page_size] for i in range(0, len(items), a.page_size)]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="csheet_", dir=str(out.parent.resolve())))
    mapping = {}
    try:
        for i, page in enumerate(pages):
            p = out if len(pages) == 1 else out.with_name("%s_p%d%s" % (out.stem, i + 1, out.suffix))
            ok = build_page(a, page, i, len(pages), p, tmp)
            mapping[p.name] = page
            print(("OK  " if ok else "ERR ") + str(p))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    (out.with_suffix(out.suffix + ".json")).write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
