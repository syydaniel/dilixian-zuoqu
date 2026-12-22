"""Cut the 30°N satellite strip from NASA Blue Marble NG (July 2004, topo-bathy, 500 m) tiles A1–D1.
Run from the line project folder: python cut_strip.py <lat0> <lat1>   (e.g. lat ± 0.6)
Writes the north-up full strip (PNG) here and 6 south-up pieces (rotated 180°, so west is to the right like the
profile) to mv/public/line/strip_0..5.jpg. 240 px per degree; tiles cover 90° each, lat 90→0.
目前只支持北纬：只拼 A1–D1 这四张，南半球要用 A2–D2，还没写。
"""
import sys
from pathlib import Path
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
lat0, lat1 = float(sys.argv[1]), float(sys.argv[2])
if min(lat0, lat1) < 0:
    sys.exit(f"目前只支持北纬：{lat0} 到 {lat1} 有一段在赤道以南，A1–D1 这四张瓦片里没有。")
ROOT = Path.cwd()
SRC = ROOT / 'data/raw/bluemarble'   # NASA Blue Marble NG 2004-07 topo.bathy 3x21600 tiles A1–D1 (northern hemisphere only)
PPD = 240
r0, r1 = round((90 - lat1) * PPD), round((90 - lat0) * PPD)
strip = Image.new('RGB', (360 * PPD, r1 - r0))
for k, t in enumerate('ABCD'):
    im = Image.open(SRC / f'world.topo.bathy.200407.3x21600x21600.{t}1.jpg')
    strip.paste(im.crop((0, r0, 21600, r1)), (k * 21600, 0))
    im.close(); print(t, flush=True)
out = ROOT / f'data/derived/bluemarble_200407_lat{lat0}-{lat1}_northup.png'
strip.save(out)
south_up = strip.rotate(180)
pub = ROOT / 'mv/public/line'; pub.mkdir(parents=True, exist_ok=True)
for i in range(6):
    south_up.crop((i * 14400, 0, (i + 1) * 14400, r1 - r0)).save(pub / f'strip_{i}.jpg', quality=90)
print(out, strip.size)
