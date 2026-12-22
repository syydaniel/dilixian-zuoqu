"""Per-instrument level envelopes for the MV's track panel, from the very stems and gains the region mixes used.

Run from 作曲/: .venv/bin/python export_tracks.py
Writes mv/public/line/tracks.json.

For each region: the stems folder mix_region.py read, the window [T0, T1 + 2 s tail] it cut, the gain it applied
(levels.json gain_db) and the region's master gain (−14 LUFS − lufs_in). Level = RMS of the gained stem per 1/60 s,
in dBFS, stored as 0–99 over −60…−10 dB. Times are on the release clock (song time − 4.7 s).
"""
import json, sys
from pathlib import Path
import numpy as np, soundfile as sf

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
TK = HERE / f"out/{VER}/suno/takes"
OUT = HERE / "mv/public/line/tracks.json"; OUT.parent.mkdir(parents=True, exist_ok=True)
SHIFT = float(LINE.get("release_shift", -4.7)); HOP = 1 / 60; TAIL = 2.0
REG = [  # key, stems dir, levels.json (None = the region folder's *v1.levels.json), song T0, T1 — 30°N only, rewrite for another line
    ("east_asia", "01_east_asia/all15", "01_east_asia/01_east_asia_suno_mix_v3.levels.json", 5.0, 52.5),
    ("south_asia", "02_south_asia/stems", None, 52.5, 72.5),
    ("iran_plateau", "03_iran_plateau/stems", None, 72.5, 92.5),
    ("west_asia", "04_west_asia/stems", None, 92.5, 107.5),
    ("nile_libya", "05_nile_libya/stems", None, 107.5, 140.0),
    ("maghreb", "06_maghreb/stems", None, 140.0, 162.5),
    ("ocean_atl", "07_ocean/stems", None, 162.5, 180.0),
    ("gulf_coast", "08_gulf_coast/stems", None, 180.0, 202.5),
    ("mexico", "09_mexico/stems", None, 202.5, 215.0),
    ("ocean_pac", "10_ocean/stems", None, 215.0, 245.0),
    ("coda", "11_east_asia_coda/stems", "11_east_asia_coda/11_尾声_Suno六轨_粗混v1.levels.json", 245.0, 250.0),
]
ZH = dict(guzheng="古筝", erhu="二胡", dizi="笛子", pipa="琵琶", violins="小提琴组", cellos="大提琴组", bass="低音提琴",
          dungchen="藏式长号", bowl="颂钵", glock="钟琴", celesta="钢片琴", dagu="大鼓", tanggu="堂鼓", shaker="沙锤", cymbals="钹",
          sitar="西塔琴", swarmandal="斯瓦曼达尔琴", tanpura="坦普拉", bansuri="班苏里笛", sarangi="萨朗吉", tabla="塔布拉鼓",
          dhol="多尔鼓", ghungroo="脚铃", nagara="纳加拉鼓", santur="桑图尔", kamancheh="卡曼切", ney="奈伊笛", tar="塔尔琴",
          tombak="通巴克鼓", daf="达夫鼓", dohol="多霍尔鼓", zang="指钹", qanun="卡龙琴", oud="乌德琴", violin="小提琴",
          violas="中提琴组", darbuka="达布卡鼓", riq="里克鼓", bendir="本迪尔鼓", kawala="卡瓦拉笛", rebab="热巴卜",
          accordion="手风琴", frame="框鼓", cymbal="钹", ghaita="加伊塔双簧管", mandole="曼多勒琴", guembri="古姆布里琴",
          qraqeb="铁响板", claps="拍手", tbel="大鼓", horns="圆号组", harp="竖琴", vibes="颤音琴", crotales="古钹",
          oceandrum="海浪鼓", slide="滑棒吉他", tenorsax="次中音萨克斯", guitar="原声吉他", organ="哈蒙德风琴", kick="底鼓",
          snare="军鼓", hihat="踩镲", harmonica="口琴", bajosexto="巴霍塞斯托", tololoche="低音提琴", trumpets="小号组",
          choir="男声合唱", koto="日本筝", marimba="马林巴", bells="管钟")
OVR = {("west_asia", "violin"): "阿拉伯小提琴", ("nile_libya", "violin"): "埃及小提琴", ("maghreb", "violin"): "安达卢斯小提琴",
       ("mexico", "violin"): "马里亚奇小提琴", ("nile_libya", "tabla"): "埃及塔布拉", ("gulf_coast", "bass"): "电贝斯"}
PERC = set("dagu tanggu shaker cymbals tabla dhol ghungroo nagara tombak daf dohol zang darbuka riq bendir frame cymbal qraqeb "
           "claps tbel crotales oceandrum kick snare hihat".split())
LOW = set("bass cellos tololoche guembri".split())
COLOR = set("glock celesta bowl bells".split())
PAD = set("violins violas tanpura dungchen organ horns swarmandal".split())
ORDER = {"lead": 0, "mel": 1, "pad": 2, "low": 3, "color": 4, "perc": 5}

out = []
for key, sd, lv, T0, T1 in REG:
    d = TK / sd
    lvf = TK / lv if lv else next(d.parent.glob("*v1.levels.json"), None)
    if not lvf or not lvf.exists():
        sys.exit(f"{key}：找不到 {lvf or d.parent / '*v1.levels.json'}。先跑 mix_region.py，输出写成 {d.parent.name}/<名字>v1.wav；"
                 "换了线，REG 表里的地区、目录和起止秒数要照这条线重写。")
    L = json.load(open(lvf)); master = -14.0 - L["_master"]["lufs_in"]
    tracks = []
    for f in sorted(d.glob("[0-9][0-9]_*.wav")):
        pid = f.stem.split("_", 1)[1]
        if pid not in L: continue
        x, sr = sf.read(f, always_2d=True, dtype="float32")
        a, b = int(T0 * sr), int((T1 + TAIL) * sr)
        seg = np.zeros(b - a, np.float32); m = x[a:b].mean(1); seg[: len(m)] = m
        fo = int(TAIL * sr); seg[-fo:] *= np.linspace(1, 0, fo) ** 2
        hop = int(round(HOP * sr)); n = len(seg) // hop
        rms = np.sqrt((seg[: n * hop].reshape(n, hop) ** 2).mean(1))
        rms = np.convolve(rms, np.ones(3) / 3, mode="same")
        db = 20 * np.log10(rms + 1e-9) + L[pid]["gain_db"] + master
        v = np.clip((db + 60) / 50 * 99, 0, 99).round().astype(int)
        role = "lead" if L[pid]["target_db"] == 0 else "perc" if pid in PERC else "low" if pid in LOW else \
               "color" if pid in COLOR else "pad" if pid in PAD else "mel"
        tracks.append(dict(id=pid, zh=OVR.get((key, pid), ZH.get(pid, pid)), role=role, env=v.tolist()))
    tracks.sort(key=lambda t: ORDER[t["role"]])
    out.append(dict(key=key, t0=round(T0 + SHIFT, 3), t1=round(T1 + SHIFT, 3), hz=60, tracks=tracks))
    print(key, len(tracks), [t["zh"] for t in tracks])
OUT.write_text(json.dumps(dict(regions=out), ensure_ascii=False, separators=(",", ":")))
print(OUT, round(OUT.stat().st_size / 1e6, 2), "MB")
