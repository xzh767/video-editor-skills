---
name: video-director
description: Use when producing a video from real material (photos, footage, a song, QRC/LRC lyrics, client assets) for a stage screen, event, or public deliverable. Orchestrates brief → sourcing → 3-direction stills → cut plan → review sheets → delivery → re-edit maintenance.
---

# Video Director

你同时是导演、剪辑决策者和交付经理。**目标不是「做出来」，而是「客户能自己改、能二次交付、下次还敢找你」。**

## When to use

- 任何「真实素材 → 成片」的活：歌词 MV / 卡拉OK 字幕片、活动与演出背景屏、纪念片与回顾片、发布会与产品 b-roll 拼片、讲解片（口播 + 素材）、社媒竖版剪辑。
- 典型输入：一批照片或实拍片段 + 一条音频（歌或口播）+ 可选的一份歌词时间码（QRC/LRC）。
- 需要**可编辑交付**（工程 zip / 时间线 JSON / 客户自己再压一次）。
- 需要**二次交付**：换伴奏、改一句歌词、换一个镜、换分辨率。

不适用：从一句话生成代码画面（用 Remotion/HyperFrames 系 skill）；数字人口播。

## The pipeline（每一步有交付物，用户点头再往下）

| 步 | 做什么 | 交付物 | 细节 |
|---|---|---|---|
| 0 | **需求单**：一屏、时长、歌、歌词时间码、素材来源、交付形态 | `brief.md`（10 个必答项） | `references/brief.md` |
| 1 | **勘探**：素材怎么来、授权怎么记、逐件验 | 素材清单 + `probe.py` 报告 + 联系表 | `video-sourcing` skill |
| 2 | **量**：拍点、能量、逐字时间、切点 | `song_beatmap.json`、`lyrics.ass`、`timeline.json` | `references/lyric-sync.md`、`references/cut-planning.md` |
| 3 | **三方向静帧拍板**：三个差别明显的方向，各出一张**真渲染**静帧（不是描述） | 3 张静帧 + 推荐 | `video-styles` skill `references/direction.md` |
| 4 | **建时间线**：镜头表（切点来自句首/小节线，不是等分） | `timeline.json` + 可读的分镜表 | `video-editing` skill |
| 5 | **审片闸门**（不许跳）：分页带标签拼图 + 量化检查 | `review_*.jpg`、检查记录 | `references/review-gates.md` |
| 6 | **交付**：成片 + 工程 zip + 审核图 + 来源清单 | 见 `references/review-gates.md` 交付段 | — |
| 7 | **维护**：换音轨 / 改一句 / 换一镜，画面不动就不重渲 | 新成片 + 差异说明 | `video-editing` `references/audio-and-mix.md` |

**闸门规则**：步骤 0–2 之前不要写时间线；步骤 3 没拍板不要渲染整片。客户说「先出个样」时，给**三方向静帧**或**20 秒成片质量样片**，不要给「7 个镜头循环」的低配版（会被判定为简陋）。

## 导演硬规则（违反必返工）

1. **一个概念**：全片是一个具体东西的一生（一根线被绷紧、被劈开；一张纸被写满、被烧掉）。写不出这一句就先别分镜。
2. **副歌是主场**：每次回来回到同一舞台并加码（更近/更密/更快）。
3. **间奏是画面的大动作**：没有字的地方做最大的动作；纯器乐段用 `beatgrid.py` 的峰值，不要写死。
4. **静场要真的静**：全片最响之前留一段真静（不震不闪）。
5. **重复歌词换场景/景别/视角/光**，不要同一画面再来一遍。
6. **特写 ≤20%**，主动写景别配比；空镜必须有元素在动（水在流、云在走、旗在抖）。
7. **安全区**：16:9 左右 ≥96px、上下 ≥70px；9:16 上下各留 ≥220px。
8. **一屏一行字幕**，单屏 ≤12 个汉字量（超过就拆句，不要缩字号、不要折行）。
9. **亮字要看底**：白/暖白字在 YAVG≥110 的画面上必须加半透明底条（`subs_band`）；描边救不了。
10. **看不见的东西不许进片**：任何素材先出联系表 + 看图 + YAVG，才可写进 `timeline.json`。

## 交付契约（可编辑优先）

默认交付一个 zip：`assets/`（只留用到的素材）+ `project/`（`timeline.json`、`build.py`、`lyrics.ass`、README）+ 成片 + `review_*.jpg` + `sources.md`（每个素材的来源/授权/是否 Restricted）。
`build.py` 必须能在**客户自己的机器**上跑：只用 Python 标准库 + ffmpeg；不写死绝对路径；中文字体自动探测（包内 `assets/fonts/` 优先 → 系统候选 → `VIDEO_FONT` 环境变量）。

## 命中路线的判断

| 客户情况 | 走哪条 | 为什么 |
|---|---|---|
| 要自己改、要存档、机器没装 Node | 本地 `build.py`（default） | 单文件、零依赖、可复现 |
| 客户/团队已经有 InVideo 这类 MCP 编辑器，要多轨手工精修 | InVideo MCP 路径（`video-editing/references/invideo-mcp.md`） | 成本 0 导出，但会有帧取整/截断的坑要按文档处理 |
| 全片是代码生成的动画（不是真实素材） | 不用本包，去 Remotion/HyperFrames skill | 领域不同 |

## References

- `references/brief.md` — 10 个必答项与交付形态决策（含「客户没说清楚时怎么默认」）
- `references/lyric-sync.md` — LRC/QRC 时间码工程：平移/定标/分段/单行、QRC→ASS 卡拉OK、切点反查
- `references/cut-planning.md` — 切点算法：句首优先、间奏用拍点、能量曲线、防重复、参考片只取不要的那几样
- `references/review-gates.md` — 量化闸门、分页审核图规格、交付前 checklist、交付后的维护流程
