"""One instrument = one MIDI file = one Suno track. Per region, on the global 96 BPM timeline.

Run from 作曲/: .venv/bin/python export_parts.py v1 01_east_asia
Reads  out/<v>/suno/midi/regions/<region>.mid  (written by export_midi.py, core bars only)
Writes out/<v>/suno/parts/<region>/<nn>_<id>.mid  one instrument each, positioned from 00:00 so it lines up at bar 1
       out/<v>/suno/parts/<region>/parts.json / parts.md  seconds, notes, range, rule applied, Suno prompt

Rules (all disclosed, none touch the melody's notes except where stated):
- Each source part is assigned to ONE real instrument for the region (PARTS below).
- Notes outside that instrument's playable range are moved by whole octaves into range (pitch class and rhythm kept).
  The melody (guzheng) range covers it fully, so the melody is never moved.
- Percussion is split by GM drum note into separate instruments (one kind of drum per track).
"""
import json, sys
from pathlib import Path
import pretty_midi as pm

from common import PROJ as HERE, DER, VER, LINE  # HERE = 项目目录（line.yaml 所在）
v = sys.argv[1] if len(sys.argv) > 1 else "v1"
region = sys.argv[2] if len(sys.argv) > 2 else "01_east_asia"
O = HERE / "out" / v

# id, zh, en (for the prompt), source track, drum notes (None = pitched), playable range (MIDI), GM program for previews
PARTS = {
    "01_east_asia": [
        ("guzheng", "古筝", "guzheng (Chinese zither)", "mel", None, (38, 86), 107),
        ("erhu", "二胡", "erhu (Chinese two-string fiddle)", "het", None, (62, 93), 110),
        ("dizi", "笛子", "dizi (Chinese bamboo flute)", "fl", None, (69, 100), 73),
        ("pipa", "琵琶", "pipa (Chinese lute), tremolo and plucked", "comp", None, (45, 86), 105),
        ("violins", "小提琴组", "violin section, legato", "hz", None, (55, 100), 48),
        ("cellos", "大提琴组", "cello section, sustained", "pad", None, (36, 76), 42),
        ("bass", "低音提琴", "double bass, pizzicato and arco", "bass", None, (28, 60), 32),
        ("dungchen", "藏式长号", "Tibetan long horn (dungchen), low drone", "horn", None, (31, 50), 58),
        ("bowl", "颂钵", "Tibetan singing bowls", "bowl", None, (60, 96), 14),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
        ("dagu", "大鼓", "Chinese big drum (dagu), deep hits", ("cine", "fx"), {35, 36}, None, 0),
        ("tanggu", "堂鼓", "Chinese tom drums (tanggu)", "cine", {41, 43, 45, 47, 48, 50}, None, 0),
        ("shaker", "沙锤", "shaker", "cine", {82, 69, 70}, None, 0),
        ("cymbals", "钹", "Chinese cymbals (bo) and crash", ("cine", "fx"), {49, 51, 52, 55, 57}, None, 0),
    ],
    "02_south_asia": [
        ("sitar", "西塔琴", "sitar, Hindustani style with gentle meend", "mel", None, (48, 84), 104),
        ("swarmandal", "斯瓦曼达尔琴", "swarmandal (Indian zither), bright plucked strokes", "chik", None, (60, 96), 46),
        ("tanpura", "坦普拉", "tanpura drone", "tan", None, (36, 60), 104),
        ("bansuri", "班苏里笛", "bansuri (Indian bamboo flute)", "bans", None, (60, 91), 73),
        ("sarangi", "萨朗吉", "sarangi (Indian bowed fiddle)", "het", None, (55, 91), 110),
        ("violins", "小提琴组", "violin section, legato", "hz", None, (55, 100), 48),
        ("cellos", "大提琴组", "cello section, sustained", "pad", None, (36, 76), 42),
        ("dungchen", "藏式长号", "Tibetan long horn (dungchen), low drone", "horn", None, (31, 50), 58),
        ("tabla", "塔布拉鼓", "tabla (dayan and bayan)", "tabla", {60, 61, 62, 63, 64}, None, 0),
        ("dhol", "多尔鼓", "dhol drum, deep bass side", "cine", {35, 36}, None, 0),
        ("ghungroo", "脚铃", "ghungroo ankle bells", "cine", {82, 69, 70}, None, 0),
        ("nagara", "纳加拉鼓", "nagara kettle drums", "cine", {41, 43, 45, 47, 48, 50}, None, 0),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "03_iran_plateau": [  # Dastgah-e Shur; koron (quarter-flat) notes arrive rounded to the nearest semitone (export_midi.py)
        ("santur", "桑图尔", "Persian santur (hammered dulcimer)", "mel", None, (52, 89), 15),
        ("kamancheh", "卡曼切", "kamancheh (Persian spike fiddle)", "kam", None, (55, 91), 110),
        ("ney", "奈伊笛", "Persian ney (end-blown reed flute)", "ney", None, (58, 89), 77),
        ("tar", "塔尔琴", "Persian tar (plucked long-neck lute)", "het", None, (48, 86), 105),
        ("violins", "小提琴组", "violin section, legato", "hz", None, (55, 100), 48),
        ("cellos", "大提琴组", "cello section, sustained", "pad", None, (36, 76), 42),
        ("bass", "低音提琴", "double bass section, sustained arco", "drone", None, (28, 60), 43),
        ("tombak", "通巴克鼓", "tombak (Persian goblet drum)", "tom", {62, 63, 64}, None, 0),
        ("daf", "达夫鼓", "daf (Persian frame drum), deep hits", "cine", {35, 36}, None, 0),
        ("dohol", "多霍尔鼓", "dohol (large Persian barrel drum)", "cine", {41, 43, 45, 47, 48, 50}, None, 0),
        ("zang", "指钹", "zang (small finger cymbals), light ticks", "cine", {82, 69, 70}, None, 0),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "04_west_asia": [  # maqam Hijaz (mideast station). The lead is a fast 0.1 s trill line, so a plucked qanun plays it.
        ("qanun", "卡龙琴", "qanun (Arabic plucked zither)", "mel", None, (53, 89), 15),
        ("oud", "乌德琴", "oud (Arabic fretless lute)", "oud", None, (40, 76), 24),
        ("violin", "阿拉伯小提琴", "Arabic violin, maqam style with gentle slides", "het", None, (55, 100), 40),
        ("ney", "阿拉伯奈伊笛", "Arabic ney (end-blown reed flute)", "ney", None, (58, 89), 77),
        ("violins", "小提琴组", "violin section, legato", "str", None, (55, 100), 48),
        ("violas", "中提琴组", "viola section, legato", "hz", None, (48, 88), 41),
        ("cellos", "大提琴组", "cello section, sustained", ("drone", "pad"), None, (36, 76), 42),
        ("darbuka", "达布卡鼓", "darbuka (Arabic goblet drum)", "dr", {60, 61}, None, 0),
        ("riq", "里克手鼓", "riq (Arabic tambourine), jingles", ("dr", "cine"), {54, 82}, None, 0),
        ("bendir", "本迪尔鼓", "bendir (large frame drum), deep hits", "cine", {35, 36}, None, 0),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "05_nile_libya": [  # maqam Rast (rast station), Egyptian firqa colours: violin lead, accordion, kawala, rebab, tabla baladi
        ("violin", "埃及小提琴", "Egyptian violin, takht style, maqam Rast", "mel", None, (55, 100), 40),
        ("oud", "乌德琴", "oud (Arabic fretless lute)", "oud", None, (40, 76), 24),
        ("violins", "弦乐组", "Egyptian string section (firqa violins), legato", "str", None, (55, 100), 48),
        ("kawala", "卡瓦拉笛", "kawala (Egyptian end-blown cane flute)", "ney", None, (60, 96), 77),
        ("rebab", "热巴卜", "rebab (Egyptian spike fiddle)", "het", None, (55, 91), 110),
        ("accordion", "手风琴", "accordion, Egyptian style, sustained", "hz", None, (53, 93), 21),
        ("cellos", "大提琴组", "cello section, sustained", ("drone", "pad"), None, (36, 76), 42),
        ("tabla", "埃及塔布拉鼓", "tabla baladi (Egyptian goblet drum)", "dr", {60, 61}, None, 0),
        ("riq", "里克手鼓", "riq (Egyptian tambourine), jingles", ("dr", "cine"), {54, 82}, None, 0),
        ("frame", "低音框鼓", "large Egyptian frame drum (tar), deep hits", ("cine", "fx"), {35, 36}, None, 0),
        ("cymbal", "镲", "suspended cymbal swell", "fx", {49, 51, 52, 55, 57}, None, 0),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "06_maghreb": [  # Gnawa / Amazigh pentatonic: guembri groove, ghaita lead, qraqeb + handclaps. The energy steps up here.
        ("ghaita", "加伊塔双簧管", "ghaita (Moroccan double-reed shawm), loud and festive", "mel", None, (58, 89), 68),
        ("mandole", "曼多勒琴", "Algerian mandole (chaabi long-neck lute), plucked", "mel8", None, (43, 79), 105),
        ("guembri", "古姆布里琴", "guembri (Gnawa three-string bass lute), deep plucked groove", "guembri", None, (28, 60), 33),
        ("violin", "安达卢斯小提琴", "Moroccan Andalusian violin (played on the knee)", "het", None, (55, 100), 40),
        ("violins", "弦乐组", "violin section, legato", "hz", None, (55, 100), 48),
        ("cellos", "大提琴组", "cello section, sustained", "pad", None, (36, 76), 42),
        ("qraqeb", "铁响板", "qraqeb (Gnawa iron castanets)", "qr", {85}, None, 0),
        ("claps", "拍手", "group handclaps", "qr", {39}, None, 0),
        ("tbel", "大鼓", "tbel (large Gnawa barrel drum), deep hits", ("qr", "cine"), {35, 36}, None, 0),
        ("shaker", "沙锤", "shaker", "cine", {82}, None, 0),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "07_ocean": [  # Atlantic crossing: depth line → French horns (brass enters for the first time), harp arpeggios, vibraphone, ocean drum
        ("horns", "圆号组", "French horn section, distant and legato", "mel", None, (34, 77), 60),
        ("cellos", "大提琴组", "cello section, sustained", "cello", None, (36, 76), 42),
        ("harp", "竖琴", "concert harp arpeggios", "arp", None, (24, 103), 46),
        ("vibes", "颤音琴", "vibraphone, soft mallets, motor off", "vib", None, (53, 89), 11),
        ("crotales", "古钹", "crotales (antique cymbals), soft strikes", "ping", None, (72, 108), 14),
        ("oceandrum", "海浪鼓", "ocean drum (bead-filled frame drum) wave swells", "sea", None, None, 0),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "08_gulf_coast": [  # Gulf Coast blues: first full drum kit (energy steps up). Sustained pads (hz strings, pad drone) left out:
        # Suno's weakest parts (regions 5–6), and the organ + bass already carry the harmony.
        ("slide", "滑棒吉他", "resonator slide guitar (dobro), bottleneck blues", "mel", None, (40, 86), 25),
        ("tenorsax", "次中音萨克斯", "tenor saxophone, breathy blues", "mel8", None, (44, 75), 66),
        ("guitar", "原声吉他", "acoustic guitar, blues rhythm comping", "gtr", None, (40, 84), 25),
        ("organ", "哈蒙德风琴", "Hammond B3 organ, soft drawbars", "org", None, (36, 96), 16),
        ("bass", "电贝斯", "electric bass guitar, fingerstyle", "bass", None, (28, 60), 33),
        ("kick", "底鼓", "kick drum (bass drum of a drum kit)", ("dr", "cine"), {35, 36}, None, 0),
        ("snare", "军鼓", "snare drum, sticks", "dr", {38}, None, 0),
        ("hihat", "踩镲", "closed hi-hat", "dr", {42}, None, 0),
        ("tambourine", "铃鼓", "tambourine", "cine", {82}, None, 0),
        ("harmonica", "口琴", "blues harmonica", "het", None, (60, 96), 22),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "09_mexico": [  # norteño / mariachi: accordion lead with the third below on a mariachi violin, polka beat, trumpets on the
        # high line (the brightest region so far). Left out: hz strings + pad (sustained), shaker (same grid as kick + snare),
        # 3 tom hits. Glock/celesta motif is note-for-note region 5/7's → reuse that audio.
        ("accordion", "手风琴", "button accordion (norteño), right hand treble only", "mel", None, (53, 93), 21),
        ("violin", "墨西哥小提琴", "mariachi violin", "third", None, (55, 100), 40),
        ("bajosexto", "巴霍塞斯托", "bajo sexto (Mexican 12-string bass guitar), strummed", "bajo", None, (40, 76), 25),
        ("tololoche", "低音提琴", "tololoche (Mexican upright double bass), slapped", "bass", None, (28, 60), 32),
        ("kick", "底鼓", "kick drum (bass drum of a drum kit)", ("dr", "cine"), {35, 36}, None, 0),
        ("snare", "军鼓", "snare drum, sticks", "dr", {38}, None, 0),
        ("trumpets", "小号组", "mariachi trumpet section, two trumpets", "het", None, (54, 86), 56),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "10_ocean": [  # Pacific crossing, the way home: it has to build, not rest. Depth line on a low wordless choir (new colour,
        # first voices of the piece) + cellos; koto arpeggios (Japan's southern islands, and a first hint of East Asia); marimba;
        # tubular bells; ocean drum; one big drum + cymbal hit before the islands (re-cut from region 1's dagu / cymbals takes).
        ("choir", "男声合唱", "wordless male choir, deep bass voices humming 'ooh'", "mel", None, (36, 64), 52),
        ("cellos", "大提琴组", "cello section, sustained", "cello", None, (36, 76), 42),
        ("koto", "日本筝", "Japanese koto, plucked arpeggios", ("arp", "island"), None, (48, 91), 107),
        ("marimba", "马林巴", "concert marimba, soft mallets", "vib", None, (45, 96), 12),
        ("bells", "管钟", "orchestral tubular bells (chimes)", "ping", None, (60, 88), 14),  # wide range: moving G5 alone would flip the contour
        ("oceandrum", "海浪鼓", "ocean drum (bead-filled frame drum) wave swells", "sea", None, None, 0),
        ("dagu", "大鼓", "Chinese big drum (dagu)", "fx", {35}, None, 0),
        ("cymbals", "大钹", "Chinese cymbals (bo), one crash", "fx", {52}, None, 0),
        ("glock", "钟琴", "glockenspiel", "motif", None, (72, 108), 9),
        ("celesta", "钢片琴", "celesta", "motif2", None, (60, 108), 8),
    ],
    "11_east_asia_coda": [  # back to China: region 1's instruments return together for the last bars (guzheng lead,
        # dizi, pipa, erhu, cellos, dagu). Sustained pad and shaker left out.
        ("guzheng", "古筝", "guzheng (Chinese zither)", "mel", None, (38, 86), 107),
        ("dizi", "笛子", "dizi (Chinese bamboo flute)", "fl", None, (69, 100), 73),
        ("pipa", "琵琶", "pipa (Chinese lute), plucked", "comp", None, (45, 86), 105),
        ("erhu", "二胡", "erhu (Chinese two-string fiddle)", "het", None, (62, 93), 110),
        ("cellos", "大提琴组", "cello section", "bass", None, (36, 76), 42),
        ("dagu", "大鼓", "Chinese big drum (dagu)", "cine", {35}, None, 0),
    ],
}
if region not in PARTS:
    sys.exit(f"PARTS 表里没有「{region}」。现在有：{'、'.join(PARTS)}。换了线要照这条线的地区重写 PARTS，键就是 suno/midi/regions/ 里的文件名。")
src = pm.PrettyMIDI(str(O / f"suno/midi/regions/{region}.mid"))
D = O / f"suno/parts/{region}"; D.mkdir(parents=True, exist_ok=True)
for f in D.glob("*.mid"): f.unlink()

bpm = 96
tracks = {}  # a name can appear on several tracks (Persian quarter-tone groups live on their own channel); merge them
for i in src.instruments: tracks.setdefault(i.name, []).append(i)
rows = []
for n_, (pid, zh, en, srcname, drums, rng, prog) in enumerate(PARTS[region], 1):
    names = srcname if isinstance(srcname, tuple) else (srcname,)
    notes = [n for nm in names if nm in tracks for t in tracks[nm] for n in t.notes if drums is None or n.pitch in drums]
    if not notes: continue
    moved = 0; out = []; seen = set()
    for n in sorted(notes, key=lambda n: (n.start, n.pitch, -n.end)):
        p = n.pitch
        if rng:
            while p < rng[0]: p += 12
            while p > rng[1]: p -= 12
            moved += p != n.pitch
        if (p, round(n.start, 3)) in seen: continue  # merged sources (e.g. drone + pad) can double a note: keep the longest once
        seen.add((p, round(n.start, 3)))
        out.append(pm.Note(n.velocity, p, n.start, n.end))
    m = pm.PrettyMIDI(initial_tempo=bpm)
    ins = pm.Instrument(program=prog, is_drum=drums is not None, name=pid); ins.notes = out; m.instruments.append(ins)
    fn = f"{n_:02d}_{pid}.mid"; m.write(str(D / fn))
    t0, t1 = min(n.start for n in out), max(n.end for n in out)
    ps = [n.pitch for n in out]
    rows.append(dict(file=fn, id=pid, zh=zh, en=en, source=",".join(names), notes=len(out), t0=round(t0, 3), t1=round(t1, 3),
                     lo=min(ps), hi=max(ps), octave_moved=moved, drum=drums is not None))

MF = O / "suno/upload/manifest.json"  # left over from the whole-band uploads; a new line has none
MAN = {f"{m['i']:02d}_{m['region']}": m for m in json.load(open(MF))} if MF.exists() else {}
R0, R1 = MAN[region]["core"] if region in MAN else (  # region core, seconds (no upload entry, e.g. the coda: use its MIDI span,
    min(n.start for i in src.instruments for n in i.notes), max(n.end for i in src.instruments for n in i.notes))
def mmss(t): return f"{int(t // 60)}:{t % 60:04.1f}"
for r in rows:
    r["prompt"] = (f"Solo {r['en']} only, no other instruments, no vocals. Play exactly the notes and timing of the MIDI clip "
                   f"'{r['file'][:-4]}' from {mmss(r['t0'])} to {mmss(r['t1'])} (96 bpm, 4/4); silence elsewhere. "
                   f"Natural acoustic performance, close dry recording, no reverb tail beyond the clip.")
json.dump(dict(region=region, core_s=[R0, R1], bpm=bpm, parts=rows), open(D / "parts.json", "w"), ensure_ascii=False, indent=1)
with open(D / "parts.md", "w") as f:
    f.write(f"# {region} · 一轨一乐器（{mmss(R0)}–{mmss(R1)}，96 BPM）\n\n")
    f.write("| # | 乐器 | 来源声部 | 音符 | 发声时段 | 音域 | 移八度 |\n|---|---|---|---|---|---|---|\n")
    for r in rows:
        rg = "鼓" if r["drum"] else f"{pm.note_number_to_name(r['lo'])}–{pm.note_number_to_name(r['hi'])}"
        f.write(f"| {r['file'][:2]} | {r['zh']} {r['id']} | {r['source']} | {r['notes']} | {mmss(r['t0'])}–{mmss(r['t1'])} | {rg} | {r['octave_moved']} |\n")
    f.write("\n## Suno prompts\n\n")
    for r in rows: f.write(f"- **{r['file'][:-4]}**: {r['prompt']}\n")
for r in rows: print(f"{r['file']:16s} {r['zh']:5s} notes={r['notes']:4d} {mmss(r['t0'])}–{mmss(r['t1'])} moved={r['octave_moved']}")

# Zero-start copies (found live 2026-11-27): Suno starts the generated audio at 1.25 × the first note's time
# (seconds read at 120 BPM on a 96 BPM project), dropping every note before that. So each part is also written with its
# first note moved to 0:00 (shift = whole sixteenths, so the 16th grid is kept); the audio is shifted back by shift_s when mixing.
Z = D / "zero"; Z.mkdir(exist_ok=True)
for f in Z.glob("*.mid"): f.unlink()
SIX = 60 / bpm / 4
for r in rows:
    m = pm.PrettyMIDI(str(D / r["file"])); ins = m.instruments[0]
    sh = round(min(n.start for n in ins.notes) / SIX) * SIX
    for n in ins.notes: n.start -= sh; n.end -= sh
    r["shift_s"] = round(sh, 4); r["zero_file"] = r["file"][:-4] + "z.mid"
    m.write(str(Z / r["zero_file"]))
    rng = "" if r["drum"] else (f" Sounding pitch exactly as written, {pm.note_number_to_name(r['lo'])} to {pm.note_number_to_name(r['hi'])}"
                                f" (MIDI {r['lo']}–{r['hi']}); do not transpose by octaves.")
    r["zero_prompt"] = (f"Solo {r['en']} only, no other instruments, no vocals. Play exactly the notes and timing of the MIDI clip "
                        f"'{r['zero_file'][:-4]}', from its very first note at 0:00.0 to {mmss(r['t1'] - sh)} (96 bpm, 4/4).{rng} "
                        f"Start sounding on the first note, no intro. Natural acoustic performance, close dry recording.")
json.dump(dict(region=region, core_s=[R0, R1], bpm=bpm, parts=rows), open(D / "parts.json", "w"), ensure_ascii=False, indent=1)
with open(D / "parts.md", "a") as f:
    f.write("\n## Zero-start copies (zero/*.mid; mix shifts the audio back by shift_s)\n\n")
    for r in rows: f.write(f"- **{r['zero_file'][:-4]}** (shift {r['shift_s']} s): {r['zero_prompt']}\n")
