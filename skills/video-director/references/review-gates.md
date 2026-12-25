# 审片闸门与交付

## 一、交付前的 5 道闸门（不许跳，除非客户明确说「跳过质检直接出」）

**闸门 1 — 素材合同**（每件素材，进时间线之前）

```bash
python3 scripts/probe.py assets/photos/*.jpg assets/video/*.mp4 --json assets_report.json
```
- FAIL：magic bytes 不对（网页存成 .jpg）、<80KB、无画面、YAVG <75（亮场硬门）、竖屏视频当 16:9 素材。
- WARN：YAVG <95（不够亮）、静图 <1920×1080（上采会糊）、竖屏。
- **名字会骗人**：抓来的 `school.jpg` 可能是耳机人像，`dusk.jpg` 可能是纽约天际线。必须出联系表并看图：

```bash
python3 scripts/contact_sheet.py --out assets_sheet.jpg --cols 4 --page-size 16 --cell 480x270 assets/photos/*.jpg assets/video/*.mp4
```

**闸门 2 — 三方向静帧拍板**（渲染整片之前）：三个真正不同的方向（母题/材质/拍法不同，不是换色），每个一张**真渲染**静帧，写清推荐哪个。

**闸门 3 — 成片抽样审片**（不需要播视频，靠拼图也能审）

```bash
python3 scripts/contact_sheet.py --out review_01-14.jpg --spec shots.json --cols 3 --page-size 14 --cell 533x300 \
        --title "《片名》 1920x1080 211.4s"
```
- 每页 14 格、3 列、每格 533×300；`label` = `#03 12.4-16.0 03_flag.jpg`，`sub` = 该镜歌词锚点。
- **抽帧必须来自最终导出 MP4**（不是时间线的 `capture`，那个常带时间码水印）。
- 改任何一镜/加字幕/换素材后**重出这三张**，交付时和成片一起发。

**闸门 4 — 反查成片**

```bash
# 硬切点 vs 设计（±0.12s 内算过；叠化检测不到属正常）
ffmpeg -i out/final.mp4 -vf "select='gt(scene,0.18)',showinfo" -an -f null - 2>&1 | grep -o "pts_time:[0-9.]*"
# 交付合同
python3 scripts/probe.py --deliver out/final.mp4 --expect-duration 211.4 --expect-fps 30 --expect-w 1920 --expect-h 1080
```
`probe --deliver` 会报：时长漂移、fps、分辨率、有无音轨、**EBU R128 响度**、末帧亮度（防黑尾）。

**闸门 5 — 字幕在真画面上**

抽 3 帧（句首 +0.3s / 句中 / 句尾 −0.3s）确认：在安全区内、无豆腐块、已唱亮未唱暗、亮背景有底条。
字体不靠「文件存在」判断，靠 `python3 scripts/doctor.py` 真渲染「中」「永」比对位图。

## 二、交付清单

| 项 | 为什么 |
|---|---|
| `final.mp4` | 成片；`-shortest` 后总长必须等于歌长（±2s 以内并在 README 说明） |
| `project/`（`timeline.json` + `build.py` + `lyrics.ass` + README） | 客户能自己改、自己压 |
| `assets/`（只留在用的） | 别把 60 个候选素材都塞进 zip |
| `review_*.jpg` | 手机播不了也能审 |
| `sources.md` | 每个素材来源/授权/是否 Restricted；字体是否 OFL |
| README 里的「没看过什么」 | 例如「未以正常速度完整播放；未看 4K 的 1:1」——如实写 |

交付话术模板：

```
成片：final.mp4（1920×1080@30，211.40s，音轨 -14.2 LUFS，末帧 YAVG 132）
可自建工程：project.zip（解压后 cd project && python3 build.py，需要 ffmpeg ≥4.4）
审核图：review_01-14.jpg / review_15-28.jpg / review_29-42.jpg
切点反查：28 个硬切全部命中（±0.12s）
素材授权：22 张客户自带 + 10 段 Mixkit（其中 2 段 Restricted 仅 720p，已上采并在 sources.md 标注）
未看过：未以正常速度完整播放全片
```

## 三、磁盘与缓存卫生

- 素材上传进 MCP 之后，本地副本就可以删（bin 里已有）；交付后删旧版成片、中间导出，只留当前成片 + project + 审核图。
- 清完看一次 `df`，再开下一轮。
- `build.py` 的段缓存是 hash 键（内容+参数+脚本 mtime），换素材/改脚本会自动重渲；**别手动删 `out/seg_*`，除非你要强制全量重渲**。

## 四、二次交付（换伴奏 / 改一句 / 换一镜）

| 客户要求 | 只动什么 | 必须重跑什么 |
|---|---|---|
| 换伴奏 | 只换音轨 | `audio_match_check.py` 证明成片里是新音轨；重跑场景检测确认画面没动 |
| 改一句歌词 | 只改 `lyrics.ass` 对应 Dialogue；必要时 `lrc_tool.py single` | 烧字幕那一步重渲（`build.py` 会因为有 `subs_ass` 重做 combine）；重出审核图 |
| 换一镜 | 改 `timeline.json` 一镜 + 素材 | 只重渲那一镜（hash 自动失效）；重出审核图；重跑场景检测 |
| 换分辨率 | 改 `width/height` | 全部重渲（hash 里含 W/H） |

「画面没变」时审核图不重出，但**必须在交付消息里写明**「画面与字幕未变，审核图仍有效」。
