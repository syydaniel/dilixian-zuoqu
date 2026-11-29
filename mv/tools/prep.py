"""White-on-black line art -> white-on-alpha PNG for the MV scenery layer.
Run: python prep.py <src dir> <out dir>
Figures (*_fig*.png) are cropped to their drawing with a small margin so the feet sit on the bottom edge;
panoramas (*_sky.png) keep their frame and get a soft fade at the left/right ends.
"""
import sys, glob, os
import numpy as np
from PIL import Image
src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
for f in sorted(glob.glob(os.path.join(src, '*.png'))):
    name = os.path.basename(f)
    g = np.asarray(Image.open(f).convert('L')).astype(np.float32) / 255
    a = np.clip((g - 0.06) / 0.94, 0, 1) ** 0.9  # black -> transparent, faint paper noise gone
    if '_fig' in name:
        ys, xs = np.where(a > 0.15)
        m = 12
        y0, y1 = max(0, ys.min() - m), min(a.shape[0], ys.max() + 2)
        x0, x1 = max(0, xs.min() - m), min(a.shape[1], xs.max() + m)
        a = a[y0:y1, x0:x1]
    else:
        ys = np.where(a.max(1) > 0.15)[0]
        a = a[max(0, ys.min() - 8): ys.max() + 4]
        w = a.shape[1]; e = int(w * 0.12)
        ramp = np.ones(w, np.float32); ramp[:e] = np.linspace(0, 1, e) ** 1.5; ramp[-e:] = np.linspace(1, 0, e) ** 1.5
        a = a * ramp[None, :]
    rgba = np.zeros(a.shape + (4,), np.uint8); rgba[..., :3] = 255; rgba[..., 3] = (a * 255).round()
    Image.fromarray(rgba).save(os.path.join(out, name), optimize=True)
    print(name, a.shape[::-1])
