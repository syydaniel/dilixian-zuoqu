"""Join the finished region mixes into one continuous preview on the song's global timeline.

Run from 作曲/: .venv/bin/python join_regions.py <out.wav> <region_mix.wav>:<t0_s> [...]
- Each region mix (from mix_region.py) starts at its region's core start t0 and carries a 2 s fading tail; mixes are placed at
  t0 and summed, so each tail overlaps the next region's opening (no gap, no hard cut).
- No tempo change: every region is on the same 96 BPM grid, so bar lines run straight through the joins.
- Master: −14 LUFS, peak ceiling −1 dBFS (same limiter as mix_region.py).
"""
import sys
import numpy as np, soundfile as sf, pyloudnorm as pyln
from scipy.ndimage import maximum_filter1d, uniform_filter1d

out = sys.argv[1]; items = [(a.rsplit(":", 1)[0], float(a.rsplit(":", 1)[1])) for a in sys.argv[2:]]
T0 = min(t for _, t in items); sr = None; parts = []
for f, t in items:
    x, s = sf.read(f, always_2d=True); sr = sr or s; assert s == sr
    parts.append((int(round((t - T0) * sr)), x))
L = max(a + len(x) for a, x in parts); mix = np.zeros((L, 2))
for a, x in parts: mix[a:a + len(x)] += x
meter = pyln.Meter(sr); mix *= 10 ** ((-14 - meter.integrated_loudness(mix)) / 20)
for _ in range(3):
    pk = maximum_filter1d(np.abs(mix).max(1), int(.005 * sr) * 2 + 1)
    mix *= uniform_filter1d(np.minimum(1.0, .891 / np.maximum(pk, 1e-9)), int(.005 * sr) * 2 + 1)[:, None]
mix = np.clip(mix, -.891, .891)
sf.write(out, mix.astype(np.float32), sr)
print(f"{out}: starts at song {T0}s, {L/sr:.1f}s, {meter.integrated_loudness(mix):.1f} LUFS, joins at " + ", ".join(f"{t}s" for _, t in items[1:]))
