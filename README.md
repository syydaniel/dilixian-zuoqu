# 地理线作曲 Dilixian-Zuoqu

<!-- series:head 由 syydaniel/skills 生成，请到那边改 -->
<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/syydaniel/syydaniel/main/assets/banner/dilixian-zuoqu-dark.svg"><img src="https://raw.githubusercontent.com/syydaniel/syydaniel/main/assets/banner/dilixian-zuoqu-light.svg" width="100%" alt="地理线作曲：把一条纬线上的海拔写成曲子"></picture>
<!-- /series:head -->

十一月中旬我刷到一篇文章，有个叫 Milan Janosov 的作者让一个三维地球在屏幕上自转，转到哪，哪里的地形就响。太平洋上没有陆地，所以有差不多七秒钟，什么声音都没有。

我就想，海底也有深有浅，也能响啊。而且不让地球转，换成沿着一条纬线走一圈，一次只响一个音，那就是旋律了。

后来做出来的是《北纬30°》，从东海出发往西绕一圈，34,706 公里，写成 4 分 08 秒，370 个音。地势越高，音越高。

[![《北纬30°》的画面，地形线经过光柱时发声](.github/preview.jpg)](https://www.bilibili.com/video/BV1GU1gzJEEv/)

第一版说实话不太好听，连我自己都有点坐不住。平原上一个音能拖满一整个小节，十一段听起来全是一个味道，根本听不出已经从中国走到墨西哥了。

旋律我没有手动改过，不好听也不改，不然就不算地球写的了。后来动的都是别的，走到哪里换哪里的音阶和乐器，山高的地方鼓点密，海上没有鼓。

演奏用的是 Suno。整个地区的谱子一次丢给它，旋律会被它改掉，拿程序一对只对上 77%，所以得一件乐器一件乐器地让它弹，十一段加起来一百多件。

想换一条线，把纬度告诉 Claude Code 或者 Codex 就行。北回归线我也跑过，只做到骨架版。

## 安装

把这个仓库的地址发给你的 AI 助手，说「帮我安装这个 skill」。也可以手动装：

```bash
curl -fsSL https://raw.githubusercontent.com/syydaniel/skills/main/install.sh | bash -s -- dilixian-zuoqu qufeng-huanyou
brew install fluid-synth
python3 -m venv ~/.venvs/dlx && ~/.venvs/dlx/bin/pip install numpy pandas pyyaml requests rasterio geopandas shapely pillow pretty_midi librosa soundfile scipy pyloudnorm pedalboard matplotlib
```

然后跟 AI 说：「用地理线作曲，把北回归线变成一首歌。」

## 怎么走完一圈

每一步做完都会停下来，让你看一眼或者听一耳朵。

0. 选线，在 `line.yaml` 里填纬度、起点和方向。起点选在海上比较好，结尾要弯回来。
1. 取海拔。陆地用 Copernicus GLO-90，海底用 AWS 的公开地形瓦片，只下载要用的那几行。
2. 沿路分成十来段，每段配一种音阶和乐器。
3. 按规则先出一版骨架。海平面是 G3，海拔开平方根再换成音高，不开平方根的话，平原和丘陵会全挤在两三个音里，只有喜马拉雅能唱出调子。
4. 换音阶、换乐器，再叠第二声部、弦乐和鼓。每个音最多挪一个半音，高的地方永远不能比低的地方唱得低。
5. 用 Suno 一件一件地弹，弹完程序逐个音跟谱子对。对不上也不改音，从它自己录的里面挑唱得准的，鼓打乱了就切开摆回去。
6. 混音，再查一遍旋律还是不是最清楚的那个声部。
7. 用 Remotion 做 MV。中间一根光柱，地形线从右往左流过它，走到太平洋，整条线慢慢弯成一个圈。
8. 做讲解视频和发布。

每一步具体跑什么，在 `SKILL.md` 里。

## 需要什么

- Python 3.11 以上，还有上面那串库。
- [曲风环游](https://github.com/syydaniel/qufeng-huanyou)，各地区的音阶和乐器都从那边来。如果装在别处，设一下环境变量 `QUFENG_SCRIPTS`。
- Suno 的付费档，第 5 步要用，想用 Studio 得 Premier 档。
- Remotion，做 MV 用。默认是 1920×1080、30 fps，加上 `--scale=2` 可以出 4K。换一条线要改哪些地方，写在 `mv/README.md` 里。MV 里的卫星条带目前只支持北纬。
- DaVinci Resolve，调色加颗粒用，没有也行。

我只在苹果芯片的 Mac 上跑过。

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

## 还不行的地方

- 分段是按国家猜的，沿线国家太碎的话会乱，萨赫勒和马格里布交替出现的那一段就得手动合并。
- 第 5 步要在 Suno 网页上自己点，它没有接口，挺费手的。
- 乐器都是 AI 照着谱子弹的，没有请乐手，有些地方听着不够地道。

<!-- series:foot 由 syydaniel/skills 生成，请到那边改 -->
讲它的视频在 B 站：[《北纬30°》是怎么做的](https://www.bilibili.com/video/BV1GU1gzJEEv/)。

我做视频用的其他 skill 都放在[这里](https://github.com/syydaniel/skills)。

<sub>In English: writes music from the elevation along a line of latitude and makes a synced video. The docs are in Chinese.</sub>
<!-- /series:foot -->

## 许可

代码采用 MIT 许可。数据和生成的音频要遵守上面各自的条款。
