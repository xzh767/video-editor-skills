# video-editor-skills

**An AI video director + editor workflow any coding agent can load**: one standard pipeline (brief → sourcing → design → timeline → review → delivery → rework), four agent-readable skills, eight zero-dependency tools and a portable render engine. Input is **real material** (photos, real footage, a song or a voice-over, optionally a lyric timing file); output is **a finished film plus an editable project** that the client can re-cut, re-time or re-track without you.

中文说明见 [README.md](README.md)。

## The pipeline (seven steps, each with a deliverable)

```
0 brief ──► 1 sourcing & asset verification ──► 2 three direction stills (client picks one)
    ──► 3 timeline (cuts on lyric starts / bar lines / energy peaks) ──► 4 review sheets + numeric gates
    ──► 5 delivery: film + editable project zip + source list ──► 6 rework: swap track / fix a line / replace a shot
```

**Four places where skipping the check costs a re-render:**

| Reality | What this pack does |
|---|---|
| Real assets lie through their filenames | `probe.py` contract gate (magic bytes / orientation / resolution / YAVG brightness) + paged labelled contact sheets: **nothing enters a timeline unseen** |
| Even splits are not a cut plan | cuts come from lyric starts, `beatgrid.py` beats and bar lines, energy peaks/valleys; after export the scene-detector (scdet) is diffed against the design (±0.12 s) |
| White type on bright footage is invisible | caption scrim band `subs_band` (measured: even a 4 px black outline fails on 245-luma white); brightness gates YAVG ≥75 hard / ≥95 target |
| "I edited it but the render didn't change" | segments are cached by hash (content + params + script mtime), so only touched shots re-render; `probe --deliver` checks duration drift, fps, loudness, last-frame luma |

## Works for

Lyric videos and karaoke caption films · stage screens and event backdrops · anniversary and recap films · launch films and product b-roll montages · explainers (voice-over + material) · vertical social cuts — as long as the input is real material, the workflow is the same.

**Not for**: prompt-to-animation films drawn by code (use the Remotion / HyperFrames skill family); talking avatars; long-form NLE grading.

## What is inside

```
skills/video-director/   orchestrates: brief → sourcing → 3 direction stills → cut plan → review → delivery → rework
skills/video-sourcing/   where real photos / footage / fonts / music come from, licence tiers, verification gate
skills/video-editing/    the ffmpeg build engine, lyric & caption typography, audio swap, MCP timeline field notes
skills/video-styles/     one-sentence concept, motif, palette, motion grammar, type in motion, anti-AI-slop bans
scripts/                 8 zero-dependency tools (Python stdlib + ffmpeg)
templates/               build.py render engine + timeline.json skeleton
examples/                synthetic assets + one command to run the whole chain
```

## 5-minute smoke test (no network, no keys)

```bash
git clone https://github.com/xzh767/video-editor-skills && cd video-editor-skills
bash install.sh                 # copies the 4 skills into ~/.claude/skills and ~/.codex/skills (or --dir)
bash examples/smoke_test.sh     # synthetic end-to-end run, no network, no keys
```

It runs: environment doctor → synthetic assets → `probe` → labelled contact sheet → `beatgrid` on a 120 BPM click track (asserts tempo and beat grid) → LRC tools + karaoke ASS → `build.py` (4 scenes, 22.5 s, burned-in karaoke) → deliverable contract check.

## Conventions (written down so nobody has to guess)

- Delivery defaults to **editable**: `assets/` (only what is used) + `project/` (`timeline.json`, `build.py`, `lyrics.ass`) + the film + `review_*.jpg` + `sources.md`. `build.py` runs on the client's own machine: Python stdlib + ffmpeg only, no absolute paths, CJK font auto-detected (bundled `assets/fonts/` → system candidates → `VIDEO_FONT`).
- Subtitles live in an external `lyrics.ass` and are burned at the combine stage (not per segment — lines that cross a cut would break).
- Review is delivered as "film + paged contact sheet"; any shot change means new sheets, no change must be stated explicitly.
- `probe --deliver` before hand-over; "it looks finished" is not finished.

## Measured, not claimed

| Fact | How it was measured |
|---|---|
| `beatgrid.py` on a 120 BPM synthetic click track: **120.00 BPM, 0 ms beat error** (10 ms grid) | `examples/smoke_test.sh` |
| QRC → ASS `\kf`: sung characters bright, unsung dim, left-to-right sweep | frame grabs inspected |
| Warm-white captions on a 245-luma bright background are **unreadable even with a 4 px black outline**; a 45 % scrim band fixes it | same frame with/without band |
| In ffmpeg's libass, ASS karaoke renders the **sung** part with PrimaryColour | proven by rendering both mappings |
| `xfade` half-overlap extension keeps total length equal to the song | demo: design 22.50 s → output 22.50 s, drift +0.00 s |
| A font file existing ≠ renders Chinese: draw 中 and 永 and compare bitmaps | `scripts/doctor.py` |
| `drawbox` has no `text_w`/`text_h` variables (rc −22 if referenced) | hit it, documented |
| Filename-keyed segment caches cause silent "edited but not re-rendered" bugs | replaced with hash keys (content + params + script mtime) |

## Why another video skill pack

The community already has 700+ video skills (see [awesome-claude-video-skills](https://github.com/zhuyansen/awesome-claude-video-skills)); almost all generate code-drawn motion graphics from a prompt. This pack covers the other half of real production. A search of those repos returns zero hits for QRC/LRC lyric timing, karaoke burns, audio swaps, MCP timeline work, stage-screen constraints or photo-slideshow/Ken-Burns engines — all of which are documented here with the mistakes that taught them.

## Licence

MIT. Ideas distilled from a dozen community skills are credited one by one in [docs/CREDITS.md](docs/CREDITS.md). No fonts or footage are redistributed.
