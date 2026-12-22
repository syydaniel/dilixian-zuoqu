"""Mix one region's single-instrument Suno stems (one instrument per track) into a stereo mix.

Run from 作曲/: .venv/bin/python mix_region.py <stems_dir> <t0> <t1> [out.wav]
- Every stem is cut to the region window [t0, t1 + tail] (anything Suno played outside it is removed), with short fades.
- Level: each stem is normalised by its active RMS (frames above −50 dBFS), then set to its target dB below the lead.
  Pan and a shared hall reverb send per instrument. Levels are rules written here, measured, not by ear.
- Master: −14 LUFS, peak ceiling −1 dBFS. Writes the mix plus a levels.json report.
"""
import json, sys
from pathlib import Path
import numpy as np, soundfile as sf, pyloudnorm as pyln
from pedalboard import Pedalboard, Reverb, HighpassFilter

S = Path(sys.argv[1]); T0, T1 = float(sys.argv[2]), float(sys.argv[3])
OUT = Path(sys.argv[4]) if len(sys.argv) > 4 else S / "mix.wav"
TAIL = 2.0
# id: (dB vs lead, pan −1..1, reverb send 0..1, highpass Hz), per region (picked from the stems path)
MIXES = {"01_east_asia": {
    "guzheng": (0, 0.0, .25, 60), "erhu": (-5, -0.30, .30, 150), "dizi": (-6, 0.35, .30, 250), "pipa": (-8, 0.40, .20, 90),
    "violins": (-9, -0.50, .40, 150), "cellos": (-11, 0.25, .35, 40), "bass": (-9, 0.0, .10, 30), "dungchen": (-11, -0.15, .40, 30),
    "bowl": (-13, 0.55, .50, 200), "glock": (-6, 0.20, .35, 400), "celesta": (-8, -0.20, .35, 300),
    "dagu": (-7, 0.0, .25, 30), "tanggu": (-10, -0.20, .25, 60), "shaker": (-17, 0.45, .15, 2000), "cymbals": (-14, 0.30, .30, 300),
}, "02_south_asia": {
    # Suno adds a low C drone to most Hindustani parts (measured), so pitched parts get a high-pass just under their lowest written note.
    # sarangi is the weakest part (≈0.55 exact pitch after drone removal), so it sits lower.
    "sitar": (0, 0.0, .25, 180), "swarmandal": (-11, 0.45, .40, 800), "tanpura": (-12, -0.10, .30, 40), "bansuri": (-6, 0.35, .30, 400),
    "sarangi": (-13, -0.35, .35, 330), "violins": (-11, -0.50, .40, 200), "cellos": (-12, 0.25, .35, 40), "dungchen": (-11, -0.15, .40, 30),
    "tabla": (-7, 0.10, .20, 60), "dhol": (-8, 0.0, .20, 30), "ghungroo": (-16, 0.40, .15, 2000), "nagara": (-10, -0.25, .25, 50),
    "glock": (-8, 0.20, .35, 450), "celesta": (-9, -0.20, .35, 250),
}, "03_iran_plateau": {
    # high-pass just under each part's lowest written note (santur G3, kamancheh D4, ney D5, tar D#4, violins G#4, glock D5, celesta D4).
    # tombak/daf/dohol are rebuilt from Suno's own strokes on the MIDI hits (drum_oneshots.py); ney is comped (comp_repeat.py).
    "santur": (0, 0.0, .25, 180), "kamancheh": (-6, -0.30, .30, 260), "ney": (-6, 0.35, .35, 500), "tar": (-8, 0.40, .20, 280),
    "violins": (-10, -0.50, .40, 380), "cellos": (-12, 0.25, .35, 55), "bass": (-10, 0.0, .15, 40),
    "tombak": (-7, 0.10, .20, 60), "daf": (-8, 0.0, .25, 40), "dohol": (-9, -0.25, .25, 40), "zang": (-16, 0.40, .20, 2000),
    "glock": (-8, 0.20, .35, 500), "celesta": (-9, -0.20, .35, 260),
}, "04_west_asia": {
    # maqam Hijaz; qanun lead (G#3), oud low (G#2). Violas 0.60 exact → low. Darbuka/riq/bendir rebuilt from Suno strokes; ney comped.
    "qanun": (0, 0.0, .25, 190), "oud": (-5, -0.30, .20, 95), "violin": (-6, 0.35, .35, 500), "ney": (-6, 0.30, .35, 480),
    "violins": (-10, -0.45, .40, 190), "violas": (-14, 0.45, .40, 240), "cellos": (-12, 0.20, .35, 55),
    "darbuka": (-7, 0.10, .20, 60), "riq": (-14, -0.35, .20, 1500), "bendir": (-8, 0.0, .25, 40),
    "glock": (-8, 0.20, .35, 500), "celesta": (-9, -0.20, .35, 260),
}, "05_nile_libya": {
    # maqam Rast on C, Egyptian firqa; violin lead (G3), oud (G2). High-pass just under each lowest written note — for the accordion
    # (C4) this also removes the extra low octave Suno added (measured). Weak parts sit low: rebab 0.79, accordion 0.88/ctrl 0.68,
    # cellos C-centred but wandering, celesta 0.83. Tabla/riq/frame rebuilt from Suno strokes; glock re-pitched from one Suno stroke.
    "violin": (0, 0.0, .25, 180), "oud": (-5, -0.30, .20, 90), "violins": (-9, -0.45, .40, 380), "kawala": (-6, 0.35, .35, 500),
    "rebab": (-14, 0.40, .30, 280), "accordion": (-14, -0.20, .35, 240), "cellos": (-13, 0.20, .35, 55),
    "tabla": (-7, 0.10, .20, 60), "riq": (-14, -0.35, .20, 1500), "frame": (-9, 0.0, .30, 40), "cymbal": (-12, 0.25, .60, 300),
    "glock": (-9, 0.20, .35, 550), "celesta": (-11, -0.20, .35, 270),
}, "06_maghreb": {
    # Gnawa: ghaita lead (A#3), mandole an octave below, guembri groove pushed forward (energy steps up). Violin section dropped
    # (two takes ignored the written notes); shaker not generated (same hits as qraqeb). Qraqeb/claps/tbel rebuilt from Suno strokes,
    # glock re-pitched from one Suno stroke; celesta weak (0.17 exact) → very low. Cellos C-centred with in-scale D#/F/A#.
    "ghaita": (0, 0.0, .25, 210), "mandole": (-5, -0.35, .20, 105), "guembri": (-4, 0.0, .15, 45), "violin": (-6, 0.40, .35, 360),
    "cellos": (-13, 0.20, .35, 55), "qraqeb": (-9, 0.35, .20, 1500), "claps": (-10, -0.35, .25, 400), "tbel": (-6, 0.0, .25, 40),
    "glock": (-9, 0.20, .35, 560), "celesta": (-14, -0.20, .35, 280),
}, "07_ocean": {
    # Atlantic crossing, a breath between Maghreb and the Gulf coast: depth line on cellos (lead, 0.93) + vibes an octave up (1.00);
    # horns (first brass) weak (0.57, end of line off) → colour only. Harp 1.00. Crotales: both takes sit 2 octaves low with a
    # tremolo (pitch class right on every note) → 700 Hz high-pass keeps only the written-octave partials, very low. Ocean drum
    # shaped to one swell per written note (swell_env.py). Glock/celesta reuse region 5's audio (same motif, note for note).
    "cellos": (0, 0.20, .35, 150), "vibes": (-3, -0.25, .40, 300), "horns": (-7, -0.40, .45, 75), "harp": (-5, 0.40, .35, 150),
    "crotales": (-16, 0.30, .60, 700), "oceandrum": (-9, 0.0, .30, 40), "glock": (-10, 0.20, .40, 550), "celesta": (-12, -0.20, .40, 270),
}, "08_gulf_coast": {
    # Gulf Coast blues, first full kit, drier room. Slide guitar lead (1.00 / ctrl 0.28), tenor sax an octave below (1.00 / 0.33).
    # Organ take 2: Suno added pedal-bass roots → 185 Hz high-pass (just under G3); written-chord share 0.50 vs 0.23, kept low.
    # Guitar shuffle follows the chord changes (0.58 vs 0.26, adds the blues 7th). Bass take 1 exact 0.64 (take 2 worse).
    # Harmonica 1.00 / 0.76 (5 notes). Kick/snare/hi-hat rebuilt from Suno strokes; hi-hat take carries low rumble → 2 kHz HPF.
    # Glock re-pitched from region 5's stroke; tambourine not generated (same hits as the hi-hat); hz strings and pad left out.
    "slide": (0, 0.0, .25, 170), "tenorsax": (-6, -0.30, .30, 105), "guitar": (-8, 0.40, .15, 80), "organ": (-12, -0.40, .30, 185),
    "bass": (-6, 0.0, .10, 40), "kick": (-7, 0.0, .10, 30), "snare": (-9, 0.05, .20, 80), "hihat": (-14, 0.35, .10, 2000),
    "harmonica": (-7, 0.30, .30, 420), "glock": (-10, 0.20, .35, 580), "celesta": (-12, -0.20, .35, 290),
}, "09_mexico": {
    # norteño / mariachi, brightest region so far: accordion lead (1.00, exact 1.00), mariachi violin a third below (1.00 / 0.57),
    # trumpets on the high line (1.00 / 0.39, exact 0.52) pushed forward, bajo sexto chops (chord share 0.53 / 0.23), tololoche
    # (exact 1.00). Kick/snare rebuilt from region 8's Suno kit strokes (same kit, no new take). Glock/celesta reuse region 5/7 audio.
    "accordion": (0, 0.0, .25, 240), "violin": (-5, -0.35, .30, 200), "trumpets": (-4, 0.35, .35, 360), "bajosexto": (-8, -0.20, .15, 150),
    "tololoche": (-6, 0.0, .10, 55), "kick": (-7, 0.0, .10, 30), "snare": (-9, 0.05, .20, 80),
    "glock": (-10, 0.20, .35, 550), "celesta": (-12, -0.20, .35, 270),
}, "10_ocean": {
    # Pacific, the widest water and the build to the end: depth line sung by a wordless male choir (lead; comp_notes.py picked
    # per note from both takes, take 1 sang the closing rise one note late) with cellos an octave up (0.87 / 0.49). Koto
    # arpeggios (1.00 / 0.60), marimba take 2 (0.96 / 0.49, exact 0.96). Tubular bells: take 2 struck a stray C on every
    # other note → comp_notes.py placed take 2's own G/E strikes on every written note (0.84 vs 0.02); both takes struck E5 for
    # the final written E6, so that one strike is pitch-shifted up an octave. Ocean drum shaped by swell_env.py. Deepest-water
    # hit: dagu (region 1's take) + cymbal (region 5's crash). Glock/celesta reuse region 5/7 audio (same motif).
    "choir": (0, 0.0, .45, 75), "cellos": (-3, 0.20, .40, 150), "koto": (-6, -0.35, .30, 150), "marimba": (-8, 0.35, .30, 300),
    "bells": (-10, -0.15, .55, 350), "oceandrum": (-9, 0.0, .30, 40), "dagu": (-4, 0.0, .35, 30), "cymbals": (-8, 0.10, .55, 300),
    "glock": (-10, 0.20, .40, 550), "celesta": (-12, -0.20, .40, 270),
}, "11_east_asia_coda": {
    # Coda, back over the East China Sea where the piece began (rule 7: the last 2 bars replay the first coordinates). Guzheng
    # lead (1.00 / 0.62), dizi (exact 1.00), pipa (1.00 / 0.69), erhu (1.00 / 0.80: few pitch classes, so the control is high;
    # kept lower), cellos A2 A2 A2 C2 (exact 0.75). Dagu reuses region 1's take (rebuilt on the two written hits).
    "guzheng": (0, 0.0, .35, 200), "dizi": (-4, 0.30, .35, 400), "pipa": (-7, -0.30, .25, 150), "erhu": (-9, -0.15, .35, 300),
    "cellos": (-6, 0.15, .35, 55), "dagu": (-6, 0.0, .35, 30),
}}
MIX = next((v for k, v in MIXES.items() if k in str(S.resolve())), None)
if MIX is None: sys.exit(f"MIXES 表里没有这个地区：{S}。现在有：{'、'.join(MIXES)}。换了线要照这条线的地区和乐器重写 MIXES。")
sr = None; bus = None; wet = None; rep = {}
for f in sorted(S.glob("[0-9][0-9]_*.wav")):
    pid = f.stem.split("_", 1)[1]
    if pid not in MIX: continue
    x, sr = sf.read(f, always_2d=True); x = x.astype(np.float32)
    a, b = int(T0 * sr), int((T1 + TAIL) * sr); seg = np.zeros((b - a, 2), np.float32); seg[: max(0, min(len(x), b) - a)] = x[a:b][: b - a]
    fi, fo = int(.01 * sr), int(TAIL * sr)
    seg[:fi] *= np.linspace(0, 1, fi)[:, None]; seg[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2
    db, pan, send, hp = MIX[pid]
    seg = Pedalboard([HighpassFilter(hp)])(seg.T, sr).T
    m = seg.mean(1); fr = int(.05 * sr); n = len(m) // fr
    e = np.sqrt((m[: n * fr].reshape(n, fr) ** 2).mean(1)); act = e[e > 10 ** (-50 / 20)]
    rms = float(np.sqrt((act ** 2).mean())) if len(act) else 0.0
    g = (10 ** ((-20 + db) / 20) / rms) if rms > 0 else 0.0
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    st = seg * g * np.array([l, r], np.float32) * np.sqrt(2)
    bus = st if bus is None else bus + st; wet = st * send if wet is None else wet + st * send
    rep[pid] = dict(active_rms_db=round(20 * np.log10(rms + 1e-12), 1), target_db=db, gain_db=round(20 * np.log10(g + 1e-12), 1), pan=pan, send=send,
                    active_s=round(len(act) * .05, 1))
rev = Pedalboard([Reverb(room_size=.6, damping=.5, wet_level=1.0, dry_level=0.0, width=1.0)])(wet.T, sr).T
mix = bus + .35 * rev
meter = pyln.Meter(sr); L = meter.integrated_loudness(mix)
mix = mix * 10 ** ((-14 - L) / 20)
from scipy.ndimage import maximum_filter1d, uniform_filter1d
for _ in range(3):  # peak limiter: 5 ms look-around gain envelope, ceiling −1 dBFS
    pk = maximum_filter1d(np.abs(mix).max(1), int(.005 * sr) * 2 + 1)
    g = uniform_filter1d(np.minimum(1.0, .891 / np.maximum(pk, 1e-9)), int(.005 * sr) * 2 + 1)
    mix = mix * g[:, None]
mix = np.clip(mix, -.891, .891)
sf.write(OUT, mix.astype(np.float32), sr)
rep["_master"] = dict(lufs_in=round(L, 1), lufs_out=round(meter.integrated_loudness(mix), 1), peak=round(float(np.abs(mix).max()), 3), seconds=round(len(mix) / sr, 2))
json.dump(rep, open(OUT.with_suffix(".levels.json"), "w"), ensure_ascii=False, indent=1)
for k, v in rep.items(): print(k, v)
