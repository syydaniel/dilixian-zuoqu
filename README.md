# 地理线作曲 Dilixian-Zuoqu

<!-- series:head 由 syydaniel/skills 生成，请到那边改 -->
<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/syydaniel/syydaniel/main/assets/banner/dilixian-zuoqu-dark.svg"><img src="https://raw.githubusercontent.com/syydaniel/syydaniel/main/assets/banner/dilixian-zuoqu-light.svg" width="100%" alt="地理线作曲：沿一条纬线走一圈，把海拔变成曲子"></picture>
<!-- /series:head -->

**沿着地球上的一条纬线走一圈，把海拔变成一首曲子。**

这是一个给 AI 助手（Claude Code、Codex 等）用的 skill。你给它一条纬线，它会交出三样东西：
- 一首曲子，每个音都能追溯到一个真实的经度和海拔；
- 一支和曲子逐帧同步的 MV；
- 讲解视频要用到的素材和数字。

整套做法只有一条铁律：**不手动改任何一个音。** 哪里听着不对，就回去改规则，再整首重新生成。旋律是地球写的，规则是人定的，乐器由 AI 演奏，混音是人做的。

第一个实例是《北纬30°》：从东海出发，往西绕地球一圈，34,706 公里，370 个旋律音，4 分 08 秒。北回归线已经实测跑通到骨架版。

<!-- series:card 由 syydaniel/skills 生成，请到那边改 -->
| 一眼看懂 | |
| --- | --- |
| 什么时候用 | 想把一条真实的纬线做成一首曲子和一支 MV |
| 什么时候用别的 | 已经有旋律，只想换地方风格，用[曲风环游](https://github.com/syydaniel/qufeng-huanyou) |
| 装好以后这样说 | 「用地理线作曲，把北回归线变成一首歌」 |
| 要准备什么 | Python 3.11 以上、曲风环游、Remotion，以及 Suno 付费档 |
| 什么电脑 | 在 Apple 芯片的 Mac 上跑过 |
| 哪里要你点头 | 每一步都停下来给你看或给你听 |
| 看视频 | [《北纬30°》是怎么做的](https://www.bilibili.com/video/BV1GU1gzJEEv/) |

装它，或者更新它（已经装过的会更新到最新，你自己的配置不会动）：

```bash
curl -fsSL https://raw.githubusercontent.com/syydaniel/skills/main/install.sh | bash -s -- dilixian-zuoqu
```

<sub>**Latitude Composer.** Follows a line of latitude around the Earth and turns the elevation into music and a synced film. Needs: Python 3.11+, Tune Around the World, Remotion, and a paid Suno plan. Runs on: Tested on Apple silicon Macs.</sub>
<!-- /series:card -->

## 八步，每一步都停下来给你看

0. **选线**：写 `line.yaml`，填纬度、起点、方向。起点选在海上，结尾才能弯回起点。
1. **取数据，做剖面**：
   - 陆地用 Copernicus GLO-90，只按 HTTP 范围读需要的几行；
   - 海底用 AWS 公开地形瓦片；
   - 纬度对齐到 1/120°，约 0.9 km。
2. **分区**：按经过的地方分成十来段，每段对应一种音阶和乐器。
3. **规则和骨架版**：海平面定在 G3，海拔开平方根以后换算成音高，越崎岖节奏越碎。这一步先出一版只按规则生成的试听。
4. **加层**：
   - 换成当地的音阶和领奏乐器，每个音最多挪一个半音，高的音永远不比低的音低；
   - 加第二声部、远山慢弦乐和鼓，每一层怎么响也由数据决定。
5. **用 Suno 一件一件地演奏**：每件乐器单独导一份谱子。每一轨都由程序逐个音和谱子比对，并配一个对照组（谱子错开或移调后再比一次）。不合格的地方也不改音，比如把鼓切成一下一下摆回谱子的位置，或者逐个音挑唱得准的版本。
6. **混音**：响度、声部平衡，最后检查旋律仍然是最清楚的那个声部。
7. **MV**（Remotion）：
   - 中间一根固定光柱，真实地形线从右往左流过，音在那段地形经过光柱的那一帧亮起；
   - 地形下面是卫星条带，背后有各地区的线描插画；
   - 最后一段大洋上，地形线弯成一个圈，绕着夜晚的地球合上。
8. **讲解视频和发布**：怎么交代分工，怎么写 AI 声明，各种数字从哪里取。

每一步要跑什么、看什么、踩过什么坑，都写在 `SKILL.md` 里。

## 安装

把这个仓库的地址发给你的 AI 助手，说「帮我安装这个 skill」。也可以手动装：

```bash
git clone https://github.com/syydaniel/dilixian-zuoqu ~/.claude/skills/dilixian-zuoqu
git clone https://github.com/syydaniel/qufeng-huanyou ~/.claude/skills/qufeng-huanyou
brew install fluid-synth
python3 -m venv ~/.venvs/dlx && ~/.venvs/dlx/bin/pip install numpy pandas pyyaml requests rasterio geopandas shapely pillow pretty_midi librosa soundfile scipy pyloudnorm pedalboard matplotlib
```

然后跟 AI 说：「用地理线作曲，把北回归线变成一首歌。」

## 需要什么

- Python 3.11 以上，以及上面那串库。
- [曲风环游 qufeng-huanyou](https://github.com/syydaniel/qufeng-huanyou)：提供各地区的音阶和乐器站点、骨架版的合成，以及音名检查。装在别处的话，设环境变量 `QUFENG_SCRIPTS`。
- Suno 付费档：第 5 步按乐器一件一件地演奏。用 Studio 需要 Premier 档。
- Remotion 工程（MV 用）：30 fps，按 1920×1080 设计，加 `--scale=2` 出 4K。MV 代码在 `mv/` 里，换线要改哪些地方见 `mv/README.md`。
- 可选：DaVinci Resolve，用来做分层工程、调色和加颗粒。
- 只在苹果芯片的 Mac 上跑过。

## 目录

```
SKILL.md            给 AI 看的总说明：八步、每步的停点、踩过的坑
line.example.yaml   一条线的配置模板
rules.example.yaml  作曲规则模板（北纬30° 定稿那一版）
scripts/            取数据、剖面、分区、作曲、导出分轨、逐音检查、修补、混音、导出 MV 数据
mv/                 MV 引擎（Remotion）和插画、卫星条带的准备工具
reference/          《北纬30°》全过程、规则书实例、Suno 逐件演奏的操作笔记
```

## 数据来源和许可

- **陆地高程**：Copernicus DEM GLO-90。© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA; all rights reserved。可以免费使用，发布时请注明。
- **海底深度**：AWS Open Data 上的 Terrain Tiles（Terrarium 格式）。署名要求见其说明文档。
- **海岸和国家多边形**：Natural Earth，公有领域。只用来判断某一点是海还是陆、属于哪个地区，画面上不画国界。
- **卫星影像**：NASA Blue Marble 和 Black Marble，公有领域。
- **乐器演奏**：由 Suno 生成，使用条件以你的 Suno 订阅条款为准。

## 已知的不足

- 分区用的是按国家猜站点的表。沿线国家碎的地方（比如萨赫勒和马格里布交替出现），要手动合并成连续的一段。
- 第 5 步需要在 Suno 的网页上手动操作，没有接口可以自动化。
- 北回归线只跑到了骨架版，后面的步骤只在北纬30° 上完整走过。
- 像不像当地的音乐、好不好听，程序指标证明不了，最后要靠耳朵判断。

<!-- series:foot 由 syydaniel/skills 生成，请到那边改 -->
## 搭着用

- **[曲风环游](https://github.com/syydaniel/qufeng-huanyou)**：必须一起装，各地区的音阶和乐器都从那里来。安装脚本会自动带上。

<sub>同系列：写稿和声音 [人味](https://github.com/syydaniel/renwei) · [开口](https://github.com/syydaniel/kaikou) · [声音克隆傻瓜包](https://github.com/syydaniel/shaguokelong-qwen-tts)；画面 [卡字](https://github.com/syydaniel/kazi) · [真实感开关](https://github.com/syydaniel/zhenshi-kaiguan) · [小卡](https://github.com/syydaniel/xiaoka)；音乐和卡点 [曲风环游](https://github.com/syydaniel/qufeng-huanyou) · 地理线作曲 · [人脸对齐快剪](https://github.com/syydaniel/face-aligned-montage)；整条流程 [套娃](https://github.com/syydaniel/taowa) · [剧组](https://github.com/syydaniel/juzu) · [对话变技能](https://github.com/syydaniel/duihua-bian-jineng)。拿不准用哪个，看[怎么选](https://github.com/syydaniel/skills#怎么选)。</sub>
<!-- /series:foot -->

## 许可

代码采用 MIT 许可。上面列出的数据和生成的音频，各自遵守各自的条款。
