# 音频：响度、换轨、证明

## 一、成片响度

```bash
ffmpeg -hide_banner -i out/final.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|LRA:|Peak:"
```
- 目标：成片 `I` 与原歌差 ≤1 LU；一般演讲/背景音乐 -16 ~ -14 LUFS，纯背景（舞台）可以低到 -20。
- `probe.py --deliver` 会自动打印 I / LRA / true peak，并查时长漂移、fps、分辨率、音轨是否存在、末帧亮度。

## 二、换伴奏（客户最常提的二次需求）：只动音轨，画面别动

1. **先验新文件**：时长必须等于成片时长（不等就先问，节奏对不上）；记 LUFS 与峰值。
2. **本地路线**：把 `timeline.json` 的 `audio` 指向新文件（`audio_gain_db` 按需补偿），重跑 `build.py`。
   - 音频不参与任何镜头的渲染，所以**段缓存全部命中、0 段重渲**；`build.py` 每次都会重跑合片与混流（硬切无字幕时是 1 分钟内的重编码，有字幕时同理）。这正是「只换音轨」该有的成本。
   - 只有当你同时改了 `width/height/fps/crossfade_s` 才会全量重渲。
3. **MCP 路线**：见 `invideo-mcp.md` 的「换音轨」节（clear_track A1 → place_media → delete_bin_items 的 folders 必填）。
4. **证明换对了**：

```bash
python3 scripts/audio_match_check.py new_accompaniment.mp3 out/final.mp4 old_accompaniment.mp3
```
读法：
- `sample corr ≈ 1.0000` → 成片里就是这条；`≈ 0` → 不是。
- 新旧两条之间 `sample corr ≈ 0` → 是不同母带（同速同长但不同混音），不是改名。
- 包络相关（1s RMS）对两条都接近 1 → 同一首歌同一速度（没换错歌，但也分不出来，得看样本级）。

5. **画面没动也要重跑场景检测**（证明画面真没动），旧成片/旧附件删除，交付消息里写明「画面与字幕未变，审核图仍有效」。

## 三、淡入淡出与静场

- 开头淡入 0.5–1.0s：`-af "afade=t=in:st=0:d=0.8"`。
- 结尾淡出 1.5–3s：`-af "afade=t=out:st=<dur-2.5>:d=2.5"`（注意别在最后一个重音上砍）。
- 静场（全片最响之前留白）：把该段 `audio_gain_db` 单独降 6–10 dB 或在 `timeline.json` 里拆段——不要靠「把音量全压低」。

## 四、拍点测量（判断能不能按拍卡）

```bash
python3 scripts/beatgrid.py song.mp3 --out project/song_beatmap.json
python3 scripts/beatgrid.py drums.wav --out project/drums_beatmap.json   # 有分轨就用鼓轨，网格更干净
```
- 输出 `bpm / beat_confidence / beats / bars / energy_curve / peaks / valleys`。
- `beat_confidence < 1.6`：节奏稀或飘 → 别逐拍硬卡，切点放在段落/能量变化（看 peaks/valleys）。
- 打印的 `irregular beats` 是「起音对不上网格」的位置，**必须戴耳机核对**。
- `--first-downbeat <秒>`：小节线第一拍自动猜一半对一半错（军鼓 2/4 拍常比 1 拍响），自己听出来指定。
- 变速段落：数组是逐拍的，直接查数组，别用 `第一拍 + k×周期` 推算。

## 五、纯伴奏无人声（口播片）

- 标题写 instrumental 的不一定是纯伴奏。有 Demucs 就 `demucs -n htdemucs --two-stems vocals track.mp3`，再按 0.1s 窗口量人声轨相对原曲的能量；没条件就换曲。
- 需要免版税音乐：Mixkit Music（`https://assets.mixkit.co/music/<id>/<id>.mp3`），逐条看 item 页的许可声明并写进 `sources.md`。
