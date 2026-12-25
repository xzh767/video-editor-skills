# video-editor-skills

**给 agent 用的 AI 视频导演 + 剪辑师工作流**：一条标准流水线（需求 → 素材 → 设计 → 时间线 → 审片 → 交付 → 返修），一套 agent 可读的 skill，加上 8 个零依赖工具与一个可移植的渲染引擎。输入是**真实素材**（照片、实拍片段、客户的歌或口播、可选的歌词时间码），输出是**成片 + 可编辑工程**——客户换个伴奏、改一句歌词、换一个镜，都能自己做。

English: [README.en.md](README.en.md)

## 流水线（标准七步，每步有交付物）

```
0 brief 需求单 ──► 1 sourcing 素材与验证 ──► 2 design 三方向静帧拍板
    ──► 3 timeline 时间线（切点=句首/小节线/能量峰谷）──► 4 review 分页审核图+量化闸门
    ──► 5 deliver 成片+工程zip+来源清单 ──► 6 maintain 换轨/改一句/换一镜
```

**四处不做就一定会返工的地方**（也是本包与多数「从一句话生成画面」的 skill 的分界线）：

| 事实 | 本包怎么做 |
|---|---|
| 真实素材会被「文件名」骗 | `probe.py` 合同校验（magic bytes / 方向 / 分辨率 / YAVG 亮度）+ 分页带标签联系表，**看不见的素材不许进时间线** |
| 切点如果按等分就是错的 | 切点来自歌词句首、`beatgrid.py` 的拍点与小节线、能量峰谷；成片后用 `scdet` 场景检测反查切点（±0.12s） |
| 白字在亮背景上真的看不见 | 字幕底条 `subs_band`（实测 245 亮度白底上 4px 黑描边仍读不出）；亮场景 YAVG≥75 硬门 / ≥95 目标 |
| 「改完没生效」比不修更糟 | 渲染引擎按 hash 缓存段（内容+参数+脚本 mtime），改哪镜只重渲哪镜；交付前 `probe --deliver` 查时长漂移 / fps / 响度 / 末帧亮度 |

## 适用于

歌词 MV / 卡拉OK 字幕片 · 活动与演出背景屏 · 纪念片与回顾片 · 发布会与产品 b-roll 拼片 · 讲解片（口播 + 素材）· 社媒竖版剪辑 —— 只要输入是真实素材，流程都一样。

**不适用于**：从一句话凭空生成代码画面的动画片（用 Remotion / HyperFrames 系 skill 更合适）；数字人口播；长片 NLE 精剪与调色。

## 里面有什么

```
skills/video-director/   编排：需求单 → 勘探 → 三方向静帧拍板 → 切点 → 审片 → 交付 → 返修
skills/video-sourcing/   素材：真实照片/实拍循环/字体/音乐 从哪来、授权怎么记、怎么验
skills/video-editing/    施工：ffmpeg 渲染引擎、歌词/字幕排版、音频与响度、MCP 时间线
skills/video-styles/     审美：一句话概念/母题/色板/运动语法/字入画/反 AI 味禁令
scripts/                 8 个零依赖工具（Python 标准库 + ffmpeg）
templates/               build.py 渲染引擎 + timeline.json 骨架
examples/                合成素材 + 一条命令跑通全链路
```

**8 个工具**（都不需要 pip install，只需要 ffmpeg ≥4.4）：

| 工具 | 干什么 |
|---|---|
| `doctor.py` | 环境自检；**真渲染「中」「永」比对位图**验中文字体（文件存在≠能画汉字） |
| `probe.py` | 素材合同校验 / 成片交付校验（时长漂移、fps、分辨率、EBU R128 响度、末帧亮度） |
| `contact_sheet.py` | 分页**带标签**联系表：既审素材也审成片，也是给「手机播不了视频」的客户的交付物 |
| `beatgrid.py` | 拍点 / 小节线 / 能量曲线 / 峰谷，纯标准库（合成 120BPM 点击轨实测 120.00BPM、拍点误差 0ms） |
| `lrc_tool.py` | LRC/QRC 时间码的平移、锚点定标、分段、单行修改、LRC→QRC，自动断言单调 |
| `lrc2ass.py` | QRC 逐字时间 → ASS `\kf` 卡拉OK 扫字；字号自适应；亮底底条；安全区 |
| `audio_match_check.py` | 证明成片里到底是哪条音轨（包络 + 对齐后样本级相关） |
| `build.py` | 可移植渲染引擎：Ken-Burns / 实拍循环 / 关键词卡 / xfade 时间守恒 / 烧字幕 / 并行 |

## 五分钟跑通（不需要网络、不需要密钥）

```bash
git clone https://github.com/xzh767/video-editor-skills && cd video-editor-skills
bash install.sh                 # 把 4 个 skill 装进 ~/.claude/skills / ~/.codex/skills（或 --dir 指定）
bash examples/smoke_test.sh     # 合成素材跑通全链路，不需要网络和密钥
```

它会依次跑：环境自检 → 合成素材 → `probe` → 联系表 → `beatgrid`（断言拍点）→ LRC 工具 + 卡拉OK ASS → `build.py`（4 镜 22.5s，烧字幕）→ 交付校验。

真实项目的最短路径：

```bash
python3 scripts/probe.py assets/photos/*.jpg assets/video/*.mp4      # 素材合同
python3 scripts/beatgrid.py song.mp3 --out project/song_beatmap.json # 拍点 + 能量
python3 scripts/lrc_tool.py check lyrics.lrc
python3 scripts/lrc2ass.py lyrics.qrc -o project/lyrics.ass --scrim 0x80
python3 scripts/contact_sheet.py --out review_01-14.jpg --spec shots.json
python3 scripts/probe.py --deliver out/final.mp4 --expect-duration 211.4 --expect-fps 30
```

## 约定（写死，避免歧义）

- 交付默认是**可编辑**：`assets/`（只留用到的）+ `project/`（`timeline.json`、`build.py`、`lyrics.ass`）+ 成片 + `review_*.jpg` + `sources.md`。`build.py` 在客户自己机器上跑：只依赖 Python 标准库 + ffmpeg，不写死路径，中文字体自动探测（包内 `assets/fonts/` → 系统候选 → `VIDEO_FONT`）。
- 字幕外挂 `lyrics.ass`，在合片阶段烧（不在段内烧，跨镜句会断）。
- 审片默认给「成片 + 分页审核拼图」；改过任何一镜都要重出审核图，没改要在交付里写明「审核图仍有效」。
- 交付前必须 `probe --deliver`；只看「看起来完成」不算完成。

## 实测记录（都是踩过才写下来的）

| 事实 | 怎么测的 |
|---|---|
| `beatgrid.py` 对 120 BPM 合成点击轨：**120.00 BPM，拍点误差 0 ms**（网格分辨率 10 ms） | `examples/smoke_test.sh` |
| QRC → ASS `\kf`：已唱字亮、未唱字暗，从左到右扫 | 抽帧目视 + 像素对比 |
| 白色字幕在 245 亮度白底上**加 4px 黑描边仍读不出**，45% 半透明底条才读得出 | 同帧加/不加底条对比 |
| ffmpeg 的 libass 里 ASS 卡拉OK：**已唱部分渲染 PrimaryColour**，未唱 SecondaryColour | 两种映射各渲一次反证 |
| `xfade` 半重叠延长后总长仍等于歌长 | demo 设计 22.50s → 成片 22.50s，漂移 +0.00s |
| 字体文件存在 ≠ 能画汉字：真渲染「中」「永」比对位图 | `scripts/doctor.py` |
| `drawbox` 没有 `text_w/text_h` 变量，引用即 rc −22 | 踩过 |
| 段缓存按文件名 → 改了脚本却渲出旧画面的静默错误 | 改成 hash 键 |

## 许可与致谢

MIT。做法来自社区十几份优秀 skill，逐条来源见 [docs/CREDITS.md](docs/CREDITS.md)。不随包分发字体或素材；示例请自行放 OFL 字体（Noto Sans SC / 思源黑体 / 霞鹜文楷）。
