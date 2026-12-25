# 致谢与来源（CREDITS）

这个包不是从零想出来的。它把社区里十几份高价值 skill 的做法，按「**真实素材 + 精确时间码 + 可编辑交付**」这条线重新组织，并补上那些只有真交付过才会知道的东西。逐条列出，方便读者回原始仓库深入。

## 直接借鉴的做法（按仓库）

| 仓库 | 借了什么 | 落在本包哪里 |
|---|---|---|
| [archerzjp-dev/lyric-mv-kit](https://github.com/archerzjp-dev/lyric-mv-kit) | 「先定三条」（画面是 t 的纯函数 / 时间按内容查不写秒数 / 一镜一主角一强调色）；流程步 0–8 与每步交付物；拍点量取的三条算法与「精度标准」；逐字时间的精度分档与自检（≥8 处抽查、误差 50ms 手修）；「歌词做进画面」手法库；三方向静帧拍板；审片清单 | `video-director/SKILL.md` 流程、`references/lyric-sync.md`、`video-editing/references/lyric-typography.md`、`video-styles/references/direction.md` |
| [0xpratzyy/subtle](https://github.com/0xpratzyy/subtle) | 字幕按「每页背后实测亮度」自适应加 halo/scrim；cut-aware（字幕页不跨硬切）；数字规范化与「每页只高亮一个重点」；`\kf` 卡拉OK 的样式取向 | `scripts/lrc2ass.py` 的 `--scrim` 描边与 `subs_band`、`video-styles/references/type-in-motion.md` |
| [ZiadAbdelkarim/beat-synced-edit](https://github.com/ZiadAbdelkarim/beat-synced-edit) | 四段式管线（音频分析 → 素材打标 → EDL 计划 → 渲染）；能量峰谷匹配高能镜；`--beat-stride` 控制切点密度；「参考片只取用户点名的那一样，抽帧看后再匹配」 | `scripts/beatgrid.py`（用标准库重写了拍点/能量/峰谷）、`video-director/references/cut-planning.md` §四 |
| [chenqianshinian/music-mv-studio](https://github.com/chenqianshinian/music-mv-studio) | 导演五层与空间配额；特写 ≤20%；「字幕与实唱先校准再排」；一屏一行 ≤12 汉字与拆 cue 优先；`doctor.py` **真渲染汉字验字体**；亮字阈值（暖白只有 158 最暗通道）会假报；血泪清单里「目视放行会出事」 | `scripts/doctor.py`、`video-director/references/cut-planning.md` §三、`video-editing/references/lyric-typography.md` §六 |
| [crawfordxx/xiaoma-studio](https://github.com/crawfordxx/xiaoma-studio) | 「题材 → 原型」选型表与 10 个原型的配方；一底一前景一强调、暗底不用纯黑、亮底不用纯白；手机可读性字号下限；安全边距 | `video-styles/references/direction.md` |
| [iart-ai/kinetic-typography-skills](https://github.com/iart-ai/kinetic-typography-skills) | 四种入场技法与 400–600ms / 行 60–100 / 词 40–70 / 字 20–40ms 的时长表；总入场 ≤800ms；拆字破坏无障碍要加 `aria-label` | `video-styles/references/type-in-motion.md` |
| [edotheDev/claude-video-kit](https://github.com/edotheDev/claude-video-kit) | 「defaults to avoid」（linear 缓动 / 同时起停 / 等时长 / 默认 wiggle）；「一个模型听不见声音，所以每个关于声音的结论都要量」；archive.org / Wikimedia / NASA 的真实素材来源与授权口径 | `video-styles/references/motion-craft.md`、`video-sourcing/references/video-sources.md`、`video-editing/references/audio-and-mix.md` |
| [Phantom-Con-Artist/unparalleled-motion-design](https://github.com/Phantom-Con-Artist/unparalleled-motion-design) | 四档禁令（确定性/可读性/安全/审美）与「例外必须写明因为」；「禁字没做完就切走」「禁盖住上一版好文件」「禁未跑通低清就精修」 | `video-styles/references/bans.md` |
| [TheMarco/claude-music-video](https://github.com/TheMarco/claude-music-video) | archive.org 高级搜索与 Prelinger 收藏的查法；「每支片子的历史记录防止重复上一支的封面/字体/版式」 | `video-sourcing/references/video-sources.md` |
| [iamaanahmad/agents-video-editing-skills](https://github.com/iamaanahmad/agents-video-editing-skills) | 把「路由（选路线）→ 工具 → 手艺」拆成可并行的 skill 结构；本包 `skills/` 分层受此启发 | 仓库结构 |
| [vincentsch/explainroo](https://github.com/vincentsch/explainroo) | 「用户给的素材当输入，脚本是场景」的极简入口；先列硬限制再动手 | `video-director/references/brief.md` |
| [Viprasol-Tech/claude-video-editing-skills](https://github.com/Viprasol-Tech/claude-video-editing-skills) | 把 craft / timeline / color 分成 references 的组织法 | `skills/*/references/` |

## 本包原创（社区对照后确认的空白点）

以下内容在 746 个视频 skill 仓库里检索为 0 命中（`QRC` / `LRC` / `卡拉OK` / `换伴奏` / `InVideo` / `现场大屏` / `相册式 slideshow` / `Ken Burns`），是本包自己的经验与实现：

- `scripts/lrc_tool.py`：LRC/QRC 时间戳的平移/定标/分段/单行编辑 + 单调性断言 + LRC→QRC 近似（含 QRC 行重叠、末行 `"/>` 尾巴这两个固定陷阱的处理）。
- `scripts/lrc2ass.py`：QRC 逐字时间 → ASS `\kf` 卡拉OK；字号自动；亮底底条；**libass 里 Primary=已唱 / Secondary=未唱**（两次渲染反证）；实测「白字在 YAVG 245 白底上必须底条」。
- `scripts/beatgrid.py`：纯标准库的拍点/能量/峰谷（无 librosa/aubio/GPU），用最小二乘把拍点精确到 10ms 网格；合成点击轨实测 120.00 BPM、拍点误差 0ms。
- `scripts/probe.py`：素材合同（magic bytes / 竖屏 / 分辨率 / YAVG）与成片交付校验（时长漂移 / fps / 响度 R128 / 末帧亮度）二合一。
- `scripts/contact_sheet.py`：**分页带标签**审核拼图（每格写镜号/起止秒/素材/歌词锚点），既是审计工具也是给「手机播不了视频」客户的交付物。
- `scripts/doctor.py`：真渲染「中」「永」比对位图识别 tofu；检查 ffmpeg 滤镜/libass/磁盘。
- `scripts/audio_match_check.py`：包络 + 对齐后样本级相关，证明成片里到底是哪条音轨（旧新两版伴奏响度几乎一样时唯一可靠的办法）。
- `templates/build.py`：**hash 键**段缓存（内容+参数+脚本 mtime）、半重叠 xfade 时间守恒、ASS 字幕在合片阶段烧+底条、并行渲染、CJK 字体自动探测、单文件零依赖（客户 Windows 机可自建）。
- `video-editing/references/invideo-mcp.md`：InVideo MCP 的帧取整 6 帧累积补偿公式、collection vs window 的 64KB 截断、中文字体装媒体库、字幕底条 alpha 档、keyframe lane 绝对坐标、换音轨的 `folders` 必填。
- `video-sourcing/references/`：Mixkit 卡片 → Envato CDN 的抓法、老/新 id 两套下载 URL、Restricted 只有 720p、Bing 图片 HTML 反代解析与「哪些源在机房 IP 上是死的」。

## 字体与素材

本包不分发任何字体或素材。示例中的字体请自行从各自来源获取（Noto Sans SC: SIL OFL 1.1）。

## 许可

本包代码与文档为 MIT。被借鉴仓库的代码/文档版权归各自作者所有，此处仅做方法与经验的引用与再组织。
