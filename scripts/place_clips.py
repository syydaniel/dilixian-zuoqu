"""Put zero-start Suno clips back on the song's global timeline.

Run from 作曲/: .venv/bin/python place_clips.py <region>
Reads  out/v1/suno/takes/<region>/clips/NN_id.wav  (clip-length WAV from Suno "Download .WAV"; first note at 0:00)
Writes out/v1/suno/takes/<region>/stems/NN_id.wav  48 kHz stereo float, from song 0:00, padded by the part's shift_s
       (from parts.json), long enough for the region core + 4 s tail.
"""
import json, sys
from pathlib import Path
import numpy as np, soundfile as sf, librosa

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
region = sys.argv[1]
T = HERE / f"out/{VER}/suno/takes/{region}"; (T / "stems").mkdir(parents=True, exist_ok=True)
J = json.load(open(HERE / f"out/{VER}/suno/parts/{region}/parts.json"))
P = {r["file"][:-4]: r for r in J["parts"]}
SR = 48000; L = int((J["core_s"][1] + 4) * SR)
for f in sorted((T / "clips").glob("*.wav")):
    r = P[f.stem]
    x, sr = sf.read(f, always_2d=True)
    if x.shape[1] == 1: x = np.repeat(x, 2, 1)
    if sr != SR: x = librosa.resample(x.T, orig_sr=sr, target_sr=SR).T
    y = np.zeros((L, 2), np.float32); a = int(round(r["shift_s"] * SR)); n = max(0, min(len(x), L - a)); y[a:a + n] = x[:n]
    sf.write(T / "stems" / f.name, y, SR, subtype="FLOAT")
    nz = np.where(np.abs(x).max(1) > 10 ** (-45 / 20))[0]
    print(f"{f.stem:14s} clip {len(x)/SR:5.2f}s, sound {nz[0]/SR:.2f}–{nz[-1]/SR:.2f}s → placed at +{r['shift_s']}s (MIDI {r['t0']}–{r['t1']})")
