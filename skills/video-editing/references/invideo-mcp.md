# InVideo MCP 时间线（可选路线）实战

前提：你已接上 InVideo 的远程 MCP（其他接口形态相同的时间线 MCP 编辑器可类推，细节以 InVideo 为例）。免费档可以上传自有素材、多轨编辑、导出视频（0 credits）；**不要用平台的 AI 生成**（要 credits、且会改你的画面）。

## 什么时候值得走这条

- 客户要**多轨分层**（画面 V1、字幕 V3、音轨 A1 分开改）、要平台自带的转场/调色、或要在网页里继续手工精修。
- 要交付「时间线链接」而不是文件。
- 不适合：只要一个能自建的工程 zip（走 `build.py`，更快更可复现）。

## 一次完整重建的顺序

1. **shotlist**：cut 取 QRC 行起点；无词/间奏段保持不断（只在段落边界与句首切）；断言素材唯一；每镜 `clip 时长 ≥ 镜头时长 + 0.1s`。
2. **上传**（每个素材一次）：
   `start_upload{file_name,size}` → HTTP PUT 到返回的 `upload_url`（`content-type: application/octet-stream`，带浏览器 UA）→ `complete_upload{upload_id, parts:[{part_number:1, etag}]}` → `add_media{url: timeline_url, upload_id}` → 返回 bin id（`m36…`）。
   - 重排时**先在旧 `media_map.json` 查同素材有没有 bin，有就复用**，别重复上传。
   - 本地副本在确认 bin id 后即可删（省盘）。
3. **重建时间线**：`edit_timeline` 批 ops → `clear_track V1` → N × `place_media{track:'V1', at_f:0, source_start_seconds, source_end_seconds, mode:'append'}` → 读回 clip id → `add_transition{left_clip, right_clip, type:'fade', in_f:18, out_f:18}` → `fill_frame` → 可选 `edit_grade` + `set_grade_parameter`。
   **只 clear V1**：V3 字幕层、A1 音轨一律不动（重排画面不该波及它们；做完核对字幕条数与音轨还在）。
4. **帧对齐公式（必用）**：`place_media` 的时长按 `ceil((src_out−src_in)×30)` 取整，40 镜累积能漂 6 帧。
   做法：目标帧 `F_i = round(cut_i×30)`，`nf = F_i − F_{i−1}`，令 `src_out = src_in + nf/30 − 0.005` → ceil 恰好 `nf` 帧，边界 0 失配。
5. **读回校验用 `collection` 模式**：`get_timeline{mode:'collection', collection:'clip', limit:300, byte_budget:262144}`。
   - `mode:'window'` 有 65536 字节上限，只回前 ~24 条——「少了一半镜头」多半是截断不是没加上。
   - `collection:'audio_clip'` 查音轨；每条断言 `start_f == at_f 且 end_f == at_f + nf`；`check_timeline` findings 应为空。
6. **删旧**：`delete_clip{clip, mode:'leave_gap'|'close_gap', linked:false}`（`mode` 与 `linked` 都必填）；`delete_bin_items{assets:['m<id>'], folders:[]}`——**`folders` 必填**，给空数组，否则 `Required property folders was not present`。
7. **导出**：`export{format:'video', options:{timeline_id, quality:'1080', fps:30, file_name, encode_quality:'good'}, idempotency_key}` → 约每 60s `read{url: watch_url}` 直到 `status:completed` → 下载 `export.files[0].file`（1080p 4 分钟约 3 分钟导出，0 credits）。
8. **终检**：`ffprobe`（1920×1080/30fps/帧数/时长/AAC）→ `volumedetect` → 场景检测 `select='gt(scene,0.18)',showinfo`（只该命中硬切；叠化检不出属正常；烟花/舞狮这类高运动镜头会多检几帧，别当错切）→ 抽每镜中点帧做联系表复核（**抽成片 MP4 的帧**，不是 `capture`——`capture` 常带时间码水印）。

## 字幕层（V3）里的坑

- `add_text` 只吃 `track/start_f/end_f/text/style`，默认垂直居中且没有定位字段 → 逐条再发 `set_position{clip, x:0, y:-435}` 才能放顶部。
- 字号单位是 px；平台**不会自动换行也不会自动缩字**。13 字句在 1440px 宽上限下会自动缩到 ~108px。要精确：自己按字体 bbox 量宽度，或干脆**控制 ≤12 字并拆句**。
- **中文字体**：平台媒体库自带的只有拉丁字体（Inter/Roboto/…），中文会**部分缺字**（不是全豆腐，是某些字消失）。用
  `add_media{url: timeline_url, media_url: <ttf 的公网链接>, mime_type: 'font/ttf'}` 把中文字体装进媒体库（返回 `f13` 这类 id）。
  jsDelivr 的 `google/fonts@main/ofl/<family>/<Family>-<Weight>.ttf` 可用；带方括号的可变字体路径会 403/404。站酷小薇（ZCOOL XiaoWei）适合做字幕。
- **亮背景白字看不清**（地球、烟花、云海、雪）：必须加 `background_color:'#000000A6'` 半透明黑底条；实测 `0x59` 太淡、`0x8C` 仍会被白烟花穿透，**0x8C–0xA6 是默认档**。
- 微动画：`set_keyframes{clip, property:'opacity', points:[start:0 → +5f:1 → end-5f:1 → end:0]}`；上浮用 `add_keyframe_lane{parent:clip, parent_kind:'video_clip', property:'position_y', default_value:y}` + `add_keyframes{lane, points:[{time_seconds:0, value:y-10},{time_seconds:0.267, value:y}]}`（lane 值是**绝对坐标**）。
- `set_text_style` 只改你传进去的那个 key，其他样式项保持不动。

## 换音轨（只换伴奏不动画面）

1. `ffprobe` 新 mp3：时长必须等于成片时长；记 LUFS/峰值。
2. 上传：`start_upload` → PUT → `complete_upload` → `add_media{url, timeline_id:'T1', upload_id}` → 新 bin id。
3. `edit_timeline`：`clear_track A1` → `place_media{asset:<新bin>, track:'A1', at_f:0, source_start_seconds:0, source_end_seconds:<成片秒数>, mode:'overwrite', linked_audio:false}`。
4. `delete_bin_items{assets:['m<旧bin>'], folders:[]}`。
5. 读回：`get_timeline{mode:'collection', collection:'audio_clip'}` → 只剩新 bin 那一条；`check_timeline` findings 为空。
6. 导出后用 `scripts/audio_match_check.py` 证明是新音轨；画面没动也重跑一次场景检测。

## 好习惯

- 所有 MCP 调用写进 `project/invideo_rpc.py` 之类的工程脚本，**别放 `/tmp` 或会被清理的 scratch 目录**（24h 未访问会被清掉，脚本中途消失）。
- bin 会累积（m2…m97），命名记进 `media_map_vN.json`；弃用的音频/素材用 `delete_bin_items` 清。
- 导出后的成片要改名成 `*_v2.mp4` 之类的新路径，**不要覆盖上一版好文件**（截断/导出失败时你还有退路）。
