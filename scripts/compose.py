"""北纬30° 地形作曲：profile.csv + rules*.yaml → notes.json → per-region MIDI → skeleton audio.

Run from 作曲/:  .venv/bin/python compose.py [rules.yaml | rules_v1.yaml]
Everything under `layers:` / `intro_bars:` in the rules is optional; without them this reproduces v0.
Outputs in out/<version>/:
  notes.json    melody notes with their source (lon span, elevation, relief, slope, country) + layers + events
  score.json    check.py-compatible {notes:[{t,d,p}], bars, segs}
  regions.json  region runs
  full.wav / mel.wav   whole piece / melody-only stems at the same times
  midi/<nn>_<region>.mid (station) and <nn>_<region>_layers.mid (shared layers)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyloudnorm
import soundfile as sf
import yaml
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
import stations as st30  # noqa: E402  (puts the 曲风环游 scripts on sys.path)
import arr  # noqa: E402

SR = arr.SR
TONIC = arr.TONIC


# ---------------------------------------------------------------- rules
def pitch_raw(e, R):
    """rule 2: one monotonic elevation → semitone map (relative to C4)"""
    P = R["pitch"]
    if e >= 0:
        return P["sea_level_semi"] + P["up_semis"] * np.sqrt(e / P["up_ref_m"])
    return P["sea_level_semi"] - P["down_semis"] * np.sqrt(-e / P["down_ref_m"])


def ladder(scale):
    return [pc + 12 * o for o in range(-5, 5) for pc in scale]


def quantise(x, scale):
    c = np.array(ladder(scale), float)
    return int(c[np.argmin(np.abs(c - x))])


def scale_shift(semi, steps, scale):
    L = ladder(scale)
    return L[max(0, min(len(L) - 1, L.index(semi) + steps))]


# ---------------------------------------------------------------- route → regions
def assign(df, R):
    km = float(df.route_km.iloc[1] - df.route_km.iloc[0])
    T = R["time"]
    df = df.copy()
    df["beats"] = np.where(df.medium == "land", km / T["land_km_per_beat"], km / T["ocean_km_per_beat"])
    df["t0"] = df.beats.cumsum() - df.beats
    tk = R.get("layers", {}).get("heterophony", {}).get("trend_km", 200)
    df["trend"] = df.elev.rolling(int(round(tk / km)) | 1, center=True, min_periods=1).mean()
    segs = df.groupby("seg").agg(medium=("medium", "first"), country=("country", "first"), n=("lon", "size"))
    segs["km"] = segs.n * km
    G = R["regions"]
    reg = {}
    for sid, s in segs.iterrows():
        if s.medium == "ocean":
            reg[sid] = "ocean" if s.km >= G["min_ocean_region_km"] else None
        else:
            if s.country not in G["map"]:
                raise SystemExit(f"country {s.country!r} has no region in the rules")
            reg[sid] = G["map"][s.country]
    ids = list(segs.index)
    island = set()
    for i, sid in enumerate(ids):  # short land runs between two ocean regions are island events
        if segs.loc[sid, "medium"] == "land" and segs.loc[sid, "km"] < G["min_land_region_km"]:
            prev = next((reg[x] for x in reversed(ids[:i]) if reg[x] is not None), None)
            nxt = next((reg[x] for x in ids[i + 1:] if reg[x] is not None), None)
            if prev == "ocean" and nxt == "ocean":
                reg[sid] = "ocean"; island.add(sid)
    for i, sid in enumerate(ids):  # short seas belong to the region before them (or after, at the very start)
        if reg[sid] is None:
            reg[sid] = next((reg[x] for x in reversed(ids[:i]) if reg[x] is not None), None) or \
                       next(reg[x] for x in ids[i + 1:] if reg[x] is not None)
    df["region"] = df.seg.map(reg)
    df["island"] = df.seg.isin(island)
    return df


def region_runs(df, total_beats):
    """contiguous runs of the same region, boundaries snapped to the nearest bar line (rule 6)"""
    runs = []
    for _, g in df.groupby((df.region != df.region.shift()).cumsum()):
        runs.append(dict(region=g.region.iloc[0], beat0=float(g.t0.iloc[0]), beat1=float(g.t0.iloc[-1] + g.beats.iloc[-1]),
                         lon0=float(g.lon.iloc[0]), lon1=float(g.lon.iloc[-1]), km=float(len(g) * (df.route_km.iloc[1])),
                         countries=list(dict.fromkeys(c for c in g.country if c != "ocean"))))
    nbars = int(np.ceil(total_beats / 4))
    for r in runs:
        r["bar0"] = int(round(r["beat0"] / 4))
    runs[0]["bar0"] = 0
    out = []
    for i, r in enumerate(runs):
        r["bar1"] = runs[i + 1]["bar0"] if i + 1 < len(runs) else nbars
        if r["bar1"] > r["bar0"]:
            if out and out[-1]["region"] == r["region"]:
                out[-1].update(bar1=r["bar1"], beat1=r["beat1"], lon1=r["lon1"], km=out[-1]["km"] + r["km"],
                               countries=list(dict.fromkeys(out[-1]["countries"] + r["countries"])))
            else:
                out.append(r)
        elif out:
            out[-1]["countries"] = list(dict.fromkeys(out[-1]["countries"] + r["countries"]))
    return out, nbars


# ---------------------------------------------------------------- melody + data layers
def melody(df, runs, R):
    Rh = R["rhythm"]; scale = R["pitch"]["base_scale"]
    t0 = df.t0.to_numpy(); land = (df.medium == "land").to_numpy(); elev = df.elev.to_numpy()
    trend = df.trend.to_numpy(); isl = df.island.to_numpy(); kmc = float(df.route_km.iloc[1])
    notes = []

    def cells(a, b):
        return np.where((t0 >= a) & (t0 < b))[0]

    def note(b, d, idx, region):
        e = float(elev[idx].mean()); raw = float(pitch_raw(e, R))
        slope = float((trend[idx[-1]] - trend[idx[0]]) / max(kmc, kmc * (len(idx) - 1)))
        notes.append(dict(beat=round(b, 4), dur=round(d, 4), semi=quantise(raw, scale), raw=round(raw, 3), elev=round(e, 1),
                          relief=round(float(elev[idx].mean() - trend[idx].mean()), 1), slope=round(slope, 3),
                          rough=round(float(np.std(elev[idx])), 1),
                          lon0=float(df.lon.iloc[idx[0]]), lon1=float(df.lon.iloc[idx[-1]]),
                          country=",".join(dict.fromkeys(df.country.iloc[idx])), region=region))

    for r in runs:
        b0, b1 = r["bar0"] * 4, r["bar1"] * 4
        if r["region"] == "ocean":
            step = Rh["ocean_note_beats"]
            for b in np.arange(b0, b1, step):
                idx = cells(b, b + step); idx = idx[~isl[idx]]
                if len(idx): note(float(b), step, idx, "ocean")
            continue
        for k in range(b0, b1):
            idx = cells(k, k + 1)
            if not len(idx): continue
            li = idx[land[idx]]
            rough = float(np.std(elev[li])) if len(li) > 1 else 0.0
            n = 1 + (rough >= Rh["thresholds_m"][0]) + 2 * (rough >= Rh["thresholds_m"][1])
            n = {1: 1, 2: 2, 4: 4}.get(n, 4)
            for j in range(n):
                sub = cells(k + j / n, k + (j + 1) / n)
                if not len(sub): continue
                ls = sub[land[sub]]
                if len(ls) / len(sub) < Rh["land_fraction_for_note"]: continue
                note(k + j / n, 1 / n, ls, r["region"])
    out = []  # ties (rule 3)
    for nt in notes:
        p = out[-1] if out else None
        if p and p["semi"] == nt["semi"] and p["region"] == nt["region"] and abs(p["beat"] + p["dur"] - nt["beat"]) < 1e-6 \
                and p["dur"] + nt["dur"] <= Rh["max_tie_beats"] + 1e-6:
            w0, w1 = p["dur"], nt["dur"]
            for k in ("elev", "raw", "relief", "slope"):
                p[k] = round((p[k] * w0 + nt[k] * w1) / (w0 + w1), 3)
            p["rough"] = max(p["rough"], nt["rough"])
            p["dur"] = round(w0 + w1, 4); p["lon1"] = nt["lon1"]
            p["country"] = ",".join(dict.fromkeys((p["country"] + "," + nt["country"]).split(",")))
        else:
            out.append(dict(nt))
    islands = []
    for _, g in df[df.island].groupby("seg"):
        e = g.elev.mean(); raw = float(pitch_raw(e, R))
        islands.append(dict(beat=round(float(g.t0.iloc[0]), 4), semi=quantise(raw, scale), raw=round(raw, 3), elev=round(float(e), 1),
                            lon0=float(g.lon.iloc[0]), lon1=float(g.lon.iloc[-1]), country=g.country.iloc[0]))
    return out, islands


def data_layers(df, runs, notes, R, nbars):
    """everything beyond the melody that is computed from the data (all optional)"""
    L = R.get("layers", {}); scale = R["pitch"]["base_scale"]; X = dict(het=[], horizon=[], bars={}, events=[], below=[], borders=[])
    land_runs = [r for r in runs if r["region"] != "ocean"]
    if "heterophony" in L:
        H = L["heterophony"]
        for n in notes:
            if n["region"] == "ocean": continue
            rl = n["relief"]; st = int(np.sign(rl) * min(H["max_steps"], np.floor(np.sqrt(abs(rl) / H["unit_m"]))))
            n["het_steps"] = st
            if st: X["het"].append(dict(beat=n["beat"], dur=n["dur"], semi=scale_shift(n["semi"], st, scale), region=n["region"]))
    t0 = df.t0.to_numpy(); bm = df.band_max.to_numpy(); land = (df.medium == "land").to_numpy()
    for r in land_runs:
        for b in range(r["bar0"], r["bar1"]):
            idx = np.where((t0 >= b * 4) & (t0 < b * 4 + 4) & land & ~np.isnan(bm))[0]
            mine = [n for n in notes if b * 4 <= n["beat"] < b * 4 + 4]
            w = sum(n["dur"] for n in mine)
            mean_e = sum(n["elev"] * n["dur"] for n in mine) / w if w else None
            X["bars"][b] = dict(mean_elev=None if mean_e is None else round(mean_e, 1))
            if "horizon" in L and len(idx):
                h = float(bm[idx].max()); s = quantise(float(pitch_raw(h, R)), scale)
                prev = X["horizon"][-1] if X["horizon"] else None
                if prev and prev["semi"] == s and abs(prev["beat"] + prev["dur"] - b * 4) < 1e-6 and prev["dur"] < 8:
                    prev["dur"] += 4; prev["elev"] = max(prev["elev"], round(h, 1))
                else:
                    X["horizon"].append(dict(beat=b * 4, dur=4, semi=s, elev=round(h, 1), region=r["region"]))
    if L.get("events"):
        ln = [n for n in notes if n["region"] != "ocean"]; on = [n for n in notes if n["region"] == "ocean"]
        top = max(ln, key=lambda n: n["elev"]); X["events"].append(dict(kind="summit", beat=top["beat"], elev=top["elev"], lon=top["lon0"]))
        low = min(ln, key=lambda n: n["elev"])
        if low["elev"] < 0: X["events"].append(dict(kind="lowland", beat=low["beat"], elev=low["elev"], lon=low["lon0"]))
        if on:
            ab = min(on, key=lambda n: n["elev"]); X["events"].append(dict(kind="abyss", beat=ab["beat"], elev=ab["elev"], lon=ab["lon0"]))
    if "below_sea" in L:
        for n in notes:
            if n["region"] != "ocean" and n["elev"] < L["below_sea"]["max_m"]:
                X["below"].append((n["beat"], n["beat"] + n["dur"]))
    for i in range(1, len(runs)):
        a, b = runs[i - 1]["region"], runs[i]["region"]
        X["borders"].append(dict(beat=runs[i]["bar0"] * 4, frm=a, to=b,
                                 coast="landfall" if a == "ocean" else "to_sea" if b == "ocean" else None))
    M = L.get("motif", {})
    if M.get("mode") == "land_parts":  # the land profile of the whole route, cut into equal distances, one note per part
        e = [c.mean() for c in np.array_split(df[df.medium == "land"].elev.to_numpy(), M["parts"])]
        X["motif"] = [quantise(float(pitch_raw(x, R)), scale) for x in e]
        X["motif_elev"] = [round(float(x), 1) for x in e]
    else:
        X["motif"] = [n["semi"] for n in notes[:M.get("notes", 4)]]
    return X


def shift_all(notes, islands, runs, X, I):
    """prepend I intro bars"""
    o = I * 4
    for n in notes: n["beat"] = round(n["beat"] + o, 4)
    for x in islands: x["beat"] = round(x["beat"] + o, 4)
    for r in runs: r["bar0"] += I; r["bar1"] += I
    if X:  # v0 没有 layers，只平移旋律
        for k in ("het", "horizon", "events", "borders"):
            for x in X[k]: x["beat"] = round(x["beat"] + o, 4)
        X["below"] = [(a + o, b + o) for a, b in X["below"]]
        X["bars"] = {b + I: v for b, v in X["bars"].items()}
    runs.insert(0, dict(region="intro", bar0=0, bar1=I, beat0=0, beat1=o, lon0=runs[0]["lon0"], lon1=runs[0]["lon0"], km=0, countries=[]))


# ---------------------------------------------------------------- render
class FakeTune:
    def __init__(self, key, notes, nb, islands=(), rough=None, motif=None):
        self.key, self.cn, self.notes, self.nb, self.islands = key, key, notes, nb, list(islands)
        self.rough, self.motif = rough, motif

    def mel(self, smap=None, scale=1):
        out = []
        for b, d, semi in self.notes:
            pc = semi % 12; new = (smap or {}).get(pc, pc)
            out.append((b * scale, d * scale, TONIC + semi + (new - pc)))
        return out


def energy_level(mean_e, levels):
    return 0 if mean_e is None else int(sum(mean_e >= x for x in levels))


def build_layers(s, r, pad0, nb, X, mine, R, fsm, scale):
    """shared layers, rendered as their own MIDI (keeps each file under 16 channels)"""
    L = R.get("layers", {}); st = R["regions"]["style"][r["region"]]
    Ls = arr.Song(s.name + "_layers", s.bpm, swing=s.swing)
    lb = lambda b: b - pad0 * 4
    inr = lambda b: pad0 * 4 <= b < (pad0 + nb) * 4
    core = lambda b: r["bar0"] * 4 <= b < r["bar1"] * 4
    land = r["region"] not in ("ocean", "intro")
    if land and "heterophony" in L and st.get("het_prog") is not None:
        H = L["heterophony"]; Ls.track("het", st["het_prog"], vol=st.get("het_vol", H["vol"]))
        for h in X["het"]:
            if core(h["beat"]): Ls.add("het", lb(h["beat"]), h["dur"] * .92, fsm(h["semi"]) + 12 * H["octave"], H["vel"])
    if land and "horizon" in L:
        Hz = L["horizon"]; Ls.track("hz", Hz["prog"], vol=Hz["vol"])
        for h in X["horizon"]:
            if core(h["beat"]): Ls.add("hz", lb(h["beat"]), h["dur"] * .98, fsm(h["semi"]) + 12 * Hz["octave"], Hz["vel"])
    if land and "pad" in L:
        P = L["pad"]; Ls.track("pad", P["prog"], vol=P["vol"])
        for k in range(nb):
            b = k * 4
            for x in (-24, -17, -12): Ls.add("pad", b, 4, TONIC + x, P["vel"])
    if land and "energy" in L:
        E = L["energy"]; Ls.track("cine", 0, drum=True, vol=E["vol"])
        for k in range(nb):
            bar = pad0 + k; info = X["bars"].get(bar) or X["bars"].get(max(r["bar0"], min(bar, r["bar1"] - 1))) or {}
            lv = energy_level(info.get("mean_elev"), E["levels_m"]); b = k * 4
            for j in range(8 if lv < 3 else 16):
                stp = .5 if lv < 3 else .25
                Ls.add("cine", b + j * stp, .1, 82, 38 + (10 if j % 2 == 0 else 0) + 4 * lv)
            if lv >= 1:
                Ls.add("cine", b, .3, 35, 78 + 6 * lv); Ls.add("cine", b + 2.5, .3, 35, 66 + 6 * lv)
            if lv >= 2:
                Ls.add("cine", b + 1, .3, 41, 70); Ls.add("cine", b + 3, .3, 43, 74); Ls.add("cine", b + 3.5, .2, 41, 60)
            if lv >= 3:
                if k % 2 == 1: [Ls.add("cine", b + 3 + q * .25, .2, (45, 43, 41, 41)[q], 76 + q * 6) for q in range(4)]
                if bar % 4 == 0: Ls.add("cine", b, 1, 49, 64)
    if land and "plateau" in L:
        Pl = L["plateau"]; Ls.track("horn", 58, vol=Pl.get("horn_vol", 82)); Ls.track("bowl", 14, vol=Pl.get("bowl_vol", 62))
        for k in range(nb):
            bar = pad0 + k; info = X["bars"].get(bar) or {}
            if r["bar0"] <= bar < r["bar1"] and (info.get("mean_elev") or 0) >= L["plateau"]["min_m"]:
                Ls.add("horn", k * 4, 3.9, TONIC - 24, 64); Ls.add("horn", k * 4, 3.9, TONIC - 17, 52)
                if bar % 2 == 0: Ls.add("bowl", k * 4, 4, fsm(0) + 24, 52); Ls.add("bowl", k * 4 + 2, 2, fsm(7) + 12, 40)
    if "motif" in L and r["region"] != "intro":
        M = L["motif"]; Ls.track("motif", M["prog"], vol=M.get("vol", 88)); Ls.track("motif2", 8, vol=M.get("vol", 88))
        for bd in X["borders"]:  # the region that is being left plays the motif in its last bar, in its own scale
            if abs(bd["beat"] - r["bar1"] * 4) < 1e-6:
                b0 = lb(r["bar1"] * 4 - 4) + 1
                for k, x in enumerate(X["motif"]):
                    Ls.add("motif", b0 + k * .5, .6, fsm(x) + 12, M["vel"] - k * 2); Ls.add("motif2", b0 + k * .5, .9, fsm(x), M["vel"] - 10)
    if "coast_gliss" in L:
        Ls.track("gl", L["coast_gliss"]["prog"], vol=84)
        up = [fsm(x) for x in ladder(scale) if -5 <= x <= 19]
        for bd in X["borders"]:
            if abs(bd["beat"] - r["bar0"] * 4) < 1e-6 and bd["coast"]:
                seq = up if bd["coast"] == "landfall" else up[::-1]
                for k, p in enumerate(seq): Ls.add("gl", 3 + k / len(seq), .9, p, 62 + k)
    if L.get("events"):
        Ls.track("fx", 0, drum=True, vol=110)
        for ev in X["events"]:
            if not core(ev["beat"]): continue
            b = lb(ev["beat"])
            if ev["kind"] == "summit":
                for q in range(8): Ls.add("fx", b - 2 + q * .25, .2, 51, 40 + q * 8)
                Ls.add("fx", b, 2, 49, 116); Ls.add("fx", b, 2, 57, 100); Ls.add("fx", b, .5, 35, 110)
            elif ev["kind"] == "lowland":
                Ls.add("fx", b, 1, 35, 100); Ls.add("fx", b, 2, 52, 60)
            elif ev["kind"] == "abyss":
                Ls.add("fx", b, 1, 35, 112); Ls.add("fx", b + .02, 1, 35, 90); Ls.add("fx", b, 3, 52, 70)
    # anything inside a below-sea window: drop the shared percussion too
    for a, b in X["below"]:
        if inr(a):
            for nm, t in Ls.tr.items():
                if nm in ("cine",): t["notes"] = [n for n in t["notes"] if not (lb(a) <= n[0] < lb(b))]
    return Ls


def render_region(i, r, notes, islands, X, R, outdir, extra_tag=""):
    bpm = R["bpm"]; bar = 4 * 60 / bpm; L = R.get("layers", {}); scale = R["pitch"]["base_scale"]
    style = R["regions"]["style"][r["region"]]
    pad0 = r["bar0"] - 1
    nb = r["bar1"] - r["bar0"] + 2
    mine = [n for n in notes if r["bar0"] * 4 <= n["beat"] < r["bar1"] * 4]
    rough = {round(n["beat"] - pad0 * 4, 3): n.get("rough", 0) for n in mine} if L else None
    T = FakeTune(f"{i:02d}_{r['region']}{extra_tag}", [(n["beat"] - pad0 * 4, n["dur"], n["semi"]) for n in mine], nb,
                 [(x["beat"] - pad0 * 4, TONIC + x["semi"]) for x in islands if r["bar0"] * 4 <= x["beat"] < r["bar1"] * 4],
                 rough=rough, motif=X.get("motif") if X else None)
    arr.NB = nb
    s = st30.STATIONS[style["station"]](T)
    s.bpm, s.bpm_end = bpm, None
    smap = s.meta.get("smap") or {}
    fsm = lambda semi: TONIC + semi + (smap.get(semi % 12, semi % 12) - semi % 12)
    if X and "dynamics" in L and "mel" in s.tr:  # uphill louder, downhill softer
        D = L["dynamics"]; out = []
        for b, d, p, v in s.tr["mel"]["notes"]:
            ab = b + pad0 * 4; src = next((n for n in mine if n["beat"] - 1e-6 <= ab < n["beat"] + n["dur"]), None)
            dv = 0 if src is None else int(round(np.clip(src["slope"] / D["slope_ref_m_per_km"], -1, 1) * D["max_vel_delta"]))
            out.append((b, d, p, int(max(1, min(127, v + dv)))))
        s.tr["mel"]["notes"] = out
    if X and "below_sea" in L:  # below sea level the accompaniment drops out
        keep = set(L["below_sea"]["keep"])
        for a, b in X["below"]:
            if r["bar0"] * 4 <= a < r["bar1"] * 4:
                for nm, t in s.tr.items():
                    if nm not in keep: t["notes"] = [n for n in t["notes"] if not (a - pad0 * 4 <= n[0] < b - pad0 * 4)]
    nondrum = sum(1 for t in s.tr.values() if not t["drum"])
    if nondrum > 13: print(f"  warning: {T.key} has {nondrum} melodic tracks; microtone groups may exceed 15 MIDI channels")
    (outdir / "midi").mkdir(exist_ok=True); (outdir / "_wav").mkdir(exist_ok=True)
    mid = outdir / f"midi/{T.key}.mid"; melmid = outdir / f"midi/{T.key}_mel.mid"
    s.midi().write(str(mid)); s.midi(only={"mel"}).write(str(melmid))
    full, melw = outdir / f"_wav/{T.key}.wav", outdir / f"_wav/{T.key}_mel.wav"
    arr.fluid(mid, full); arr.fluid(melmid, melw)
    layw = None
    if X and L:
        Ls = build_layers(s, r, pad0, nb, X, mine, R, fsm, scale)
        if any(t["notes"] for t in Ls.tr.values()):
            lm = outdir / f"midi/{T.key}_layers.mid"; Ls.midi().write(str(lm))
            layw = outdir / f"_wav/{T.key}_layers.wav"; arr.fluid(lm, layw)
    for n in mine:
        lb_ = n["beat"] - pad0 * 4
        n["t"] = round(pad0 * bar + s.sec(lb_), 4); n["d"] = round(s.sec(lb_ + n["dur"]) - s.sec(lb_), 4)
        n["p"] = fsm(n["semi"]); n["station"] = style["station"]
    return full, melw, layw, pad0 * bar, nb * bar


def load_wav(wav, n):
    a, sr = sf.read(wav, always_2d=True)
    assert sr == SR
    a = a[:n, :2]
    if a.shape[0] < n: a = np.vstack([a, np.zeros((n - a.shape[0], a.shape[1]))])
    return a


def place(master, a, start, fade_in, fade_out, bar, scale):
    n = a.shape[0]; a = a * scale
    env = np.ones(n); h = int(bar * SR / 2)
    if fade_in:
        env[:int(bar * SR) - h] = 0; env[int(bar * SR) - h:int(bar * SR)] = np.linspace(0, 1, h)
    if fade_out:
        e0 = n - int(bar * SR); env[e0 + h:] = 0; env[e0:e0 + h] = np.linspace(1, 0, h)
    a = a * env[:, None]
    i0 = int(round(start * SR))
    if i0 < 0: a = a[-i0:]; i0 = 0
    end = i0 + a.shape[0]
    if end > master.shape[0]: master.resize((end, 2), refcheck=False)
    master[i0:end] += a
    return master


def limiter(x, ceiling):
    env = maximum_filter1d(np.abs(x).max(1), size=int(0.006 * SR))
    g = np.minimum(1.0, ceiling / (env + 1e-9))
    g = uniform_filter1d(g, size=int(0.012 * SR))
    g = np.minimum(g, ceiling / (np.abs(x).max(1) + 1e-9))
    return x * g[:, None]


def _np(o):
    return o.item() if hasattr(o, "item") else str(o)


def main():
    rules_p = HERE / (sys.argv[1] if len(sys.argv) > 1 else "rules.yaml")
    R = yaml.safe_load(open(rules_p))
    outdir = HERE / "out" / R["version"]; outdir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DER / "profile.csv")
    df = assign(df, R)
    total = float(df.t0.iloc[-1] + df.beats.iloc[-1])
    runs, nbars = region_runs(df, total)
    notes, islands = melody(df, runs, R)
    X = data_layers(df, runs, notes, R, nbars) if R.get("layers") else None
    I = R.get("intro_bars", 0)
    if I:
        shift_all(notes, islands, runs, X, I); nbars += I
    if X and R["coda_bars"]:  # the last ocean also says goodbye before the loop lands back on the coast
        X["borders"].append(dict(beat=nbars * 4, frm=runs[-1]["region"], to="coda", coast=None))
    bpm = R["bpm"]; bar = 4 * 60 / bpm
    print(f"route {total:.1f} beats → {nbars} bars incl. intro {I}, {nbars * bar:.1f}s @ {bpm} BPM; notes {len(notes)}, islands {len(islands)}")
    if X: print(f"  heterophony {len(X['het'])}, horizon {len(X['horizon'])}, events {[(e['kind'], e['elev']) for e in X['events']]}, "
                f"below-sea windows {len(X['below'])}, motif {X['motif']}")

    master = np.zeros((int((nbars + R["coda_bars"] + 3) * bar * SR), 2)); melmaster = np.zeros_like(master)
    cb = R["coda_bars"]

    def put(i, r, full, melw, layw, start, length, fade_in, fade_out, gain):
        nonlocal master, melmaster
        n = int(round(length * SR)); a = load_wav(full, n); m = load_wav(melw, n)
        if layw: a = a + load_wav(layw, n)
        c0, c1 = int(bar * SR), n - int(bar * SR)
        k = 0.12 * gain / (np.sqrt(np.mean(a[c0:c1] ** 2)) + 1e-9)
        master = place(master, a, start, fade_in, fade_out, bar, k)
        melmaster = place(melmaster, m, start, fade_in, fade_out, bar, k)

    for i, r in enumerate(runs):
        full, melw, layw, start, length = render_region(i, r, notes, islands, X, R, outdir)
        last = i == len(runs) - 1
        put(i, r, full, melw, layw, start, length, i > 0, not last or cb > 0, R["regions"]["style"][r["region"]]["gain"])
        st = R["regions"]["style"][r["region"]]
        r.update(t0=round(r["bar0"] * bar, 3), t1=round(r["bar1"] * bar, 3), zh=st["zh"], station=st["station"])
        print(f"  {i:02d} {r['zh']:12s} bars {r['bar0']:3d}–{r['bar1']:3d}  {r['t0']:6.1f}–{r['t1']:6.1f}s  {r['km']:7.0f} km  "
              f"{len([n for n in notes if r['bar0'] * 4 <= n['beat'] < r['bar1'] * 4])} notes  {','.join(r['countries'])}")
    coda = []
    if cb:
        r0 = next(r for r in runs if r["region"] != "intro")
        shift = (nbars - r0["bar0"]) * 4
        coda = [dict(n, beat=n["beat"] + shift, coda=True) for n in notes if r0["bar0"] * 4 <= n["beat"] < (r0["bar0"] + cb) * 4]
        rc = dict(r0, bar0=nbars, bar1=nbars + cb)
        Xc = None
        if X:
            Xc = dict(X, het=[dict(h, beat=h["beat"] + shift) for h in X["het"] if r0["bar0"] * 4 <= h["beat"] < (r0["bar0"] + cb) * 4],
                      horizon=[], events=[], below=[], borders=[dict(beat=nbars * 4, frm="ocean", to=r0["region"], coast="landfall")],
                      bars={nbars + k: X["bars"].get(r0["bar0"] + k, {}) for k in range(-1, cb + 1)})
        full, melw, layw, start, length = render_region(len(runs), rc, coda, [], Xc, R, outdir, "_coda")
        put(len(runs), rc, full, melw, layw, start, length, True, False, 1.0)
        e0 = int((nbars + cb - 1) * bar * SR); f = master.shape[0] - e0
        ramp = np.linspace(1, 0, f) ** 1.5
        master[e0:] *= ramp[:, None]; melmaster[e0:] *= ramp[:, None]
    end = int((nbars + cb + 1) * bar * SR)
    master, melmaster = master[:end], melmaster[:end]

    meter = pyloudnorm.Meter(SR); ceil = R["mix"].get("ceiling", 0.97)
    for _ in range(3):
        lufs = meter.integrated_loudness(master)
        g = 10 ** ((R["mix"]["target_lufs"] - lufs) / 20)
        master *= g; melmaster *= g
        master = limiter(master, ceil)
    master = np.clip(master, -ceil, ceil)
    sf.write(outdir / "full.wav", master.astype(np.float32), SR)
    m = melmaster / (np.abs(melmaster).max() + 1e-9) * 0.89
    sf.write(outdir / "mel.wav", m.astype(np.float32), SR)
    final_lufs = meter.integrated_loudness(master)

    alln = notes + coda
    json.dump(dict(version=R["version"], bpm=bpm, rules=R, notes=alln, islands=islands, runs=runs,
                   layers=None if not X else {k: X.get(k) for k in ("het", "horizon", "events", "below", "borders", "motif", "motif_elev")}),
              open(outdir / "notes.json", "w"), ensure_ascii=False, indent=1, default=_np)
    json.dump(dict(name=f"lat30_{R['version']}", bpm=bpm, dur=round(end / SR, 3),
                   bars=[round(i * bar, 4) for i in range(nbars + cb + 1)],
                   notes=[dict(t=n["t"], d=n["d"], p=n["p"], beat=n["beat"], region=n["region"]) for n in alln],
                   segs=[dict(st=r["station"], cn=r["zh"], t0=r["t0"], t1=r["t1"]) for r in runs]),
              open(outdir / "score.json", "w"), ensure_ascii=False, indent=1, default=_np)
    json.dump(runs, open(outdir / "regions.json", "w"), ensure_ascii=False, indent=1, default=_np)
    print(f"full.wav {end / SR:.1f}s  LUFS {final_lufs:.1f}  peak {np.abs(master).max():.2f}")


if __name__ == "__main__":
    main()
