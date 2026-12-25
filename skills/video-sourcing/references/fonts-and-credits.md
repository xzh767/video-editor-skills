# 字体、署名与来源记录

## 字体许可（最容易被忽略，最容易出事）

- **只用 OFL / Apache 字体**：Noto Sans SC（思源黑体）、Source Han Sans/Serif、LXGW WenKai（霞鹜文楷）、ZCOOL XiaoWei（站酷小薇）、马善政/志莽行书（OFL 档）。
- **不要**华文行楷、微软雅黑、方正系——需要商业授权。渲染进画面风险低，**重新分发字体文件才是真风险**。
- 交付包里放字体文件时，同时放它的 `OFL.txt`；只放**子集**（`pyftsubset`，只取片中用到的字）。
  子集缺字**不会报错**而是悄悄回退系统字体——所以标题、署名、全角空格这些「歌词以外的字」一定要先加进字表。
- 中文字体文件很大（10–20MB），交付 zip 里只放一个主字体即可。

## 字体验证（文件存在 ≠ 能画汉字）

```bash
python3 scripts/doctor.py            # 真渲染「中」「永」比对位图，缺字时两字是同一个豆腐块
```

## sources.md 模板（每个素材一行）

```markdown
| 文件 | 来源 | 授权级别 | 备注 |
|---|---|---|---|
| photos/03_harbor.jpg | bing: harbor dawn | C | 抓取，未核实商用授权，仅内部使用 |
| video/07_clouds.mp4 | mixkit.co/free-stock-video/clouds/ (id 12345) | C-Restricted | 仅 720p，已上采 1080p |
| photos/12_wheat.jpg | 客户提供 | A | 客户自有 |
| fonts/NotoSansSC.ttf | Google Fonts | A (OFL 1.1) | 随包分发，附 OFL.txt |
| audio/ref.mp3 | 客户提供（伴奏版） | A | 文件时长 211.40s |
```

## 音乐与声音

- 客户给歌 → 用客户的，别替换。多版本（转调版/伴奏版）必须指定，写进 brief。
- 需要免版税音乐：Mixkit Music，文件直链形态 `https://assets.mixkit.co/music/<id>/<id>.mp3`，页面 JSON-LD 里核对 free licence；把许可写进 sources.md。
- 口播底下要纯伴奏：**不要靠标题判断**（实测标题写 instrumental 的也可能有人声）。有 Demucs 就分离出 vocals 轨、逐 0.1s 窗口量人声能量；没条件就换曲。
- 响度：口头交付时给 EBU R128 的 `I`（LUFS）；和原歌比 ±1 LU 内算一致（`probe.py --deliver` 已打印）。
