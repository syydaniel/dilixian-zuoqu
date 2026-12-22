---
name: dilixian-zuoqu
description: 地理线作曲：沿地球上的一条纬线（任意纬度）取真实海拔，按事先写好的规则作曲（海拔定音高、崎岖定节奏、走到哪里换哪里的音阶和乐器），用 Suno 一件乐器一件乐器地演奏、程序逐音检查（带对照组）、不改音地修补和混音，再用 Remotion 做成和音乐逐帧同步的 MV（地形线流过光柱、卫星条带、线描插画、最后弯成一个圈），以及讲解视频。用户说「把北纬 XX 度变成一首歌」「沿着赤道/回归线/某条纬线作曲」「把海拔变成音乐」「地形作曲」「数据声音化做成 MV」「用地理线作曲做一条」「换一条线再做一首」时使用。
---

# 地理线作曲（dilixian-zuoqu）

给一条纬线，产出：
- 一首每个音都能追溯到经度和海拔的曲子；
- 一支和它逐帧同步的 MV；
- 讲解视频要用的素材和数字。

第一个实例是《北纬30°》：34,706 公里，370 个旋律音，4 分 08 秒。全过程见 `reference/北纬30_整首曲子是怎么做出来的.md`。

第 1 到 3 步已经用北回归线（23.44°N，从台湾外海往西）实测跑通：Copernicus 读了 312 块瓦片，最高点在台湾中央山脉（约 3,730 m），骨架版 299 个音，3 分 52 秒。

**唯一的铁律：不手动改任何一个音。** 哪里听着不对，就回去改规则参数，再整首重新生成，同时把版本号加一。旋律是地球写的，规则是人定的，音色是 Suno 弹的，混音是人做的。讲解和简介里都这样分工说明。

## 前提

| 要什么 | 用来做什么 |
|---|---|
| Python 3.11+，装 `numpy pandas pyyaml requests rasterio geopandas shapely pillow pretty_midi librosa soundfile scipy pyloudnorm pedalboard matplotlib` | 全部脚本 |
| 「曲风环游」skill（`~/.claude/skills/qufeng-huanyou`），以及 PATH 里的 `fluidsynth` | 地区站点、骨架试听的合成、音名命中检查。路径不同就设 `QUFENG_SCRIPTS` |
| Suno 付费档（Studio 要 Premier），用 Chrome 打开 | 一件一件地演奏，具体见第 5 步 |
| Remotion 工程，30 fps，设计尺寸 1920×1080，`--scale=2` 出 4K | MV |
| DaVinci Resolve（可选） | 分层工程、调色和颗粒 |

所有脚本都在**一条线的项目目录**里运行，目录里放 `line.yaml`，模板是 `line.example.yaml`。脚本统一写作 `python $S/scripts/<名字>.py`，其中 `S=~/.claude/skills/dilixian-zuoqu`。项目目录结构见 `scripts/common.py` 开头。

## 八步，每步停下来给作者看

### 0. 选线

照 `line.example.yaml` 写 `line.yaml`，要填：
- 名字、纬度、起点经度、方向（往西或往东）；
- `band_deg`：远山声部往线南北看多宽，默认 ±0.5°。

起点选在海岸外，曲子从海上开始，绕一圈再回到岸边，结尾才能弯成圈。

选线时先查两件事：
- 这条线上有没有流传的说法，比如「神秘纬线」。要用的话，先拿坐标核实，讲解里如实说明。
- 沿途的地形和文化够不够丰富。全是海的线，旋律会很单调。

### 1. 取数据，做剖面

```bash
python $S/scripts/fetch_dem.py        # ne / ter / cop 三样都取
python $S/scripts/profile.py          # → data/derived/profile.csv、segments.csv、profile.png
```

- 数据来源：陆地用 Copernicus GLO-90，只按 HTTP 范围读需要的几行；海底用 AWS Terrarium z9；国家多边形用 Natural Earth，只用来判断海还是陆、属于哪个地区，**画面上不画国界**。
- 纬度会对齐到 1/120°，约 0.9 km。
- **停下来给作者看 `profile.png`**：最高点、最低的陆地、最深的海各在哪里，经过哪些地区。这三个极值点就是曲子的三个高光。

### 2. 分区

```bash
python $S/scripts/regions_draft.py    # 打印经过的国家和 regions.map 草稿
```

- 分区按「同一种音阶和领奏乐器能不能讲通」来分，不按国界。名字用地区或地形名（「西亚」「马格里布」），不在画面上点国家名。
- 太短的陆地段并进前后的地区，两段大洋之间的小岛按岛屿事件处理（规则里的 `min_land_region_km`）。同一个站来回切换（北回归线实测：萨赫勒、马格里布交替出现）就把它们并成一个地区。
- 没有现成站点的地区，照 `scripts/stations.py` 里 persia / rast / gnawa / norteno 的写法新写一个。站点只能挪音（`smap`），不能改走向。

### 3. 规则和骨架版（v0）

把 `rules.example.yaml` 复制成项目里的 `rules.yaml`。第一版把 `layers:` 整段删掉，`version: v0`；把第 2 步的 `regions.map` 和 `style` 填进去。

```bash
python $S/scripts/compose.py rules.yaml   # → out/v0/notes.json、score.json、regions.json、midi/、full.wav
```

规则的核心（参数都在 yaml 里）：

| 规则 | 参数 | 为什么这样定 |
|---|---|---|
| 时间等于距离：陆地 50 km 一拍，大洋 250 km 一拍 | `time.*` | 大洋不压缩的话，会占掉一半时长 |
| 音高等于海拔，海平面是 G3，用平方根曲线 | `pitch.*` | 大部分陆地都不高，照直线比例换算，平原、丘陵、盆地会挤在两三个音里 |
| 节奏等于崎岖：起伏低于 25 m 是四分音符，高于 150 m 是十六分音符 | `rhythm.thresholds_m` | 山区又高又密，平原又低又稀 |
| 换音阶时每个音最多挪一个半音；同一地区里，地势高的音不能比地势低的音更低 | 站点的 `smap` | 走向不变 |

**停下来给作者听 `full.wav`。** 骨架版不好听是正常的。《北纬30°》的 v0 有三个毛病：
- 平原上一个音拖满一小节；
- 海底的音太低，糊成一片；
- 各段都是一个味道，听不出走到了哪里。

v1 就是针对这三条改的，看下一步。

### 4. 加层（v1）

`rules.yaml` 换成 `version: v1`，打开 `layers:`。每一层怎么响都由数据决定：

| 层 | 由什么决定 |
|---|---|
| 支声 | 局部起伏，平地上不出声 |
| 远山声部 | 南北 `band_deg` 范围内的最高点 |
| 铺底空五度 | 地区主音 |
| 鼓 | 这一小节的平均海拔，海上没有鼓 |
| 强弱 | 坡度，上坡渐强 |
| 高原层 | 海拔 3,000 m 以上 |
| 退场 | 低于海平面时伴奏退场（卡塔拉洼地那种时刻） |
| 陆地轮廓动机 | 全线陆地分 6 段的平均海拔 |
| 海岸刮奏、三个极值点的提示音 | 海陆交界、数据极值 |

参数说明写在 `rules.example.yaml` 的注释里，完整规则书见 `reference/规则书_北纬30实例.md`。

```bash
python $S/scripts/compose.py rules.yaml
python $S/scripts/check30.py v1      # 混出来的音频里，旋律还是不是最清楚的声部（命中率对比对照组）
```

- 合格线：旋律命中 ≥ 0.85，并且比对照组高 0.25 以上。后加的层盖住旋律，就压低这一层，不动旋律。
- **停下来给作者听。**

### 5. Suno 一件一件地演奏，逐音检查，不改音地修补

整支乐队一次生成，Suno 会改旋律：《北纬30°》东亚段只对上 0.77。**一次只演奏一件乐器**才能做到 1.00。

```bash
python $S/scripts/export_midi.py v1
python $S/scripts/export_parts.py v1 <地区>   # parts/<地区>/：每件乐器一个 MIDI、zero/ 版本、parts.md 提示词
```

Suno Studio 的操作见 `reference/Suno_逐件演奏.md`。要点有四条：
- **用 zero 文件**，也就是第一个音挪到 0:00 的版本。Suno 会把音频推迟到「第一个音的时间 × 1.25」才开始，前面的音全部丢掉。原因是它按 120 BPM 去读 96 BPM 的工程。
- 一个工程超过约 65 条轨就会卡。每个地区开一个新工程。
- 提示词写明以下几点：
  - 真实录音、单件乐器、严格按谱、不移八度、从第一个音直接开始；
  - 铺底类乐器写「只用右手，最低音 C4」；
  - 长音少的声部，把每个音的音名和时间都写进提示词。
- 每次生成两个版本，先检查，再决定提交哪个。

下载回来之后：

```bash
python $S/scripts/place_clips.py <地区>                     # 按 shift_s 放回全曲时间线
python $S/scripts/check_stem.py <stem.wav> <part.mid>        # 逐音检查，带错位和移调对照组
```

| 声部 | 检查方法 | 合格线 |
|---|---|---|
| 旋律类 | 音名命中 | ≥ 0.85，且比对照组高 0.25 以上 |
| 和弦和铺底 | 每 1.25 秒的音名占比，和移调对照比 | 明显高于对照组 |
| 低音 | 精确音高，含八度 | 尽量高 |
| 鼓 | 起音命中 | 接近 1.00 |

不合格就修补。**修补只剪辑音频，不改音**，原版留在 `clips_v1/`：

| 工具 | 用在什么情况 |
|---|---|
| `drum_oneshots.py` | 鼓手不看谱。从它自己的录音里切出单下敲击，按亮度分组，摆回谱面位置 |
| `pitched_oneshots.py` | 钟琴这类短音不准。取一下干净的敲击，按谱移调 |
| `comp_repeat.py` | 一句弹对了，重复的那句弹错。复制弹对的那句 |
| `swell_env.py` | 海浪鼓这类质感乐器。按谱做音量包络 |
| `comp_notes.py` | 两个版本各有对的地方。逐音挑更准的那段 |
| `comp_stems.py` | 开头晚了。用 zero 版本补上开头 |

另外两件事：
- Suno 会自己加低音嗡鸣，印度风格最明显。检查前先减掉持续不变的能量；混音时，每件乐器在它最低的谱面音以下做高通。
- 修补后还不合格，就重做、只用对的部分，或者压低音量只当音色用。每一种处理都记下来。

### 6. 混音

```bash
T=out/v1/suno/takes
python $S/scripts/mix_region.py $T/<地区>/stems <t0> <t1> $T/<地区>/mix_v1.wav   # 每件乐器按测量结果定电平，带声像和混响
python $S/scripts/join_regions.py $T/joined_v1.wav $T/<地区一>/mix_v1.wav:<t0> $T/<地区二>/mix_v1.wav:<t0> …   # 连成一首，−14 LUFS，峰值 −1 dBFS
```

- 混完以后，旋律是不是最清楚的那个声部要靠耳朵听，电平可以看 `levels.json`。`check30.py` 查的是合成的骨架版，查不到这里的混音。
- `<t0> <t1>` 是这个地区在曲子里的起止秒数，看 `notes.json` 的 `runs`。文件名要以 `v1.wav` 结尾，第 7 步的 `export_tracks.py` 靠它找电平记录。
- `mix_region.py` 里的 `MIXES` 表要按这条线的地区和乐器重写。电平按测量来定：每件乐器先按有效 RMS 归一，再设成比领奏低多少 dB。不要只凭耳朵。
- **停下来给作者听整首。** 定稿以后再做发布用的母带（音乐平台发布包：WAV、FLAC、mp3、封面、滚动坐标歌词）。

### 7. MV

```bash
python $S/scripts/export_mv.py       # → mv/public/line/mv_data.json：每个剖面格、每个音的发布时间
python $S/scripts/export_tracks.py   # → tracks.json：每一轨的起音，给画面脉动用
python $S/mv/tools/cut_strip.py <lat-0.6> <lat+0.6>    # NASA Blue Marble 卫星条带，南在上；瓦片先放进 data/raw/bluemarble/
```

`cut_strip.py` 目前只支持北纬，南纬的线这一步做不了。

**换了线，这几张写死的表都要重写**（现在填的是《北纬30°》的地区、乐器和秒数）：
- 第 5 步 `export_parts.py` 的 `PARTS`；用到 `comp_stems.py` 的话还有 `CHOICE`；
- 第 6 步 `mix_region.py` 的 `MIXES`；
- 第 7 步 `export_mv.py` 的 `INFO` 和尾声的秒数、经度，`export_tracks.py` 的 `REG`；
- 封面 `cover_ring.py` 里的标题和小字（「北纬30°」那几行）。

表没改就跑，脚本会提示缺了哪个地区；尾声的秒数和封面的字不会提示，自己记着改。

MV 引擎在 `mv/src/lat30/`，是《北纬30°》的原样代码，复制进 Remotion 工程的 `src/` 再改。说明见 `mv/README.md`：哪些地方只适用于北纬30°，换一条线要改什么。

画面规范：
- 中间一根固定光柱，真实的地形线从右往左流过它，音在格子经过光柱的那一帧亮起，逐帧对齐。
- 每一层音乐都是同一片地面的一层：远山、细丝、地面脉动。
- 卫星条带南在上，相当于面朝南看这条线；地名在条带下面。
- 每个地区一套白色线描插画，用 `mv/tools/插画brief_示例.md` 生成，生成时附参考图，再用 `prep.py` 转成透明底。
- 最后一段大洋上，地形线弯成一个圈，绕着夜晚的地球合上。

**不画国界**；地名只用城市、河流、地形。

出片：
- 分层渲染用 `mv/tools/render_layers.sh`，出画面底层、地名 alpha、HUD alpha 三层；
- 达芬奇工程用 `mv/tools/resolve_lat30.py`，要在达芬奇的控制台里跑，跑法见 `mv/README.md`；
- 每次出片后做断帧扫描，响度定在 −14.5 LUFS 左右。

**停点：** 风格帧 → 35 秒样片 → 4K 成片。

### 8. 讲解视频和发布

- 讲解视频用「剧组」（`juzu`，横屏 B 站）或「making-of-explainer」（竖屏）做。按灵感 → 工具 → 规则 → 骨架版 → 加层 → 检查 AI → 画面 → 收尾的顺序讲。
- 讲解里要说的数字，从 `reference/北纬30_整首曲子是怎么做出来的.md` 那样的过程记录里取，不凭印象写。
- **AI 声明**要写清楚：乐器音色是 Suno 弹的，插画是 AI 生成的，配音如果是 AI 也要写。不要说成「AI 作曲」，旋律来自数据和规则。
- 数据署名：
  - Copernicus DEM GLO-90：© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA；
  - Mapzen Terrain Tiles（AWS Open Data）；
  - NASA Blue Marble 和 Black Marble。
- 上传、发布、推送仓库之前先问作者。

## 踩过的坑（都是实测）

- **Suno 的开头偏移**：音频从「第一个音的时间 × 1.25」才开始。一律用 zero 文件，下载后按 `shift_s` 放回。
- **工程轨道上限**：约 65 条，超过以后生成和导出都失败。
- **Esc 会关掉 Magic Bar**，之后打的字会触发 Studio 的快捷键（空格是播放，M 是静音）。打字前先点一下提示词框。
- **按 Escape 以后网页缓存的是加密的 m4a**，要用「下载 WAV」或「导出」，不要抓网络缓存。
- **音名命中会被调性骗**：碰巧落在调里也能拿高分，所以一定要带错位和移调对照组。
- **短促的弹拨音**，pYIN 测音高不可靠，要人耳复查。
- **平方根曲线**是 v0 能听的关键；**连音最长 2 拍**（v0 是 4 拍），平原才不空。
- **海底音区**往下 18 个半音就够了，24 个会糊。
- 画面和音乐用**同一份时间数据**（`mv_data.json`），不要靠频谱分析去对齐。
- 讲解视频里**不要一直强调精确数字**，说结论，数字交给画面当出处。

## 文件

```
SKILL.md                这份说明
line.example.yaml       一条线的配置模板
rules.example.yaml      作曲规则模板（《北纬30°》v1 的参数，带注释）
scripts/                取数据、剖面、分区草稿、作曲、导出、Suno 检查和修补、混音、MV 数据
mv/                     MV 引擎（Remotion，《北纬30°》原样）和出片工具，见 mv/README.md
reference/              北纬30° 全过程记录、规则书、Suno 操作笔记
```
