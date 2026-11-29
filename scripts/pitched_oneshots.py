"""Rebuild a short struck-pitch part (glockenspiel, celesta) from one clean Suno stroke, re-pitched to each written note.

Run from 作曲/: .venv/bin/python pitched_oneshots.py <region> <nn_id> [<take.wav> ...]
- Used only when Suno's take does not follow the written notes (checked with chk.py) and the part is a few struck notes.
- Finds isolated strokes in the take(s) (onset + decay), measures each stroke's pitch (pyin median over its first 0.25 s),
  keeps the stroke with the most stable pitch, then for every MIDI note places that stroke shifted by
  (written pitch − measured pitch) semitones, gain from velocity, cut at the next note's onset + 0.6 s ring with a fade.
- No note is changed: pitch and timing come from the MIDI; only the timbre comes from Suno. The original take is kept in clips_v1/.
Region 5 (2026-11-28): glockenspiel, two takes both off the written notes.
"""
import shutil, sys
from pathlib import Path
import numpy as np, soundfile as sf, librosa, pretty_midi as pm

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
region, nid = sys.argv[1], sys.argv[2]
T = HERE / f"out/{VER}/suno/takes/{region}"; (T / "clips_v1").mkdir(exist_ok=True)
if not (T / "clips_v1" / f"{nid}.wav").exists(): shutil.copy2(T / "clips" / f"{nid}.wav", T / "clips_v1" / f"{nid}.wav")
takes = [Path(a) for a in sys.argv[3:]] or [T / "clips_v1" / f"{nid}.wav"]
notes = sorted(pm.PrettyMIDI(str(HERE / f"out/{VER}/suno/parts/{region}/zero/{nid}z.mid")).instruments[0].notes, key=lambda n: n.start)
lo, hi = min(n.pitch for n in notes), max(n.pitch for n in notes)
best = None
for tk in takes:
    x, sr = sf.read(tk, always_2d=True); m = x.mean(1)
    on = librosa.onset.onset_detect(y=m, sr=sr, units="samples", backtrack=True)
    for i, a in enumerate(on):
        # pitch = strongest spectral peak (struck bars: the fundamental dominates, partials are inharmonic), per 2048-sample frame
        seg = m[a:min(len(m), a + int(.3 * sr))]
        if len(seg) < 4096: continue
        fr = [seg[k:k + 2048] * np.hanning(2048) for k in range(0, len(seg) - 2048, 1024)]
        fq = np.fft.rfftfreq(2048 * 4, 1 / sr); band = (fq > librosa.midi_to_hz(lo - 14)) & (fq < min(9000, librosa.midi_to_hz(hi + 26)))  # written range −14 … +26 st (bars may sound 2 octaves up)
        pk = [fq[band][np.argmax(np.abs(np.fft.rfft(w, 2048 * 4))[band])] for w in fr]
        mid = librosa.hz_to_midi(np.array(pk)); spread = float(np.std(mid)); p = float(np.median(mid))
        end = on[i + 1] if i + 1 < len(on) else len(m); dur = (end - a) / sr
        score = spread + max(0, .4 - dur) * 5 + abs(p - (lo + hi) / 2) * .05
        if best is None or score < best[0]: best = (score, x[a:end].copy(), sr, p, tk.name, a / sr, spread)
assert best, "no pitched stroke found"
_, stroke, sr, p0, src, t_src, spread = best
L = int((max(n.end for n in notes) + 2.5) * sr); out = np.zeros((L, stroke.shape[1])); vmax = max(n.velocity for n in notes)
for i, n in enumerate(notes):
    s = np.stack([librosa.effects.pitch_shift(stroke[:, c].astype(np.float32), sr=sr, n_steps=n.pitch - p0) for c in range(stroke.shape[1])], 1)
    nxt = notes[i + 1].start if i + 1 < len(notes) else None
    keep = len(s) if nxt is None else min(len(s), int((nxt - n.start + .6) * sr))
    s = s[:keep].copy(); f = min(int(.08 * sr), keep); s[-f:] *= np.linspace(1, 0, f)[:, None]
    a = int(n.start * sr); out[a:a + keep] += s[: L - a] * (n.velocity / vmax)
sf.write(T / "clips" / f"{nid}.wav", out, sr, subtype="FLOAT")
print(f"{nid}: stroke from {src} at {t_src:.2f}s, pitch {p0:.2f} (spread {spread:.2f} st), {len(notes)} notes re-pitched; {L/sr:.2f}s")
