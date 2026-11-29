"""Audio comp for a part whose MIDI repeats a phrase that Suno played wrong the second time.

Run from 作曲/: .venv/bin/python comp_repeat.py <region> <nn_id> <keep_end_s> <paste_at_s> [<paste_at_s> ...]
- Keeps the take's audio from 0 to keep_end_s (a phrase checked against the MIDI), silences everything after it,
  and pastes a copy of that kept phrase at each paste_at_s (where the MIDI has the same notes again). 30 ms / 300 ms fades.
- Use only where the MIDI phrase at paste_at_s is note-for-note identical to the one at 0 (the script checks this).
- No note is changed; this only re-uses a correct recording. The original take is kept in clips_v1/.
Region 3 (2026-11-27): ney phrase G#5 G5 D#5 D5 at 0.0 s and 10.0 s; Suno played the second one at 4.6 s with other notes.
"""
import shutil, sys
from pathlib import Path
import numpy as np, soundfile as sf, pretty_midi as pm

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
region, nid, keep = sys.argv[1], sys.argv[2], float(sys.argv[3]); pastes = [float(a) for a in sys.argv[4:]]
T = HERE / f"out/{VER}/suno/takes/{region}"; (T / "clips_v1").mkdir(exist_ok=True)
src = T / "clips_v1" / f"{nid}.wav"
if not src.exists(): shutil.copy2(T / "clips" / f"{nid}.wav", src)
notes = pm.PrettyMIDI(str(HERE / f"out/{VER}/suno/parts/{region}/zero/{nid}z.mid")).instruments[0].notes
ph = [(round(n.start, 2), n.pitch) for n in notes if n.start < keep]
for p in pastes:
    again = [(round(n.start - p, 2), n.pitch) for n in notes if p <= n.start < p + keep]
    assert again == ph, f"MIDI at {p}s is not the same phrase: {again} vs {ph}"
x, sr = sf.read(src, always_2d=True)
k = int(keep * sr); seg = x[:k].copy(); f = int(.3 * sr); seg[-f:] *= np.linspace(1, 0, f)[:, None]
L = max(len(x), max(int(p * sr) + k for p in pastes)); out = np.zeros((L, x.shape[1]))
out[:k] = seg
for p in pastes: a = int(p * sr); out[a:a + k] += seg
sf.write(T / "clips" / f"{nid}.wav", out, sr, subtype="FLOAT")
print(f"{nid}: kept 0–{keep}s ({len(ph)} notes), pasted at {pastes}; length {L/sr:.2f}s")
