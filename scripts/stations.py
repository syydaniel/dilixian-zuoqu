"""Stations the 北纬30° route needs that 曲风环游 does not have yet.

Same contract as ~/.claude/skills/qufeng-huanyou/scripts/world.py: a station takes a tune-like T
(T.mel(smap), T.nb, T.notes, T.key) and returns an arr.Song whose 'mel' track is the melody.
Melody pitches come in already quantised to the major pentatonic; each station only moves notes
with its smap, so the contour stays the data's.
"""
import sys
from pathlib import Path

from common import QUFENG as SKILL  # 曲风环游的 scripts 目录
sys.path.insert(0, str(SKILL))
import arr  # noqa: E402
import world  # noqa: E402
from arr import Song, chord, near, voicing, TONIC  # noqa: E402
from world import harmonize, step, hb, name  # noqa: E402

# Dastgah-e Shur flavour: 2 is koron (a quarter tone flat), 3 and 6 flat.
SHUR = {2: 1.5, 4: 3, 9: 8}


def persia(T, bpm=96):
    """伊朗高原：设拉子/肖尔调式（2 降四分之一音，3、6 降半音）。桑图尔琴主奏、长音用轮奏，卡曼恰拉长音，奈伊笛补空，通巴克鼓。"""
    s = Song(name(T, "persia"), bpm); mel = T.mel(SHUR)
    s.track("mel", 15, vol=118); s.track("kam", 110, vol=80); s.track("ney", 77, vol=66)
    s.track("drone", 42, vol=72); s.track("tom", 0, drum=True, vol=100)
    for b, d, p in mel:
        if d >= 1:
            n = max(2, int(d * 6))
            for k in range(n): s.add("mel", b + k * d / n, d / n * .9, p, 100 if k == 0 else 78 - (k % 2) * 6)
        else:
            s.add("mel", b, d * .95, p, 100)
        if d >= 1.5: s.add("kam", b + .25, d * .9, p, 74)
    for n in range(T.nb):
        b = n * 4
        s.add("drone", b, 3.9, TONIC - 24, 68); s.add("drone", b, 3.9, TONIC - 17, 54)
        for off, note, v in ((0, 64, 100), (.75, 62, 70), (1.5, 62, 76), (2, 64, 92), (2.75, 62, 70), (3.25, 63, 66), (3.5, 62, 74)):
            s.add("tom", b + off, .2, note, v)
        if n % 4 == 3: [s.add("ney", b + 2 + k * .5, .48, TONIC + 12 + x, 58) for k, x in enumerate((8, 7, 3, 1.5))]
    s.meta = dict(cn="伊朗高原", scale=[0, 1.5, 3, 7, 8], smap=SHUR)
    return s


# Maqam Rast flavour: 3 is half-flat.
RAST = {4: 3.5}


def rast(T, bpm=96):
    """尼罗河—利比亚：拉斯特调式（3 降四分之一音）。卡农琴主奏、长音拨两下，乌德琴低八度齐奏，弦乐齐奏，奈伊笛，达布卡马克苏姆节奏，持续低音。"""
    s = Song(name(T, "rast"), bpm); mel = T.mel(RAST)
    s.track("mel", 46, vol=116); s.track("oud", 24, vol=100); s.track("str", 48, vol=84)
    s.track("ney", 77, vol=62); s.track("drone", 42, vol=70); s.track("dr", 0, drum=True, vol=108)
    for b, d, p in mel:
        s.add("mel", b, d * .95, p, 100)
        if d >= 1: s.add("mel", b + .5, max(.2, d - .55), p, 76)
        s.add("oud", b, d * .9, p - 12, 84)
        s.add("str", b, d * .95, p + 12, 66)
    for n in range(T.nb):
        b = n * 4
        s.add("drone", b, 3.9, TONIC - 24, 66); s.add("drone", b, 3.9, TONIC - 17, 52)
        for off, note, v in ((0, 61, 110), (.5, 60, 88), (1.5, 60, 86), (2, 61, 100), (3, 60, 92), (3.5, 54, 64), (1, 54, 48), (2.5, 54, 48)):
            s.add("dr", b + off, .2, note, v)
        if n % 4 == 1: [s.add("ney", b + 2.5 + k * .25, .24, TONIC + 12 + x, 58) for k, x in enumerate((9, 7, 5, 3.5, 2, 0))]
    s.meta = dict(cn="尼罗河—利比亚", scale=[0, 2, 3.5, 7, 9], smap=RAST)
    return s


# Gnawa pentatonic: 1 b3 4 5 b7 (the same five notes as the blues scale the route reaches next).
GNAWA = {2: 3, 4: 5, 9: 10}


def gnawa(T, bpm=96):
    """马格里布：格纳瓦五声（1 ♭3 4 5 ♭7）。三连音摇摆，金贝里低音反复音型，铁响板 qraqeb 一直碎响，拍手在反拍，旋律用拨弦琴。"""
    s = Song(name(T, "gnawa"), bpm, swing=2 / 3); mel = T.mel(GNAWA)
    s.track("mel", 105, vol=118); s.track("mel8", 32, vol=84); s.track("guembri", 33, vol=112)
    s.track("qr", 0, drum=True, vol=96)
    for b, d, p in mel:
        s.add("mel", b, d * .9, p, 104); s.add("mel8", b, d * .85, p - 12, 80)
    riff = [(0, 0), (.5, 0), (1, -2), (1.5, 0), (2, 0), (2.5, 3), (3, 5), (3.5, 3)]
    for n in range(T.nb):
        b = n * 4
        for off, x in riff: s.add("guembri", b + off, .42, TONIC - 24 + x, 100 if off % 1 == 0 else 82)
        for k in range(8): s.add("qr", b + k * .5, .1, 85, 92 if k % 2 == 0 else 70)
        for off in (.5, 1.5, 2.5, 3.5): s.add("qr", b + off, .1, 39, 64)
        s.add("qr", b, .2, 36, 74)
    s.meta = dict(cn="马格里布", scale=[0, 3, 5, 7, 10], smap=GNAWA)
    return s


def norteno(T, bpm=96):
    """墨西哥北部（奇瓦瓦）：诺特尼奥。手风琴主奏并在下方加三度，低音吉他和贝斯"嘣—嚓"波尔卡律动，军鼓打反拍。音阶不挪（大调五声）。"""
    s = Song(name(T, "norteno"), bpm); mel = T.mel(); sc = [0, 2, 4, 5, 7, 9, 11]
    ch = harmonize(T, mel, ["C", "F", "G7"], None)
    s.track("mel", 21, vol=124); s.track("third", 21, vol=80); s.track("bajo", 25, vol=88); s.track("bass", 33, vol=104)
    s.track("dr", 0, drum=True, vol=86)
    for b, d, p in mel:
        s.add("mel", b, d * .92, p, 108)
        s.add("third", b, d * .92, step(step(p, sc, -1), sc, -1), 84)
    for i, b in hb(T):
        r, iv = chord(ch[i]); v = voicing(ch[i], 57, n=3)
        s.add("bass", b, .8, near(r, 40), 100); s.add("bass", b + 1, .8, near((r + 7) % 12, 40), 90)
        for off in (.5, 1.5): [s.add("bajo", b + off, .3, p, 76) for p in v]; s.add("dr", b + off, .1, 38, 76)
        s.add("dr", b, .2, 36, 80); s.add("dr", b + 1, .2, 36, 70)
    s.meta = dict(cn="墨西哥北部", scale=[0, 2, 4, 7, 9], smap={}, chords=ch)
    return s


def ocean(T, bpm=96):
    """海洋过门：水深就是旋律（越深越低），用暖铺底和大提琴拉长音，海浪声效，每小节一声"声呐"（当前水深音高八度×3）。岛屿事件用筝弹一下。"""
    s = Song(name(T, "ocean"), bpm); mel = T.mel()
    s.track("mel", 89, vol=104); s.track("cello", 42, vol=74); s.track("sea", 122, vol=86)
    s.track("ping", 8, vol=52); s.track("island", 107, vol=118)
    for b, d, p in mel:
        s.add("mel", b, d * .98, p, 92); s.add("cello", b, d * .95, p + 12, 70)
    cur = None; it = iter(sorted(mel))
    nxt = next(it, None)
    for n in range(T.nb):
        b = n * 4
        while nxt is not None and nxt[0] <= b + 1e-6: cur = nxt; nxt = next(it, None)
        s.add("sea", b, 4, 60, 70 + (n % 2) * 8)
        if cur is not None: s.add("ping", b, 1.5, cur[2] + 36, 56)
    for b, p in getattr(T, "islands", []):
        s.add("island", b, 1.5, p, 112); s.add("island", b + .5, 1.0, p + 12, 80)
    rough = getattr(T, "rough", None)
    if rough is not None:  # v1: harp arpeggio on the depth note; denser over rough seafloor (ridges, trenches)
        s.track("arp", 46, vol=78); s.track("vib", 11, vol=60)
        for b, d, p in mel:
            r = rough.get(round(b, 3), 0.0)
            per = 1 if r < 150 else 2 if r < 600 else 4
            shape = [12, 19, 24, 28, 31, 28, 24, 19]
            for k in range(int(d * per)):
                s.add("arp", b + k / per, 1 / per * 1.6, p + shape[k % len(shape)], 60 + (8 if k % per == 0 else 0))
            s.add("vib", b, d * .9, p + 24, 50)
    s.meta = dict(cn="海洋", scale=[0, 2, 4, 7, 9], smap={})
    return s


def intro(T, bpm=96):
    """序（30°N 实例是东海）：海浪声、海平面音（G3）长音铺底，钟琴把动机（航线最初几个音）放两遍，第二遍加竖琴。"""
    s = Song(name(T, "intro"), bpm)
    s.track("sea", 122, vol=90); s.track("pad", 89, vol=80); s.track("glock", 9, vol=84); s.track("harp", 46, vol=70)
    s.track("mel", 89, vol=1)  # empty melody track so the renderer's melody stem exists
    motif = getattr(T, "motif", None) or [0, 2, 4, 7]  # v0 没有动机层时用最简单的四个音
    for n in range(T.nb):
        b = n * 4
        s.add("sea", b, 4, 60, 76)
        s.add("pad", b, 4, TONIC - 5, 56); s.add("pad", b, 4, TONIC - 17, 50); s.add("pad", b, 4, TONIC + 2, 40)
    for rep, b0 in enumerate((5, 9)):  # local bar 0 is the (silent) pad bar
        for k, x in enumerate(motif):
            s.add("glock", b0 + k * .5, .6, TONIC + x + 12, 80 - k * 4)
            if rep: s.add("harp", b0 + k * .5, 1.2, TONIC + x, 66)
    s.meta = dict(cn="序", scale=[0, 2, 4, 7, 9], smap={})
    return s


STATIONS = dict(world.STATIONS)  # 曲风环游的九个站：china japan indonesia india mideast russia spain ireland blues
STATIONS.update(china=world.china, india=world.india, mideast=world.mideast, blues=world.blues, japan=world.japan,
                persia=persia, rast=rast, gnawa=gnawa, norteno=norteno, ocean=ocean, intro=intro)
