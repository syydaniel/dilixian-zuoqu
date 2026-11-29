"""Check a single-instrument Suno stem against the MIDI it was asked to play.

Run from 作曲/: .venv/bin/python check_stem.py <stem.wav> <part.mid> [t0 t1]
Reports, per MIDI note (≥0.12 s): the median pYIN pitch in the note's window → nearest semitone, and whether it matches
(pitch class, and exact octave). Also the best global time offset (onset envelope vs MIDI onsets, ±3 s), onset hit ratio (±70 ms) and the
曲风环游 chroma hit rate vs control. Writes <stem>.check.json next to the stem.
"""
import json, sys
from pathlib import Path
import numpy as np, librosa, pretty_midi as pm
import stations  # noqa: F401  (sys.path for 曲风环游)
import check as hy

wav, mid = Path(sys.argv[1]), sys.argv[2]
t0, t1 = (float(sys.argv[3]), float(sys.argv[4])) if len(sys.argv) > 4 else (0, 1e9)
SR, HOP = 22050, 256
y, _ = librosa.load(str(wav), sr=SR, mono=True)
notes = sorted([n for i in pm.PrettyMIDI(mid).instruments for n in i.notes if t0 <= n.start < t1], key=lambda n: n.start)

# global offset: onset strength vs MIDI onset impulses
env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP)
imp = np.zeros_like(env)
for n in notes:
    k = int(n.start * SR / HOP)
    if k < len(imp): imp[k] = 1
W = int(3.0 * SR / HOP)
best = max(range(-W, W + 1), key=lambda s: float(np.dot(np.roll(imp, s), env)))
off = best * HOP / SR

ons = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=HOP, units='time', backtrack=False)
starts = sorted(set(round(n.start, 3) for n in notes))
onset_hit = sum(1 for t in starts if len(ons) and np.min(np.abs(ons - (t + off))) <= .07) / max(1, len(starts))
drum = any(i.is_drum for i in pm.PrettyMIDI(mid).instruments)
nz = np.where(np.abs(y) > 1e-3)[0]
active = (round(nz[0] / SR, 2), round(nz[-1] / SR, 2)) if len(nz) else None
if drum:
    res = dict(stem=wav.name, midi=Path(mid).name, hits=len(starts), offset_s=round(off, 3), onset_hit=round(onset_hit, 3), active=active)
    json.dump(dict(summary=res), open(wav.with_suffix(".check.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False)); sys.exit()
f0, vf, _ = librosa.pyin(y, sr=SR, hop_length=HOP, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7"))
tt = librosa.times_like(f0, sr=SR, hop_length=HOP)
rows = []
for n in notes:
    if n.end - n.start < .12: continue
    a, b = n.start + off + .03, n.end + off - .02
    m = (tt >= a) & (tt < b) & vf & ~np.isnan(f0)
    if m.sum() < 3: rows.append(dict(t=round(n.start, 3), want=n.pitch, got=None)); continue
    got = float(np.median(librosa.hz_to_midi(f0[m])))
    rows.append(dict(t=round(n.start, 3), want=n.pitch, got=round(got, 2), pc_ok=round(got) % 12 == n.pitch % 12,
                     exact=round(got) == n.pitch, cents=round((got - n.pitch) * 100 % 1200 if False else (got - round(got)) * 100)))
voiced = [r for r in rows if r["got"] is not None]
c = hy.chroma(librosa.resample(y, orig_sr=SR, target_sr=hy.SR))
sc = [dict(t=n.start, d=n.end - n.start, p=n.pitch) for n in notes]
res = dict(stem=wav.name, midi=Path(mid).name, notes_checked=len(rows), voiced=len(voiced),
           offset_s=round(off, 3), onset_hit=round(onset_hit, 3), active=active,
           pitch_class_match=round(sum(r["pc_ok"] for r in voiced) / max(1, len(voiced)), 3),
           exact_match=round(sum(r["exact"] for r in voiced) / max(1, len(voiced)), 3),
           voiced_ratio=round(len(voiced) / max(1, len(rows)), 3),
           hit=round(hy.hit_rate(c, sc, tmap=lambda t: t + off), 3), ctrl=round(hy.ctrl_rate(c, sc, tmap=lambda t: t + off), 3))
json.dump(dict(summary=res, notes=rows), open(wav.with_suffix(".check.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False))
bad = [r for r in voiced if not r["pc_ok"]][:15]
for r in bad: print("  miss", r)
