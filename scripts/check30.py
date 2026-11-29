"""Self-check for a composed version: trace, monotonicity, melody survival, region stats, listening clips.

Run from 作曲/:  .venv/bin/python check30.py [version]
Writes out/<version>/check.json, check_plot.png and clips/<nn>_<region>.wav (≤30 s each).
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.stats import spearmanr

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
import stations  # noqa: F401,E402  (sys.path for 曲风环游)
import check as hy  # noqa: E402

ver = sys.argv[1] if len(sys.argv) > 1 else "v0"
OUT = HERE / "out" / ver
N = json.load(open(OUT / "notes.json"))
notes = [n for n in N["notes"] if not n.get("coda")]
res = {}

# 1. monotonic: elevation → raw pitch (before quantisation) and → final pitch
e = np.array([n["elev"] for n in notes]); raw = np.array([n["raw"] for n in notes]); q = np.array([n["semi"] for n in notes])
p = np.array([n["p"] for n in notes])
res["spearman_elev_raw"] = round(float(spearmanr(e, raw)[0]), 4)
res["spearman_elev_quant"] = round(float(spearmanr(e, q)[0]), 4)
res["spearman_elev_played"] = round(float(spearmanr(e, p)[0]), 4)
order = np.argsort(e); res["monotonic_violations_quant"] = int(np.sum(np.diff(q[order]) < 0))
res["monotonic_violations_played"] = int(np.sum(np.diff(p[order]) < -1e-6))

# 2. traceability: every note has a longitude span, elevation and country
res["notes"] = len(notes)
res["untraceable"] = sum(1 for n in notes if not (n.get("lon0") is not None and n.get("country")))

# 3. melody survival in the skeleton mix (曲风环游 check.py metric)
y = hy.load(OUT / "full.wav"); c = hy.chroma(y)
sc = [dict(t=n["t"], d=n["d"], p=n["p"]) for n in N["notes"]]
land_sc = [dict(t=n["t"], d=n["d"], p=n["p"]) for n in N["notes"] if n["region"] != "ocean"]
res["hit_land"] = round(hy.hit_rate(c, land_sc), 3); res["ctrl_land"] = round(hy.ctrl_rate(c, land_sc), 3)

# 4. per-region stats
reg = []
for r in N["runs"]:
    mine = [n for n in notes if r["bar0"] * 4 <= n["beat"] < r["bar1"] * 4]
    beats = (r["bar1"] - r["bar0"]) * 4
    ps = [n["p"] for n in mine]
    reg.append(dict(zh=r["zh"], seconds=round(r["t1"] - r["t0"], 1), notes=len(mine), notes_per_bar=round(len(mine) / (beats / 4), 2),
                    pitch_lo=min(ps) if ps else None, pitch_hi=max(ps) if ps else None,
                    distinct=len(set(round(x, 1) for x in ps)), longest_note_beats=max((n["dur"] for n in mine), default=0),
                    rest_beats=round(beats - sum(n["dur"] for n in mine), 2)))
res["regions"] = reg
json.dump(res, open(OUT / "check.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "regions"}, ensure_ascii=False))
for r in reg: print(r)

# 5. plot: terrain vs melody on the same time axis
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "Arial Unicode MS"]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(24, 8), dpi=100, sharex=True)
for n in N["notes"]:
    col = "#2c5d8a" if n["region"] == "ocean" else ("#999" if n.get("coda") else "#7a4f2a")
    a1.plot([n["t"], n["t"] + n["d"]], [n["elev"]] * 2, color=col, lw=2)
    a2.plot([n["t"], n["t"] + n["d"]], [n["p"]] * 2, color=col, lw=3)
for r in N["runs"]:
    for a in (a1, a2): a.axvline(r["t0"], color="#ccc", lw=.8)
    a1.text(r["t0"] + 1, 6300, r["zh"], fontsize=9)
for x in N["islands"]:
    a2.plot(x["beat"] * 60 / N["bpm"], 60 + x["semi"], "r*", ms=12)
a1.set_ylabel("音符对应的平均海拔（米）"); a2.set_ylabel("实际演奏音高（MIDI）"); a2.set_xlabel("时间（秒）")
fig.suptitle(f"北纬30° {ver}：上=每个音符来自的地形，下=它被演奏的音高（同一时间轴）")
fig.tight_layout(); fig.savefig(OUT / "check_plot.png")

# 6. listening clips, one per region (≤30 s, starts one bar in so the crossfade is over)
(OUT / "clips").mkdir(exist_ok=True)
a, sr = sf.read(OUT / "full.wav", always_2d=True)
bar = 240 / N["bpm"]
for i, r in enumerate(N["runs"]):
    t0 = r["t0"] + (bar if i else 0); t1 = min(r["t1"], t0 + 30)
    seg = a[int(t0 * sr):int(t1 * sr)].copy(); f = int(.3 * sr)
    seg[:f] *= np.linspace(0, 1, f)[:, None]; seg[-f:] *= np.linspace(1, 0, f)[:, None]
    sf.write(OUT / f"clips/{i:02d}_{r['zh'].replace('—', '-').replace('·', '')}.wav", seg.astype(np.float32), sr)
print("clips:", len(N["runs"]))
