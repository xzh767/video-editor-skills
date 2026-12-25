---
name: video-editing
description: Use when assembling a timeline from real assets — the portable ffmpeg build engine, lyric/caption typography, audio swap and loudness, or an InVideo-style MCP timeline. Covers karaoke subtitles via ASS, hash-keyed segment cache, frame-accurate MCP placement.
---

# Video Editing

两条施工路线，先选路线再动手：

| | A. 本地 `build.py`（默认） | B. MCP 时间线（InVideo 等） |
|---|---|---|
| 交付物 | 成片 + **可编辑工程 zip**（客户自己 `python3 build.py`） | 成片（+ 平台内可继续编辑的时间线） |
| 依赖 | Python 标准库 + ffmpeg；Windows 可跑 | 平台账号 + MCP；需要上传素材 |
| 优点 | 可复现、可 diff、能换轨/改一句/换一镜 | 多轨、手工精修、免费导出、有自带调色/转场 |
| 坑 | zoompan 慢（~30–50s/镜） | 帧取整累积漂移、collection/window 截断、中文字体缺失 |

**默认走 A**；客户明确要平台内精修、或要字幕/画面分层多轨时才走 B（细节 `references/invideo-mcp.md`）。

## A 路线的 5 个动作

```bash
# 1) 素材与字体就位（不是全部塞进去，只放要用的）
#    assets/photos/  assets/video/  assets/gen/  assets/audio/  assets/fonts/NotoSansSC.ttf
# 2) 时间线：templates/timeline.json → project/timeline.json（切点来自句首/小节线）
# 3) 歌词字幕（有的话）：QRC → ASS
python3 scripts/lrc2ass.py lyrics.qrc -o project/lyrics.ass --scrim 0x80
# 4) 渲染（1080p 30+ 镜 ≈ 20 分钟：放后台跑）
cd project && python3 build.py
# 5) 交付校验
python3 scripts/probe.py --deliver out/final.mp4 --expect-duration 211.4 --expect-fps 30
```

**`timeline.json` 字段**（`templates/timeline.json` 有完整示例）

| 字段 | 作用 |
|---|---|
| `width/height/fps` | 输出规格；改它 = 全部段重渲（hash 含它） |
| `crossfade_s` | 0 = 硬切（时间对齐最准）；>0 = xfade 叠化，内部镜各延长 T/2 保证总长不变 |
| `audio` / `audio_gain_db` / `mute_audio` | 音轨与增益；`mute_audio` 只出画面 |
| `subs_ass` / `subs_band` / `subs_pos` | 外挂 ASS 字幕 + 字幕带底条（亮背景必开 0.45）+ bottom/top |
| `scenes[]` | `id, asset(photo:/video:/gen:), start, end, kb(in/out/drift/panr/panl), text, style{rule,size,color,align,scrim}` |

## 引擎已修的坑（你不必再踩）

- **段缓存按 hash**：`out/seg_<id>_<md5(镜参数+素材size/mtime+全局参数+build.py mtime)>.mp4`。改脚本、改时间线、换素材都会自动失效；同 id 的旧段自动删除。旧做法「按文件名缓存 + 手动删」曾导致改完卡片样式却渲出老画面。
- **xfade 时间守恒**：内部镜延长 T/2、第一镜只延右侧、最后一镜只延左侧；N−1 次叠化后总长仍等于歌长（否则每叠一次少 T）。
- **xfade 链最后一个 label 必须 `-map`**，否则 `output 0 unconnected`。
- **`drawbox` 没有 `text_w/text_h`**：所有坐标必须预先算成数字（引用即 rc −22）。
- **Ken-Burns 预放大 1.125×** 再 zoompan，否则 zoom 时糊。
- **视频镜不做 Ken-Burns**（它本来就在动），只 `-stream_loop -1 -ss <入点>` 取段。
- **Python f-string 里不要嵌 ffmpeg 表达式**：`f'...{HEAD[0]-HEAD[0]/1.1}-...'` 会被当 Python 插值爆 SyntaxError，先算好再格式化。
- **并行**：`build.py` 用线程池（上限 4）渲各镜；**先跑一次 720p 冒烟**（改 `width/height` 或只跑 3 镜）再开 1080p 全量。
- **SIGTERM 中断会留下半截 video.mp4**：交付前必须 `probe --deliver`（时长/大小/末帧亮度）。

## 字幕与歌词排版

见 `references/lyric-typography.md`。要点：一屏一行 ≤12 汉字；QRC 逐字用 ASS `\kf`；白字在亮底必须加底条；字号自动计算 + 超长就拆句；`subs_ass` 在 combine 阶段烧（不在段内烧，跨镜句会断）。

## 音频

见 `references/audio-and-mix.md`。要点：换伴奏只动 A1/音轨；用 `audio_match_check.py` 证明放了哪条；成片响度用 `probe --deliver` 打印的 EBU R128 I。

## References

- `references/ffmpeg-build.md` — 引擎内部（滤镜链/时间守恒/crf 选择/后台与并发/常见报错对照表）
- `references/lyric-typography.md` — 歌词入画手法库、卡拉OK、可读性自适应、字卡版式
- `references/audio-and-mix.md` — 换音轨全流程、响度、包络/样本级校验、静音/淡出
- `references/invideo-mcp.md` — InVideo MCP 实战：上传/重建/帧对齐公式/collection 读回/字体/字幕层/导出终检
