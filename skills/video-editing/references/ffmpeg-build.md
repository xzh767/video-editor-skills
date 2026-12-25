# ffmpeg 渲染引擎（build.py 内部）

## 一条命令的三段结构

1. **每镜一段**：`out/seg_<id>_<hash>.mp4`
   - `photo:` / `gen:` → `-loop 1 -framerate FPS -i img -t dur` → `scale=1.125W × 1.125H`（cover 裁切）→ `zoompan`（`d=1`，z 表达式按帧走）→ `format=yuv420p,setsar=1`
   - `video:` → `-stream_loop -1 -ss (start % len) -i clip -t dur` → `scale/crop/fps`，**不再 zoompan**
   - 关键词卡：`eq=brightness=-0.10:saturation=0.92` +（该素材 YAVG≥110 时）半透明底条 `drawbox` + `drawtext`（淡入 0.7s + 上浮 16px）+ 可选细强调线（`drawbox`，数字坐标）
2. **合片**：`concat`（硬切）或 `xfade` 链（叠化）；有 `subs_ass` 时在这一步烧 `subtitles=`（可前置 `drawbox` 底条）
3. **混音**：`-c:v copy -c:a aac -b:a 192k -shortest`（`audio_gain_db` 用 `-af volume=`）

## 时间守恒（叠化唯一正确的做法）

设 N 镜，设计区间 `[s_i, e_i]`，叠化 `T`：

```
rs_i = s_i - (T/2 if i>0 else 0)
re_i = e_i + (T/2 if i<N-1 else 0)   # 末镜不加
总长 = Σ(re_i - rs_i) - (N-1)*T = Σ(e_i - s_i)
```
`xfade` 的 `offset = 累计时长 - T`，最后一个 output label 必须被 `-map`。

## 性能与并发

- 1080p 单镜 zoompan 约 30–50s（CPU 重）。30+ 镜 = 20 分钟量级 → **放后台跑**，别在前台等。
- `build.py` 线程池上限 4；机器核少就自动降。四个 ffmpeg 并行会吃满 CPU，别同时再做别的重活。
- 先冒烟：`python3 build.py 01 03`（指定镜 id 只渲这几镜），再全量。

## crf / 码率 / 体积

- 中间段 `crf 19 preset veryfast`：质量够、速度快；最终由客户平台再转码。
- 体积 ≈ 码率 × 时长。4 分钟 1080p30 crf19 通常 60–120MB；客户要 4K 时先算 `df`。
- 颗粒/细密排线/粒子很吃码率；干净的画面同码率更好看。

## 常见报错对照

| 现象 | 原因 | 修法 |
|---|---|---|
| `output 0 unconnected` | xfade 链最后 label 没 `-map` | `-map "[vN]"` |
| `Invalid argument` rc −22 | `drawbox` 引用了 `text_w/text_h` | 坐标预先算成数字 |
| `SyntaxError` 在 ffmpeg 串里 | Python f-string 里嵌了 `{...}` 表达式 | 先算值再格式化 |
| 改了卡片样式但没生效 | 段文件被按文件名缓存了 | 本引擎 hash 键自动失效；若手动改名，删 `out/seg_*` |
| 字幕被切在镜边界断掉 | 在段内烧了字幕 | 只在 combine 阶段烧 |
| 叠化后总长变短 | 没做 T/2 半重叠延长 | 见上公式 |
| 视频镜边缘炸/黑边 | 竖屏 1080×1920 素材硬塞 16:9 | `probe.py` 报 portrait，换素材 |
| 背景音乐比画面短 | `-shortest` 截到较短的流 | 断言音轨时长 ≥ 设计总长 |
| 中文变成方框 | 没字体或字体缺字 | `doctor.py` 真渲染「中/永」 |
| 暗部脏 / 字边糊 | zoompan 源没预放大 | 1.125× 预放大后再 zoompan |

## 目录约定（交付 zip 内）

```
<project>/
  project/   build.py  timeline.json  lyrics.ass  README.md
  assets/    photos/ video/ gen/ audio/ fonts/
  out/       demo_final.mp4  review_*.jpg   (seg_* 不进 zip)
```
