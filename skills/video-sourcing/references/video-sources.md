# 真实运动素材（实拍循环）

目的：给 6–10 个**真的在动**的镜头（云、风筝、麦浪、海、日出、气球），让片子在间奏处「有生气」。
不要用「静止照片 + Ken-Burns」冒充运动——那叫幻灯片。

## 可用来源：Mixkit（mixkit.co）→ Envato CDN

- Mixkit 分类页**没有** Cloudflare 挑战（Pexels/Pixabay 搜索页有，curl 直接 403）。
- 每张卡片 `<video><source>` 指向 Envato CDN，**CDN 本身可直连**：
  `https://video-previews.elements.envatousercontent.com/files/…/video_preview_h264.mp4`
  （也有 `…/h264-video-previews/<id>/<clipid>.mp4` 形态）
- 分类 URL：`https://mixkit.co/free-stock-video/<category>/`
  适合亮场景的：`clouds` `kites` `wheat` `ocean` `sun` `balloons` `city`（city 常偏暗）。
- 分辨率档：`<id>-1080.mp4` 与 `<id>-720.mp4`。**Restricted 素材只有 720p（-1080 返 403）**；`-1080` 403 不等于被墙，先试 `-720`。

## 抓取配方

1. 浏览器打开分类页，取前 4 条 mp4：
   ```js
   [...document.querySelectorAll('video')].map(v => v.querySelector('source')?.src || v.currentSrc || v.src)
     .filter(x => x && x.includes('mp4')).slice(0, 4)
   ```
   DOM 填充有抖动：等 3 秒、取不到就重试（最多 3 次，间隔 2 秒）。
2. `curl -A "<浏览器 UA>" -L --max-time 40 "<url>" -o assets/video/<name>.mp4`。
3. `ffprobe`：丢掉 <50KB 或解不了的。
4. 亮度：`ffmpeg -i clip.mp4 -vf "scale=96:54,signalstats,metadata=print:file=-" -f null -` 抓 `YAVG=`，亮场景目标 ≥95。
5. **方向检查**：1080p 档里有一半是 1080×1920 竖屏；`probe.py` 会报 `portrait`，那就换同题材另一条。竖屏素材硬塞进 16:9 会裁掉边缘。
6. 低清（640×360 / 960×540）当背景层上采到 1080p 可以接受（`lanczos`），但**要在 sources.md 注明**。

## 题材 → 镜头映射（示例）

| 段落 | 素材 |
|---|---|
| 前奏/间奏 | clouds / ocean |
| 青春段 | kites / balloons |
| 收获/复兴 | wheat |
| 黎明/向前 | sun |

## 循环入点（避免每个视频镜头都从第 0 帧开始）

`build.py` 已做：`-ss (scene_start % clip_len)` 再 `-stream_loop -1`，同一素材在不同时间入场画面不同。

## 备用：公共领域档案

`archive.org` Prelinger 收藏（公共领域影片）、NASA（公共领域，宇宙/环境镜头）、Wikimedia Commons（逐文件查许可，CC-BY 要署名）。`archive.org` 的高级搜索格式：
`https://archive.org/advancedsearch.php?q=collection:(prelinger)+AND+licenseurl:(*publicdomain*)&fl[]=identifier&rows=40&output=json`，
再用 `/metadata/<identifier>` 找 h.264 `.mp4`。**跳过片头片尾卡**；有些条目虽标 PD 但标题卡带版权行，付费用途前要确认。
