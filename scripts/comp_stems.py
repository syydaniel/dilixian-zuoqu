"""Comp two Suno takes of the same part into one stem (rule-based, disclosed).

Run from 作曲/: .venv/bin/python comp_stems.py <region>
Takes live on the global timeline in takes/<region>/:
  all15/_late_v1/NN_id.wav  first take, from the original MIDI; Suno started its audio at 1.25 × the first-note time, so the opening is missing
  clips9/ or the export     zero-start take, shifted back into place (on time from the first note)
Rule: per part, CHOICE picks the take that scored better over the whole part (zero-offset exact pitch / onset hit, see Suno_Studio_操作笔记.md).
If the chosen take is the late one, the gap before its audio start (1.25 × first note) is filled from the zero-start take,
with a 120 ms equal-power crossfade starting at that point. Writes all15/NN_id.wav and comp.json.
"""
import json, sys
from pathlib import Path
import numpy as np, soundfile as sf

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
region = sys.argv[1] if len(sys.argv) > 1 else "01_east_asia"
T = HERE / f"out/{VER}/suno/takes/{region}"
P = {r["id"]: r for r in json.load(open(HERE / f"out/{VER}/suno/parts/{region}/parts.json"))["parts"]}
NEW = T / "all15/_zero"            # zero-start takes, already shifted into place
OLD = T / "all15/_late_v1"
# id: "new" | "old+fill" (scores from 2026-11-27 comparison) — 01_east_asia only, rewrite for another region
CHOICE = {"guzheng": "new", "cellos": "new", "shaker": "new",
          "pipa": "old+fill", "violins": "old+fill", "bass": "old+fill", "dagu": "old+fill",
          "glock": "old", "celesta": "old"}
for d in (NEW, OLD):
    if not d.is_dir(): sys.exit(f"没有 {d}。先把两版分轨手动放好：zero 版（已放回时间线）放 all15/_zero，晚开头的那版放 all15/_late_v1。")
if set(CHOICE) - set(P): sys.exit(f"{region} 里没有这些乐器：{'、'.join(sorted(set(CHOICE) - set(P)))}。CHOICE 只适用于 01_east_asia，换地区要重写。")
XF = 0.12
log = {}
for pid, how in CHOICE.items():
    r = P[pid]; name = r["file"].replace(".mid", ".wav")
    new, sr = sf.read(NEW / name, always_2d=True)
    old, sr2 = sf.read(OLD / name, always_2d=True); assert sr == sr2
    n = min(len(new), len(old)); new, old = new[:n], old[:n]
    if how == "new": out = new; cut = None
    elif how == "old": out = old; cut = None
    else:
        cut = round(1.25 * r["t0"], 4)  # where the late take's audio begins
        a, b = int(cut * sr), int((cut + XF) * sr)
        t = np.linspace(0, np.pi / 2, b - a)[:, None]
        out = old.copy(); out[:a] = new[:a]; out[a:b] = new[a:b] * np.cos(t) + old[a:b] * np.sin(t)
    sf.write(T / "all15" / name, out.astype(np.float32), sr, subtype="FLOAT")
    log[pid] = dict(take=how, fill_until_s=cut)
    print(f"{pid:8s} {how:9s} {'' if cut is None else f'new 0–{cut}s → old'}")
json.dump(log, open(T / "all15/comp.json", "w"), indent=1)
