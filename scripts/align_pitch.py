"""Exact-pitch alignment of a pitched Suno stem vs its MIDI: for shifts in ±10 s (step 0.04 s), the share of MIDI notes (≥0.2 s)
whose median pYIN pitch in the shifted window is the right semitone (octave errors allowed as 'pc'). Run from 作曲/:
.venv/bin/python align_pitch.py <stems_dir> <parts_dir> name1 name2 ...
"""
import sys, json
from pathlib import Path
import numpy as np, librosa, pretty_midi as pm
S, P = Path(sys.argv[1]), Path(sys.argv[2]); SR, HOP = 22050, 256
res = {}
for nm in sys.argv[3:]:
    ns = [n for n in pm.PrettyMIDI(str(P / f"{nm}.mid")).instruments[0].notes if n.end - n.start >= .2]
    y, _ = librosa.load(str(S / f"{nm}.wav"), sr=SR, mono=True, duration=75)
    lo, hi = min(n.pitch for n in ns), max(n.pitch for n in ns)
    f0, vf, _ = librosa.pyin(y, sr=SR, hop_length=HOP, fmin=librosa.midi_to_hz(lo - 14), fmax=librosa.midi_to_hz(hi + 14))
    tt = librosa.times_like(f0, sr=SR, hop_length=HOP); mid = np.where(vf, librosa.hz_to_midi(np.nan_to_num(f0, nan=1)), np.nan)
    best = None; table = []
    for o in np.arange(-10, 10.001, .04):
        ex = pc = vo = 0
        for n in ns:
            m = (tt >= n.start + o + .04) & (tt < n.end + o - .02); v = mid[m]; v = v[~np.isnan(v)]
            if len(v) < 3: continue
            vo += 1; g = int(round(np.median(v))); ex += g == n.pitch; pc += g % 12 == n.pitch % 12
        s = (ex / len(ns), pc / len(ns), vo / len(ns)); table.append((round(o, 2), *s))
        if best is None or s[0] > best[1]: best = (round(o, 2), *s)
    z = min(table, key=lambda r: abs(r[0]))
    res[nm] = dict(n=len(ns), best_off=best[0], exact_best=round(best[1], 3), pc_best=round(best[2], 3), exact_at0=round(z[1], 3), pc_at0=round(z[2], 3), voiced_at0=round(z[3], 3))
    print(nm, res[nm], flush=True)
json.dump(res, open(S / "align_pitch.json", "w"), indent=1)
