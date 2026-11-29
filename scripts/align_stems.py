"""Find each Suno stem's time shift against its MIDI (±10 s), by pitch (chroma hit rate) or, for drums, by onset match.
Run from 作曲/: .venv/bin/python align_stems.py <stems_dir> <parts_dir>   → <stems_dir>/align.json
"""
import json, sys
from pathlib import Path
import numpy as np, librosa, pretty_midi as pm
import stations  # noqa
import check as hy
S, P = Path(sys.argv[1]), Path(sys.argv[2]); SR = hy.SR; HOP = 512
out = {}
for w in sorted(S.glob("*.wav")):
    m = pm.PrettyMIDI(str(P / f"{w.stem}.mid")); ins = m.instruments[0]; notes = ins.notes
    y, _ = librosa.load(str(w), sr=SR, mono=True, duration=75)
    offs = np.arange(-10, 10.001, 0.02)
    if ins.is_drum:
        env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP); ons = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=HOP, units="time")
        st = np.array(sorted(set(n.start for n in notes)))
        sc = [np.mean([np.min(np.abs(ons - (t + o))) <= .07 for t in st]) if len(ons) else 0 for o in offs]
    else:
        c = hy.chroma(y); sn = [dict(t=n.start, d=n.end - n.start, p=n.pitch) for n in notes]
        sc = [hy.hit_rate(c, sn, tmap=lambda t, o=o: t + o) for o in offs]
    sc = np.array(sc); i = int(np.argmax(sc)); z = int(np.argmin(np.abs(offs)))
    nz = np.where(np.abs(y) > 1e-3)[0]
    out[w.stem] = dict(best_off=round(float(offs[i]), 2), score_best=round(float(sc[i]), 3), score_at_0=round(float(sc[z]), 3),
                       drum=ins.is_drum, midi_span=[round(notes[0].start, 2), round(max(n.end for n in notes), 2)],
                       audio_span=[round(nz[0] / SR, 2), round(nz[-1] / SR, 2)] if len(nz) else None)
    print(w.stem, out[w.stem], flush=True)
json.dump(out, open(S / "align.json", "w"), indent=1)
