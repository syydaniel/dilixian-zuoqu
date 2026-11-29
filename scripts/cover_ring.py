"""Release cover: the whole 30°N loop drawn as one ring from the real elevation profile.

Run from 作曲/: .venv/bin/python cover_ring.py <out.jpg> [size]
- Angle = distance along the route (start at the top = East China Sea 123°E, clockwise = heading west, as the song goes).
- Radius = the same square-root curve the melody uses for pitch (rules_v1.yaml): above sea level the ring bulges out,
  below it dips in. So the outline of the ring is the shape of the melody.
- Land is warm (gold → white with height), ocean cool (cyan → deep blue with depth). Soft glow from blurred copies.
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
out = sys.argv[1]; W = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
df = pd.read_csv(DER / "profile.csv")
km = df.route_km.to_numpy(); e = df.elev.to_numpy(); land = (df.medium == "land").to_numpy()
ang = -np.pi / 2 + 2 * np.pi * km / km.max()            # top, clockwise on screen (y grows downward)
up = 30 * np.sqrt(np.clip(e, 0, None) / 7000); dn = 18 * np.sqrt(np.clip(-e, 0, None) / 9200)   # semitones, as in the rules
s = np.where(e >= 0, up, -dn)
C = W / 2; R0 = W * 0.30; k = W * 0.0062                  # base ring = sea level, k px per semitone
r = R0 + k * s

def col(i):
    if land[i]:
        t = min(1.0, max(0.0, s[i] / 28)); a = np.array([255, 176, 64]); b = np.array([255, 232, 196])
    else:
        t = min(1.0, -s[i] / 18); a = np.array([70, 214, 255]); b = np.array([30, 70, 200])
    return tuple(int(v) for v in a + (b - a) * t)

bg = Image.new("RGB", (W, W)); px = np.zeros((W, W, 3), np.float32)
yy, xx = np.mgrid[0:W, 0:W]; d = np.hypot(xx - C, yy - C) / (W * 0.75)
bgc = np.stack([8 + 18 * (1 - d), 12 + 22 * (1 - d), 28 + 46 * (1 - d)], -1).clip(0, 255)
bg = Image.fromarray(bgc.astype(np.uint8))

layer = Image.new("RGB", (W, W), (0, 0, 0)); g = ImageDraw.Draw(layer)
step = 3
for i in range(0, len(km) - step, step):                  # radial spokes from the sea-level ring to the terrain
    x0, y0 = C + R0 * np.cos(ang[i]), C + R0 * np.sin(ang[i])
    x1, y1 = C + r[i] * np.cos(ang[i]), C + r[i] * np.sin(ang[i])
    g.line([(x0, y0), (x1, y1)], fill=tuple(int(v * .30) for v in col(i)), width=max(1, W // 1500))
pts = [(C + r[i] * np.cos(ang[i]), C + r[i] * np.sin(ang[i])) for i in range(0, len(km), 2)]
for i in range(len(pts) - 1):                             # the outline = the melody's shape
    g.line([pts[i], pts[i + 1]], fill=col(i * 2), width=max(2, W // 500))
g.ellipse([C - R0, C - R0, C + R0, C + R0], outline=(120, 150, 190), width=max(1, W // 1200))   # sea level

glow = layer.filter(ImageFilter.GaussianBlur(W / 120)); glow2 = layer.filter(ImageFilter.GaussianBlur(W / 40))
img = np.asarray(bg, np.float32) + np.asarray(glow2, np.float32) * .55 + np.asarray(glow, np.float32) * .6 + np.asarray(layer, np.float32)
img = Image.fromarray(img.clip(0, 255).astype(np.uint8))

f = "/System/Library/Fonts/Hiragino Sans GB.ttc"
T = ImageDraw.Draw(img)
def ctext(y, s, size, fill, idx=1):
    ft = ImageFont.truetype(f, size, index=idx); w = T.textlength(s, font=ft); T.text((C - w / 2, y), s, font=ft, fill=fill)
ctext(W * 0.435, "北纬30°", int(W * 0.082), (255, 255, 255))
ctext(W * 0.535, "海拔写成的旋律", int(W * 0.030), (255, 214, 150), 0)
ctext(W * 0.905, "沿北纬 30° 绕地球一圈 · 34,707 km · 每个音都来自真实海拔", int(W * 0.019), (170, 190, 215), 0)
# start marker at the top: East China Sea, where the loop begins and ends
T.ellipse([C - W * .008, C - R0 - W * .008, C + W * .008, C - R0 + W * .008], fill=(255, 255, 255))
img.save(out, quality=95, subsampling=0)
print(out, img.size, "highest ring point", round(float(e.max())), "m; deepest", round(float(e.min())), "m")
