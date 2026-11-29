"""Merge a version's per-region MIDI into whole-piece MIDI on one 96 BPM timeline (for Suno Studio / DAWs).

Run from 作曲/: .venv/bin/python export_midi.py v1
Writes out/<v>/suno/midi/:
  lat30_<v>_melody.mid     the terrain melody only, one track (the part that must not change)
  lat30_<v>_roles.mid      melody / heterophony / horizon / motif / pad / bass-ish / percussion grouped by role
  regions/<nn>_<region>.mid each region on the global timeline (core bars only)
Only the core bars of each region are kept (the crossfade handles are dropped), so nothing is doubled.
Pitch bends (quarter tones, sitar slides) are dropped: Suno Studio's MIDI import is not documented to honour them.
"""
import json, sys
from pathlib import Path
import pretty_midi as pm

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
v = sys.argv[1] if len(sys.argv) > 1 else "v1"
O = HERE / "out" / v; N = json.load(open(O / "notes.json")); bpm = N["bpm"]; bar = 240 / bpm
D = O / "suno/midi"; (D / "regions").mkdir(parents=True, exist_ok=True)
ROLE = {"mel": "melody", "het": "heterophony", "hz": "horizon", "motif": "motif", "motif2": "motif", "pad": "pad",
        "drone": "drone", "tan": "drone", "horn": "drone", "bass": "bass", "guembri": "bass", "tuba": "bass", "mel8": "bass"}
roles = {}; mel = pm.Instrument(program=0, name="melody")
runs = N["runs"]; cb = N["rules"].get("coda_bars", 0); nb_total = max(r["bar1"] for r in runs)
items = [(i, r, "") for i, r in enumerate(runs)]
if cb:
    r0 = next(r for r in runs if r["region"] != "intro"); items.append((len(runs), dict(r0, bar0=nb_total, bar1=nb_total + cb), "_coda"))
for i, r, tag in items:
    key = f"{i:02d}_{r['region']}{tag}"; off = (r["bar0"] - 1) * bar; lo, hi = r["bar0"] * bar, r["bar1"] * bar
    reg = pm.PrettyMIDI(initial_tempo=bpm)
    for f in (O / f"midi/{key}.mid", O / f"midi/{key}_layers.mid"):
        if not f.exists(): continue
        for ins in pm.PrettyMIDI(str(f)).instruments:
            notes = [pm.Note(n.velocity, n.pitch, n.start + off, n.end + off) for n in ins.notes if lo - 1e-3 <= n.start + off < hi]
            if not notes: continue
            ri = pm.Instrument(program=ins.program, is_drum=ins.is_drum, name=ins.name); ri.notes = notes; reg.instruments.append(ri)
            role = "percussion" if ins.is_drum else ROLE.get(ins.name, "accompaniment")
            if ins.name == "mel": mel.notes += notes
            k = (role, ins.is_drum)
            if k not in roles: roles[k] = pm.Instrument(program=ins.program if role != "melody" else 0, is_drum=ins.is_drum, name=role)
            roles[k].notes += notes
    reg.write(str(D / f"regions/{key}.mid"))
m = pm.PrettyMIDI(initial_tempo=bpm); mel.notes.sort(key=lambda n: n.start); m.instruments.append(mel); m.write(str(D / f"lat30_{v}_melody.mid"))
m = pm.PrettyMIDI(initial_tempo=bpm)
for k in sorted(roles, key=lambda k: ["melody", "heterophony", "horizon", "motif", "pad", "drone", "bass", "accompaniment", "percussion"].index(k[0])):
    roles[k].notes.sort(key=lambda n: n.start); m.instruments.append(roles[k])
m.write(str(D / f"lat30_{v}_roles.mid"))
for ins in m.instruments: print(f"{ins.name:14s} {len(ins.notes):5d} notes")
print("end", round(m.get_end_time(), 2), "s")
