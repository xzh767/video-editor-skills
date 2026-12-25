---
name: video-sourcing
description: Use when a video needs real photos, real motion footage, fonts or music — where to get them without an API key, how to check licence, and the verification gate every asset must pass before it enters a timeline.
---

# Video Sourcing

**规则：真实优先、具体优先、看得见才算数。** 抓来的素材一律过三关：magic bytes + 尺寸 → 亮度 YAVG → 联系表看图（主题/水印/竖屏/人物）。没过关的一句话都不用。

## When to use

- 客户素材不够（缺 5–25 个镜头），需要补真实照片或实拍运动镜。
- 需要免版权音乐/环境声/字体，或需要确认「这个素材能不能用于公开/商业发布」。
- 一个素材「文件名看着对但画面对不上」（这是常态，不是例外）。

## 工具与顺序

```bash
# 1) 抓：见 references/photo-sources.md / video-sources.md
# 2) 合同：magic bytes / 尺寸 / 方向 / YAVG / 分辨率
python3 scripts/probe.py assets/photos/*.jpg assets/video/*.mp4 --json assets_report.json
# 3) 看图：分页联系表 -> 逐页目视（主题、水印、人物、外国地标、竖屏裁切）
python3 scripts/contact_sheet.py --out cand_sheet.jpg --cols 4 --page-size 16 --cell 480x270 assets/photos/*.jpg
```

**三关判据**

| 关 | 硬门 | 目标 |
|---|---|---|
| 格式 | magic bytes 是 JPEG/PNG/MP4；≥80KB；能 ffprobe | 静图 ≥1920×1080；视频 ≥1280×720 |
| 亮度 | 亮场景 YAVG ≥75 | ≥95（「亮、干净、有生气」） |
| 画面 | 无可见水印/logo；主题对得上 | 无水印、无人脸特写、无外国地标、无商标 |

## 授权：三级务实处理（写进 `sources.md`）

| 级别 | 什么 | 怎么用 |
|---|---|---|
| A 自由 | 自有素材、客户提供、CC0/PD、政府公共领域（NASA 等） | 记来源即可 |
| B 站点免版税 | Mixkit/Pexels/Pixabay 的免费档 | 记 URL + 站点；下载时注意 Free vs Restricted |
| C 受限 | Mixkit **Restricted**、只有 720p 的档、内部/非公开发布场景 | **记录并标注**；向客户说明「仅限内部使用，未核实公开发布授权」；需要公开发布时必须换 A/B |

原则：**先问用途，再决定能不能用 C**。用途明确为内部放映、不公开发布时 C 可用（并在交付里如实标注哪几镜属 C 级、授权未核实）；要公开发布就只用 A/B。永不删掉 `sources.md`。

## References

- `references/photo-sources.md` — 免 key 图片来源、哪些从机房 IP 打不通、Bing 抓取反代解析与查询卫生
- `references/video-sources.md` — Mixkit 卡片→Envato CDN 抓法、分类与题材映射、竖屏/低清处理、循环入点
- `references/fonts-and-credits.md` — 字体许可证（只用 OFL）、子集化、来源署名写法
