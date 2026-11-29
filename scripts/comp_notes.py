"""Comp a sustained, one-note-at-a-time Suno part note by note from several takes (and small time offsets).

Run from 作曲/: .venv/bin/python comp_notes.py <region> <nn_id> <take.wav> [<take.wav> ...] [--offsets 0,1.25,-1.25]
- Used when every take follows most notes but misses or lags some (e.g. region 10 choir: both takes miss the closing rise,
  take 1 sings it exactly one note late).
- For every written note window [start, end): each candidate (take, offset) is scored by the share of chroma energy on the
  note's pitch class in take[start+offset, end+offset). The best candidate's audio is placed at [start, end) with 60 ms
  crossfades into its neighbours. Offset 0 wins ties.
- No note is changed: times and pitches come from the MIDI; only which recorded audio fills each note is chosen.
  Writes takes/<region>/clips/<nn_id>.wav and prints the choice per note. Originals stay in clips_v1/.
"""
import sys
from pathlib import Path
import numpy as np, soundfile as sf, librosa, pretty_midi as pm

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
args = [a for a in sys.argv[1:] if not a.startswith("--")]
offs = [0.0, 1.25, -1.25]
if "--offsets" in sys.argv: offs = [float(v) for v in sys.argv[sys.argv.index("--offsets") + 1].split(",")]; args.remove(sys.argv[sys.argv.index("--offsets") + 1])
region, nid, takes = args[0], args[1], [Path(a) for a in args[2:]]
notes = sorted(pm.PrettyMIDI(str(HERE / f"out/{VER}/suno/parts/{region}/zero/{nid}z.mid")).instruments[0].notes, key=lambda n: n.start)
X = []; sr = None
for t in takes:
    x, sr = sf.read(t, always_2d=True); y = x.mean(1).astype(np.float32)
    C = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=512); X.append((x, C, librosa.times_like(C, sr=sr, hop_length=512)))
L = int((notes[-1].end + 1.0) * sr); out = np.zeros((L, X[0][0].shape[1])); wsum = np.zeros(L)
F = int(.06 * sr)
for i, n in enumerate(notes):
    best = None
    for k, (x, C, t) in enumerate(X):
        for o in offs:
            m = (t >= n.start + o) & (t < n.end + o)
            if not m.any(): continue
            e = C[:, m].sum(1); s = e[n.pitch % 12] / (e.sum() + 1e-9) + (1e-3 if o == 0 else 0)
            if best is None or s > best[0]: best = (s, k, o)
    s, k, o = best; x = X[k][0]
    a, b = int(n.start * sr), int((notes[i + 1].start if i + 1 < len(notes) else n.end + .8) * sr)
    a0, b0 = max(0, a - F), min(L, b + F)
    src = x[max(0, a0 + int(o * sr)):max(0, b0 + int(o * sr))]
    seg = np.zeros((b0 - a0, x.shape[1])); seg[:len(src)] = src[:b0 - a0]
    w = np.ones(b0 - a0); r = min(2 * F, len(w) // 2)
    w[:r] = np.linspace(0, 1, r); w[-r:] = np.linspace(1, 0, r)
    out[a0:b0] += seg * w[:, None]; wsum[a0:b0] += w
    print(f"{n.start:6.2f} {pm.note_number_to_name(n.pitch):4s} ← {takes[k].name} offset {o:+.2f}s (share {s:.2f})")
sf.write(HERE / f"out/{VER}/suno/takes/{region}/clips/{nid}.wav", out.astype(np.float32), sr, subtype="FLOAT")
