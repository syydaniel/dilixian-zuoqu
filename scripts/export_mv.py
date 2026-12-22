"""Export everything the MV needs into one JSON, on the RELEASE audio clock.

Run from 作曲/: .venv/bin/python export_mv.py
Writes mv/public/line/mv_data.json and mv/public/line/release.wav (copy of the final master, line.yaml: release_wav).

Clock: song time (notes.json) = (route beats + 8 intro beats) × 0.625 s. The release file starts 0.3 s before
song time 5.0, so release time = song time − 4.7. Every profile cell gets its own release time with the same rule
the melody used (land 50 km/beat, ocean 250 km/beat), so a cell crosses the playhead exactly when its note sounds.
"""
import json, shutil, sys
from pathlib import Path
import numpy as np, pandas as pd, yaml
import librosa

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
OUT = HERE / "mv/public/line"; OUT.mkdir(parents=True, exist_ok=True)
REL = HERE / LINE.get("release_wav", f"out/{VER}/master.wav")  # 定稿母带
R = yaml.safe_load(open(HERE / LINE.get("rules", "rules.yaml")))
N = json.load(open(HERE / f"out/{VER}/notes.json"))
SPB = 60 / R["bpm"]; SHIFT = float(LINE.get("release_shift", -4.7));  # 母带相对作曲时间的偏移（30°N 实例：母带比作曲时间 5.0 s 早 0.3 s 开始 → −4.7）
INTRO_BEATS = 8
rel = lambda song_t: round(song_t + SHIFT, 4)

# ---- profile on the music clock
df = pd.read_csv(DER / "profile.csv")
km = float(df.route_km.iloc[1] - df.route_km.iloc[0])
T = R["time"]
beats = np.where(df.medium == "land", km / T["land_km_per_beat"], km / T["ocean_km_per_beat"])
t_song = (np.cumsum(beats) - beats + INTRO_BEATS) * SPB
df["t"] = t_song + SHIFT
P = R["pitch"]
def semis(e):  # semitones above sea level, the melody's own curve
    e = np.asarray(e, float)
    return np.where(e >= 0, P["up_semis"] * np.sqrt(np.clip(e, 0, None) / P["up_ref_m"]),
                    -P["down_semis"] * np.sqrt(np.clip(-e, 0, None) / P["down_ref_m"]))
step = 2  # 0.02° per point
g = df.iloc[::step]
bm = df.band_max.fillna(df.elev).rolling(step, min_periods=1).max().iloc[::step]
prof = dict(
    t=[round(x, 3) for x in g.t], lon=[round(x, 3) for x in g.lon], km=[round(x, 1) for x in g.route_km],
    elev=[round(x, 1) for x in g.elev], s=[round(x, 3) for x in semis(g.elev)],
    band=[round(x, 3) for x in semis(bm)], rough=[round(x, 1) for x in g.rough.fillna(0)],
    land=[int(m == "land") for m in g.medium],
)

# ---- melody, layers, regions
notes = [dict(t=rel(n["t"]), d=n["d"], p=n["p"], semi=n["semi"] + 5, elev=n["elev"], lon=round((n["lon0"] + n["lon1"]) / 2, 3),
              region=n["region"], het=n.get("het_steps", 0), rough=n.get("rough", 0)) for n in N["notes"]]
L = N["layers"]
b2t = lambda b: rel(b * SPB)
het = [dict(t=b2t(h["beat"]), d=h["dur"] * SPB, semi=h["semi"] + 5) for h in L["het"]]
horizon = [dict(t=b2t(h["beat"]), d=h["dur"] * SPB, semi=h["semi"] + 5, elev=h["elev"]) for h in L["horizon"]]
events = [dict(kind=e["kind"], t=b2t(e["beat"]), elev=e["elev"], lon=e["lon"]) for e in L["events"]]
borders = [dict(t=b2t(b["beat"]), frm=b["frm"], to=b["to"], coast=b["coast"]) for b in L["borders"]]
islands = [dict(t=b2t(x["beat"]), elev=x["elev"], lon=x["lon0"]) for x in N["islands"]]
INFO = {  # scale + lead per region (from the making-of doc, section 3 table)
    "intro": ("序 · 东海", "海平面 = G3", ""),
    "east_asia": ("东亚", "中国五声", "古筝"),
    "south_asia": ("喜马拉雅—南亚", "印度音阶", "西塔琴"),
    "iran_plateau": ("伊朗高原", "波斯 Shur 调式", "桑图尔"),
    "west_asia": ("西亚", "阿拉伯 Hijaz", "卡龙琴"),
    "nile_libya": ("尼罗河—撒哈拉", "阿拉伯 Rast", "埃及小提琴"),
    "maghreb": ("马格里布", "Gnawa 五声", "加伊塔双簧管"),
    "ocean_atl": ("大西洋", "水越深，音越低", "大提琴组"),
    "gulf_coast": ("墨西哥湾沿岸", "布鲁斯", "滑棒吉他"),
    "mexico": ("墨西哥高原", "诺特尼奥", "手风琴"),
    "ocean_pac": ("太平洋", "水越深，音越低", "男声合唱"),
    "coda": ("回到东海", "中国五声", "古筝"),
}
regions = []
oc = 0
for r in N["runs"]:
    key = r["region"]
    if key == "ocean":
        key = "ocean_atl" if oc == 0 else "ocean_pac"; oc += 1
    if key not in INFO:
        sys.exit(f"INFO 表里没有「{key}」。换了线要照 rules.yaml 的地区补上：中文名、音阶、领奏乐器。现在有：{'、'.join(INFO)}")
    zh, scale, lead = INFO[key]
    regions.append(dict(key=key, zh=zh, scale=scale, lead=lead, t0=rel(r["t0"]), t1=rel(r["t1"]), lon0=r["lon0"], lon1=r["lon1"], km=round(r["km"])))
end_song = 252.0  # 30°N only: the coda is song 245.0–252.0 at lon 123 — change these for another line
regions.append(dict(key="coda", zh=INFO["coda"][0], scale=INFO["coda"][1], lead=INFO["coda"][2], t0=rel(245.0), t1=rel(end_song),
                    lon0=123.0, lon1=123.0, km=0))

# ---- audio-driven pulses from the release master (what the viewer actually hears)
shutil.copy(REL, OUT / "release.wav")
y, sr = librosa.load(REL, sr=22050, mono=True)
hop = sr // 30  # one value per video frame
rms = librosa.feature.rms(y=y, frame_length=hop * 2, hop_length=hop)[0]
S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
fr = librosa.fft_frequencies(sr=sr, n_fft=2048)
low = S[fr < 160].sum(0); high = S[fr > 3000].sum(0)
onset = librosa.onset.onset_strength(S=librosa.amplitude_to_db(S[fr < 200]), sr=sr, hop_length=hop)
peaks = librosa.util.peak_pick(onset, pre_max=3, post_max=3, pre_avg=8, post_avg=8, delta=onset.std() * 0.9, wait=4)
norm = lambda a: [round(float(v), 3) for v in a / (np.percentile(a, 99.5) + 1e-9)]
audio = dict(fps=30, rms=norm(rms), low=norm(low), high=norm(high),
             kicks=[dict(t=round(float(p) / 30, 3), v=round(float(onset[p] / onset.max()), 3)) for p in peaks],
             dur=round(len(y) / sr, 3))

data = dict(meta=dict(km_total=round(float(df.route_km.iloc[-1] + km)), notes=len(notes), lat=float(LINE["lat"]), name=LINE.get("name", ""),
                      sea_semi_note="G3", px_note="semi = semitones above sea level (G3)", shift=SHIFT,
                      up_semis=P["up_semis"], down_semis=P["down_semis"]),
            profile=prof, notes=notes, het=het, horizon=horizon, events=events, borders=borders, islands=islands,
            motif=dict(semis=[s + 5 for s in L["motif"]], elev=L["motif_elev"]), below=[[b2t(a), b2t(b)] for a, b in L["below"]],
            regions=regions, audio=audio)
(OUT / "mv_data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
print("profile pts", len(prof["t"]), "t", prof["t"][0], "→", prof["t"][-1], "| notes", len(notes), "| kicks", len(audio["kicks"]),
      "| audio", audio["dur"], "s | events", [(e["kind"], e["t"]) for e in events])
print("size", round((OUT / "mv_data.json").stat().st_size / 1e6, 2), "MB")
