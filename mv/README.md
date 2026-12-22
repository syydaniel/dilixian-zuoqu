# MV 引擎（Remotion）

`src/lat30/` 是《北纬30°》MV 的原样代码，4K 成片已经验证过。换一条线时，把它复制进 Remotion 工程的 `src/`，在 `Root.tsx` 里注册 `Lat30Film`（时长 `FILM_FRAMES`），再按下表改。

## 数据从哪来

| 文件 | 谁生成 | 放到哪 |
|---|---|---|
| `mv_data.json` | `scripts/export_mv.py` | `public/lat30/`（代码里写死的是 `lat30/`，可以整体改名） |
| `tracks.json` | `scripts/export_tracks.py` | 同上 |
| `release.wav` | 定稿母带（`export_mv.py` 会复制） | 同上 |
| `strip_0..5.jpg` | `tools/cut_strip.py`（NASA Blue Marble NG 2004-07，南在上） | 同上 |
| `earth_night_8k.jpg` | NASA Black Marble 2016，等距圆柱投影 | 同上 |
| `scene/*.png` 和 `scene/manifest.json` | 插画按 `tools/插画brief_示例.md` 生成（附参考图），再用 `tools/prep.py` 转成透明底；manifest 写每张图挂在哪个经度、哪个地区 | 同上 |
| `vo_open.wav` | 开头三句话的配音（可选） | 同上 |

## 只适用于北纬30°、换线要改的地方

| 文件 | 改什么 |
|---|---|
| `Film.tsx` 第 22–24 行 | `T_SUMMIT / T_LOW / T_ABYSS` 是三个极值点的母带时间，`T_BEND0 / T_BEND1` 是最后一段大洋开始弯成圈的两个小节线，`T_END` 是片尾卡出现的时间。从 `mv_data.json` 的 `notes` 和 `regions` 里取 |
| `Film.tsx` 开头字幕（约 165 行） | 三句开场白和英文 |
| `Film.tsx` 条带说明和片尾卡（约 245、268 行） | 纬度范围、公里数、音符数 |
| `Film.tsx` 极值点大字（约 350–400 行） | 计数动画的终点值（5904、−74、−6091），改成这条线的数 |
| `places.ts` | 地名表：城市、河流、地形，每个带经度。**只写地名，不画国界、不点国家名** |
| `scenery.ts` | 每个地区插画的染色 |
| `globe.tsx`、`NightEarth.tsx` | 进度环画在哪条纬线上。纬度从 `mv_data.json` 的 `meta.lat` 读，检查一下有没有写死的地方 |
| `scripts/export_parts.py` 的 `PARTS` | 每个地区由哪件乐器演奏哪个声部，键是 `suno/midi/regions/` 里的文件名 |
| `scripts/mix_region.py` 的 `MIXES` | 每个地区每件乐器的电平、声像、混响和高通 |
| `scripts/comp_stems.py` 的 `CHOICE` | 用到这个脚本才改：每件乐器用哪一版。现在只写了东亚那一段 |
| `scripts/export_mv.py` 的 `INFO` 和它下面三行 | 地区的中文名、音阶、领奏乐器；尾声的起止秒数（245、252）和经度（123） |
| `scripts/export_tracks.py` 的 `REG` | 每个地区的分轨目录、`levels.json` 和起止秒数；`ZH`、`OVR` 是乐器的中文名，有新乐器就补 |
| `tools/render_layers.sh`、`tools/resolve_lat30.py` | 成片文件名（`北纬30_MV_4K_v4.mp4`）、总长（261.8 秒、7854 帧）、音乐晚几秒进来（7.8 秒），还有达芬奇的工程名和时间线名 |
| `scripts/cover_ring.py` 最后几行 | 封面上的标题和小字 |
| `tools/cut_strip.py` | 目前只支持北纬，南纬的线会直接提示并退出 |

## 画面规范（《北纬30°》定稿时作者确认过的）

- 深蓝黑底，有空气感：雾、体积光、细颗粒。辉光、颗粒和调色留到达芬奇里做。
- 中间一根固定光柱，地形线从右往左流过，音在格子经过光柱的那一帧亮起。
- 卫星条带紧贴在地形下面，跟着地形上下动；地名在条带下面，走到光柱时放大高亮。
- 地球在右上角，兼作进度环；读数靠在光柱右边，带「附近」地名。
- 海上的地名也放在条带下面；×5（大洋压缩）和低于海平面的数字要加深色衬底。
- 最后一段大洋上，地形线弯成一个圈，绕着夜晚的地球合上；最深的音落在圈快合上的地方。

## 出片

```bash
# 整片 4K（30 fps，设计尺寸 1920×1080）
caffeinate -dims npx remotion render Lat30Film out/full/北纬30_MV_4K_v4.mp4 --scale=2 --chrome-mode=headless-shell --gl=angle
# 分层：V1 画面底层 / V2 地名 alpha / V3 HUD alpha（ProRes 4444），外加音频分轨
bash tools/render_layers.sh
```

达芬奇工程用 `tools/resolve_lat30.py` 搭：V1–V3 分层，V4 参考（关着）；A1 混音，A2 配音，A3 音乐。它要在达芬奇里面跑，终端里直接 `python` 会报找不到 `resolve`。打开达芬奇的「工作区 → 控制台」，选 Py3，输入：

```python
import os; os.environ['DLX_MV_OUT'] = '/绝对路径/out'
exec(open('/绝对路径/tools/resolve_lat30.py').read()); print(result)
```

- `Lat30Film` 的 `layer` 属性有四个值：`all | base | labels | hud`。
- Resolve 用脚本设不了播放帧率。办法是：导出 drp → 改帧率 → 再导入。
- 出片后做断帧扫描，响度 −14.5 LUFS 左右。
