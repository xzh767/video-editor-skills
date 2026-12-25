# 歌词时间码工程（LRC / QRC → 帧级卡点）

核心事实：**40 ms 眼睛就能看出「慢半拍」，80 ms 是事故。** 所以时间码要「量」，不要「估」，更不要用语音转写当对齐。

## 一、校准（改已有时间码）

工具：`scripts/lrc_tool.py`。每次只做一件事，改完自动断言时间戳单调并打印改动处的上下文三行。

```bash
python3 scripts/lrc_tool.py check  lyrics.qrc            # 解析 + 单调性 + 负数
python3 scripts/lrc_tool.py shift  in.lrc out.lrc --by +0.80          # 整体后移（加）
python3 scripts/lrc_tool.py shift  in.lrc out.lrc --by -0.35 --from-line "Wu oh oh" --occurrence 2
python3 scripts/lrc_tool.py anchor in.lrc out.lrc --line "03:19.40" --to 03:20.20   # 客户给目标时间
python3 scripts/lrc_tool.py single in.lrc out.lrc --line 12 --to 00:10.50           # 只改这一句
python3 scripts/lrc_tool.py toqrc  in.lrc out.qrc        # 没有 QRC 时的近似（逐字均分）
```

约定（写死，避免歧义）：

- `--by` 永远是**秒**：`+0.80` 后移，`-0.35` 前移。客户说「快了」= 文件偏晚 = 要减。
- 时间戳：`mm:ss.cc`、`mm.ss.cc`（三段）、`10.5s` 秒。**两个点 `10.50` 按 LRC 习惯读作 10 分 50 秒**；要 10.5 秒请写 `10.5s`。
- 客户给的是**锚点**（「这句应该是 03:19.40」）而不是偏移量时，用 `anchor`，不要自己算差值。
- 局部改（`--from-line` / `single`）在**最新版**上叠加；整体重算（`anchor`/大偏移）从**原始基准**重生成，不要在已偏移文件上叠大偏移。

**QRC 的两个固定陷阱**（都会污染字幕）：

1. `LyricContent="…"/>` 抽出来后，**最后一行文本会拖着 `"/>`**，渲染前必须 `re.sub(r'["/<>]+$', '', txt)`（`lrc2ass.py` 已处理）。
2. QRC 相邻句**时间会重叠**（例如 211.03 起 3.16s 与 212.95 起重叠 1.2s）。单轨字幕放不下时，把前一句的 end 截到下一句 start（`lrc2ass.py` 已做，并保证每条 cue 至少 0.3s）。

## 二、烧进画面（QRC → ASS `\kf`）

```bash
python3 scripts/lrc2ass.py lyrics.qrc -o project/lyrics.ass --font assets/fonts/NotoSansSC.ttf --scrim 0x80
ffmpeg -i video.mp4 -vf "subtitles=project/lyrics.ass:fontsdir=assets/fonts" -c:a copy out.mp4
```

- `\kf` 让每个字按 QRC 的逐字时长**扫亮**（卡拉OK）。样式上 `PrimaryColour` = 已唱、`SecondaryColour` = 未唱（本仓已用两次渲染反证过：已唱部分渲染 PrimaryColour）。
- 只有 LRC（句级）时：加 `--even` 做句内均分近似（**精度 100–300 ms，别拿它当逐字卡点**）；不加 `--even` 就是整句一次性出现。
- `--scrim 0x80` 是 50% 黑描边（软光晕），在**中暗背景**足够；**亮背景必须再叠底条**（`timeline.json` 里 `subs_band: 0.45`，`build.py` 会在字幕带位置画半透明黑条）——实测白字在 YAVG 245 的白底上，描边再粗也读不出来。
- 字号自动：按最长句（≤ `--max-chars 12` 汉字量）算 `min(H*0.075, 0.78W/units)`；**句子太长要拆句，不要缩字号**。
- 安全区：`margin_v = 0.072H`（底）/ `0.045H`（顶），左右 `0.05W`；9:16 把底部留到 0.20H。

## 三、校验（交付前必做）

1. **改完时间码**：`lrc_tool.py check` 必须 OK；抽首行/锚点行/末行肉眼对数。
2. **烧完字幕**：抽 3 帧（句首后 0.3s / 句中 / 句尾前 0.3s）看是否在安全区、有没有豆腐块、亮暗是否与已唱/未唱一致。
3. **切点是否真对齐**（成片反查）：

```bash
ffmpeg -i out/final.mp4 -vf "select='gt(scene,0.18)',showinfo" -an -f null - 2>&1 | grep -o "pts_time:[0-9.]*"
```
把硬切时间与 QRC 句首表逐点比：**±0.12s 以内算过**。叠化（xfade）边界检测不到属正常，只查硬切。检测到的切点与设计**完全一致**时，就别再怀疑转场——「越往后越不对」是设计问题（等分切），回去按句首重排。

4. **没有 QRC 时的拍点法**：`beatgrid.py` → 每 8 小节打印速度与「起音对不上网格」的位置，那几处必须戴耳机核对；小节线第一拍自动猜一半对一半错（军鼓常在 2/4 拍比 1 拍还响），听出第一个强拍后用 `--first-downbeat <秒>` 指定。
5. **聚拢度 < 1.6 的歌**（节奏稀/飘）：不要逐拍硬卡，切点放在段落与能量变化上（看 `peaks` / `valleys`）。
