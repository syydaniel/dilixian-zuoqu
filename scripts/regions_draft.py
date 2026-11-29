"""看剖面经过了哪些国家，按音乐传统给出 rules.yaml 里 regions.map 的草稿。在项目目录里运行：python regions_draft.py

只是草稿：分区按「同一种音阶和领奏乐器能不能讲通」来定，不按国界。请逐条看过再写进 rules.yaml。
没有现成站点的地区先挂最近的站，再决定要不要在 stations.py 里新写一个（照 persia / rast / gnawa / norteno 的写法）。
可用的站：china japan indonesia india mideast russia spain ireland blues（曲风环游）+ persia rast gnawa norteno ocean intro（本 skill）。
"""
import pandas as pd
from common import DER

# 国家（Natural Earth ADMIN）→ (地区键, 站, 中文地区名)。没列到的国家打印出来手动补。
GUESS = {
    "China": ("east_asia", "china", "东亚·中国"), "Taiwan": ("east_asia", "china", "东亚"), "Japan": ("japan", "japan", "日本"),
    "South Korea": ("east_asia", "china", "东亚"), "North Korea": ("east_asia", "china", "东亚"), "Mongolia": ("east_asia", "china", "东亚"),
    "Vietnam": ("southeast_asia", "indonesia", "东南亚"), "Laos": ("southeast_asia", "indonesia", "东南亚"), "Myanmar": ("southeast_asia", "indonesia", "东南亚"),
    "Thailand": ("southeast_asia", "indonesia", "东南亚"), "Cambodia": ("southeast_asia", "indonesia", "东南亚"), "Indonesia": ("southeast_asia", "indonesia", "东南亚"),
    "Malaysia": ("southeast_asia", "indonesia", "东南亚"), "Philippines": ("southeast_asia", "indonesia", "东南亚"),
    "India": ("south_asia", "india", "南亚"), "Nepal": ("south_asia", "india", "喜马拉雅—南亚"), "Bhutan": ("south_asia", "india", "喜马拉雅—南亚"),
    "Bangladesh": ("south_asia", "india", "南亚"), "Pakistan": ("south_asia", "india", "南亚"), "Sri Lanka": ("south_asia", "india", "南亚"),
    "Afghanistan": ("iran_plateau", "persia", "伊朗高原"), "Iran": ("iran_plateau", "persia", "伊朗高原"), "Tajikistan": ("iran_plateau", "persia", "伊朗高原"),
    "Iraq": ("west_asia", "mideast", "西亚"), "Kuwait": ("west_asia", "mideast", "西亚"), "Saudi Arabia": ("west_asia", "mideast", "西亚"),
    "Jordan": ("west_asia", "mideast", "西亚"), "Israel": ("west_asia", "mideast", "西亚"), "Palestine": ("west_asia", "mideast", "西亚"),
    "Syria": ("west_asia", "mideast", "西亚"), "Lebanon": ("west_asia", "mideast", "西亚"), "Turkey": ("west_asia", "mideast", "西亚"),
    "Oman": ("west_asia", "mideast", "西亚"), "United Arab Emirates": ("west_asia", "mideast", "西亚"), "Qatar": ("west_asia", "mideast", "西亚"),
    "Yemen": ("west_asia", "mideast", "西亚"), "Bahrain": ("west_asia", "mideast", "西亚"),
    "Egypt": ("nile", "rast", "尼罗河"), "Sudan": ("nile", "rast", "尼罗河"), "Libya": ("nile", "rast", "北非"),
    "Algeria": ("maghreb", "gnawa", "马格里布"), "Morocco": ("maghreb", "gnawa", "马格里布"), "Tunisia": ("maghreb", "gnawa", "马格里布"),
    "Western Sahara": ("maghreb", "gnawa", "马格里布"), "Mauritania": ("sahel", "gnawa", "萨赫勒"), "Mali": ("sahel", "gnawa", "萨赫勒"),
    "Niger": ("sahel", "gnawa", "萨赫勒"), "Chad": ("sahel", "gnawa", "萨赫勒"),
    "Spain": ("iberia", "spain", "伊比利亚"), "Portugal": ("iberia", "spain", "伊比利亚"), "Ireland": ("ireland", "ireland", "爱尔兰"),
    "United Kingdom": ("ireland", "ireland", "不列颠群岛"), "Russia": ("russia", "russia", "俄罗斯"), "Ukraine": ("russia", "russia", "东欧"),
    "United States of America": ("north_america", "blues", "北美"), "Mexico": ("mexico", "norteno", "墨西哥"), "Cuba": ("caribbean", "spain", "加勒比"),
    "Bahamas": ("caribbean", "spain", "加勒比"), "The Bahamas": ("caribbean", "spain", "加勒比"),
}

df = pd.read_csv(DER / "profile.csv")
segs = pd.read_csv(DER / "segments.csv")
land = segs[segs.medium == "land"]
order = list(dict.fromkeys(land.country))                   # 按行进顺序，去重
km = land.groupby("country").km.sum()
print("# 剖面依次经过的国家（陆地公里数）")
miss = []
lines = ["regions:", "  map:"]
styles = {}
for c in order:
    g = GUESS.get(c)
    print(f"#   {c:28s} {km[c]:8.0f} km  →  {g[0] + ' / ' + g[1] if g else '（没有猜测，请手动指定）'}")
    if g:
        lines.append(f"    {c}: {g[0]}")
        styles.setdefault(g[0], (g[1], g[2]))
    else:
        miss.append(c); lines.append(f"    {c}: TODO")
lines += ["  style:", "    intro: {station: intro, zh: 序, gain: 0.8}"]
for k, (st, zh) in styles.items():
    lines.append(f"    {k}: {{station: {st}, zh: {zh}, gain: 1.0}}")
lines.append("    ocean: {station: ocean, zh: 海洋, gain: 0.75}")
print("\n".join(lines))
if miss: print("\n# 需要手动补的国家：", ", ".join(miss))
