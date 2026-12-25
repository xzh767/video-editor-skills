# 免 key 找真实照片（机房 IP 实测）

## 能用的路

**1) Bing 图片搜索 HTML 反代（首选，无 key，机房 IP 能打）**

```bash
curl -s -A "<浏览器 UA>" "https://www.bing.com/images/search?q=<urlencoded>&first=1&count=30&form=ire" -o out.html
```
- 图片直链藏在 HTML 转义后的 JSON 里：`m="{&quot;…murl…&quot;}"`。
  正则 `\bm="(\{.*?\})"` → 取组 → `html.unescape` → `json.loads` → 取 `murl`。
- 去重、优先宽图；**相关性弱，第一个结果常跑题**：每个题材抓 4–8 个候选，全部下载后过三关再挑。
- 查询词卫生：避开歧义词。`golden`（金毛狗）、`chinese flag`（拼音图表）、`five star`（Star 图库）都会跑偏。用具体名词 + 场景（`city skyline dawn`、`wheat field sunrise`、`bridge morning mist`）。

**2) 已知 ID 的 CDN 直链**
- Pexels：`images.pexels.com/photos/<id>/…`（无 key、无水印）；但**搜索页**是 Cloudflare 挑战，无 API key 枚举不了 ID。
- Unsplash 同理；Picsum（`picsum.photos/id/N`）是真照片但完全没有题材控制。

**3) 客户自有素材**（永远第一优先）：官方渠道、press kit、活动照片；比任何图库都「具体」。

## 别浪费时间（机房 IP 信誉问题，退避没用）

- Wikimedia Commons API / Openverse API：429「suspect automated」（是 IP，不是频率）。
- Pexels / Pixabay 搜索页：Cloudflare「Just a moment…」。
- loremflickr：已挂（返回 HTML 错误页）。

## 落地流程

1. 下载用浏览器 UA；检查 magic bytes 与 `stat` 大小（≥80KB）→ `scripts/probe.py`。
2. 亮度：`ffmpeg -i x.jpg -frames:v 1 -vf "signalstats,metadata=print:file=-" -f null -` 抓 `YAVG=`（注意：不能加 `-v error`，否则统计行被吞）。
3. 看图：`scripts/contact_sheet.py` 出联系表 → 目视挑主题/水印/人物/方向。
4. 命名带语义 + 编号：`12_red_flag_school.jpg`；文件名只给你自己看，**别信它代表画面**。
