"""Rebuild a Suno drum take on the MIDI's exact hits, using single strokes cut from Suno's own recording.

Run from 作曲/: .venv/bin/python drum_oneshots.py <region> <nn_id> [<nn_id> ...]
Why (found 2026-11-27, region 3): for daf and dohol Suno kept playing its own steady pulse or rolls (hit 0.2–0.45 against the MIDI)
even with every stroke time written in the prompt. The timbre is good, the rhythm is not, so:
- Reads takes/<region>/clips/<nn_id>.wav (Suno take, zero-start) and parts/<region>/zero/<nn>_<id>z.mid.
- Cuts isolated strokes (loudness peak ≥10 dB prominent, ≥12 dB quieter just before the attack), sorts them by brightness
  (spectral centroid of the first 80 ms), and splits them into as many brightness groups as the MIDI has drum pitches;
  the lowest MIDI pitch gets the darkest group (dum / low tom), the highest the brightest.
- Places one stroke per MIDI note at the note's time, round-robin within its group, gain from velocity. No note is added, moved
  or removed; only the audio is comped. The original take is kept in clips_v1/.
Writes takes/<region>/clips/<nn_id>.wav (replaces) and prints the strokes used.
"""
import os, shutil, sys
from pathlib import Path
import numpy as np, soundfile as sf, librosa, scipy.signal as ss, pretty_midi as pm

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
DARK_TO_BRIGHT = [64, 63, 62, 61, 60]  # within one part: low conga → muted hi conga; low bongo (darbuka dum) → hi bongo (tek)
region = sys.argv[1]
T = HERE / f"out/{VER}/suno/takes/{region}"; (T / "clips_v1").mkdir(exist_ok=True)
for nid in sys.argv[2:]:
    src = T / "clips_v1" / f"{nid}.wav"
    if not src.exists(): shutil.copy2(T / "clips" / f"{nid}.wav", src)
    x, sr = sf.read(src, always_2d=True); m = x.mean(1)
    notes = pm.PrettyMIDI(str(HERE / f"out/{VER}/suno/parts/{region}/zero/{nid}z.mid")).instruments[0].notes
    H = 128; r = librosa.feature.rms(y=m, frame_length=512, hop_length=H)[0]; db = 20 * np.log10(r + 1e-9)
    # dense takes (e.g. group handclaps) have few gaps: relax the isolation thresholds step by step until ≥4 strokes are found
    for prom, dip in ((10, 12), (8, 9), (6, 6)):
        pk, _ = ss.find_peaks(db, prominence=prom, distance=int(.1 * sr / H))
        strokes = []
        for i, p in enumerate(pk):
            pre = db[max(0, p - int(.04 * sr / H)):max(1, p - int(.012 * sr / H))].min()
            if db[p] - pre < dip or db[p] < db.max() - 24: continue
            # attack = first frame within 12 dB of the peak, then 10 ms earlier
            a = p
            while a > 0 and db[a - 1] > db[p] - 12: a -= 1
            s0 = max(0, a * H - int(.01 * sr))
            nxt = pk[i + 1] * H - int(.015 * sr) if i + 1 < len(pk) else len(m)
            L = min(nxt - s0, int((1.2 if prom == 10 else .3) * sr))  # relaxed passes: short strokes only
            # a stroke ends where a second, quieter attack starts inside it (ghost note / flam in Suno's take; found 2026-11-28
            # on the polka grid of region 9): first frame after 60 ms whose level jumps ≥6 dB within 20 ms
            e0, w = p + int(.06 * sr / H), max(1, int(.02 * sr / H))
            for k in (range(e0, min(len(db), (s0 + L) // H)) if os.environ.get('RETRIG', '1') != '0' else ()):  # RETRIG=0: old behaviour
                if db[k] - db[k - w:k].min() >= 6: L = min(L, k * H - int(.01 * sr) - s0); break
            if L < int(.12 * sr): continue
            seg = x[s0:s0 + L].copy(); f = min(int(.03 * sr), L // 4); seg[-f:] *= np.linspace(1, 0, f)[:, None]
            seg /= np.abs(seg).max() + 1e-9
            cen = float(librosa.feature.spectral_centroid(y=seg[:int(.08 * sr)].mean(1), sr=sr).mean())
            strokes.append(dict(t=s0 / sr, seg=seg, cen=cen, peak=float(db[p]), len=L / sr))
        if len(strokes) >= 4: break
    # dark → bright order of the MIDI drum notes. GM congas run the other way round (64 low conga = dum, 63 open hi, 62 muted hi slap).
    pitches = sorted({n.pitch for n in notes}, key=lambda p: DARK_TO_BRIGHT.index(p) if p in DARK_TO_BRIGHT else p)
    strokes.sort(key=lambda s: s["cen"])
    pool = strokes if len(pitches) > 1 else strokes[: max(4, len(strokes) // 2)]  # one drum sound: use the darker (deeper) half
    groups = np.array_split(np.arange(len(pool)), len(pitches)); strokes = pool
    # keep the 4 loudest strokes of each group (cleanest), longest-ringing first for low pitches
    G = {p: sorted([strokes[k] for k in g], key=lambda s: -s["peak"])[:4] for p, g in zip(pitches, groups)}
    out = np.zeros((max(len(x), int((max(n.start for n in notes) + 1.5) * sr)), x.shape[1]))  # cover every MIDI hit even if the take is short
    vmax = max(n.velocity for n in notes); cnt = {p: 0 for p in pitches}
    ns = sorted(notes, key=lambda n: n.start)
    for j, n in enumerate(ns):
        g = G[n.pitch]; s = g[cnt[n.pitch] % len(g)]; cnt[n.pitch] += 1
        a = int(round(n.start * sr)); seg = s["seg"][:len(out) - a].copy()
        if j + 1 < len(ns):  # a hand drum's stroke is damped by the next one: cut at the next hit + 30 ms fade
            e = int((ns[j + 1].start - n.start + .03) * sr)
            if e < len(seg): seg = seg[:e]; f = min(int(.03 * sr), e // 3); seg[-f:] *= np.linspace(1, 0, f)[:, None]
        out[a:a + len(seg)] += seg * (n.velocity / vmax) ** 1.5 * .7
    out /= max(1.0, np.abs(out).max() / .89)
    sf.write(T / "clips" / f"{nid}.wav", out, sr, subtype="FLOAT")
    print(f"{nid}: {len(strokes)} clean strokes in the take; " + "; ".join(
        f"MIDI {p}: " + ", ".join(f"{s['t']:.2f}s/{s['cen']:.0f}Hz/{s['len']:.2f}s" for s in G[p]) for p in pitches))
