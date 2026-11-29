"""Shape a sustained-texture Suno take (ocean drum, wind, rain stick) into one swell per MIDI note.

Run from 作曲/: .venv/bin/python swell_env.py <region> <nn_id> [rise_fraction]
- Used when the texture's timbre is right but its own swells do not line up with the written notes.
- For every MIDI note: gain rises from 0 to velocity/vmax over rise_fraction of the note (sine), then falls back to 0 by the
  note's end (cosine). Notes overlap only at the joins, so each written note is one wave. Outside any note the gain is 0.
- No note is changed: times and velocities come from the MIDI; only the audio's loudness is shaped. Original kept in clips_v1/.
Region 7 (2026-11-28): ocean drum, Suno's take pulsed every 1.25 s instead of one wave per 2.5 s note.
"""
import shutil, sys
from pathlib import Path
import numpy as np, soundfile as sf, pretty_midi as pm

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
region, nid = sys.argv[1], sys.argv[2]; rise = float(sys.argv[3]) if len(sys.argv) > 3 else .45
T = HERE / f"out/{VER}/suno/takes/{region}"; (T / "clips_v1").mkdir(exist_ok=True)
if not (T / "clips_v1" / f"{nid}.wav").exists(): shutil.copy2(T / "clips" / f"{nid}.wav", T / "clips_v1" / f"{nid}.wav")
x, sr = sf.read(T / "clips_v1" / f"{nid}.wav", always_2d=True)
notes = pm.PrettyMIDI(str(HERE / f"out/{VER}/suno/parts/{region}/zero/{nid}z.mid")).instruments[0].notes
vmax = max(n.velocity for n in notes); g = np.zeros(len(x))
for n in notes:
    a, b = int(n.start * sr), min(len(x), int(n.end * sr)); L = b - a
    if L <= 0: continue
    r = max(1, int(L * rise)); env = np.concatenate([np.sin(np.linspace(0, np.pi / 2, r)) ** 2, np.cos(np.linspace(0, np.pi / 2, L - r)) ** 2])
    g[a:b] = np.maximum(g[a:b], env * n.velocity / vmax)
sf.write(T / "clips" / f"{nid}.wav", x * g[:, None], sr, subtype="FLOAT")
print(f"{nid}: {len(notes)} swells shaped (rise {rise:.0%} of each note)")
