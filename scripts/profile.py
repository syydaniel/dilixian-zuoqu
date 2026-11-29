"""把一条纬线做成 0.01° 一格的剖面，按行进方向排好（从 line.yaml 的 start_lon 出发）。

在项目目录里运行：python profile.py
产物（data/derived/）：
  profile.csv   one row per 0.01° of longitude, in route order
  segments.csv  contiguous runs of the same country / ocean
  profile.png   the whole loop, labelled
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

from common import DER, RAW, LAT, START_LON, DIRECTION, BAND_DEG, NAME
STEP = 0.01
KM_PER_DEG = 111.32 * np.cos(np.radians(LAT))

# Natural Earth gives short Chinese names for most countries; fill the ones we need explicitly.
ZH = {"China": "中国", "Nepal": "尼泊尔", "India": "印度", "Pakistan": "巴基斯坦", "Afghanistan": "阿富汗",
      "Iran": "伊朗", "Iraq": "伊拉克", "Kuwait": "科威特", "Saudi Arabia": "沙特阿拉伯", "Jordan": "约旦",
      "Israel": "以色列", "Egypt": "埃及", "Libya": "利比亚", "Algeria": "阿尔及利亚", "Morocco": "摩洛哥",
      "Western Sahara": "西撒哈拉", "United States of America": "美国", "Mexico": "墨西哥", "Japan": "日本",
      "Bhutan": "不丹", "Tunisia": "突尼斯", "Palestine": "巴勒斯坦"}


def load():
    cop = np.load(DER / "line.npz")
    ter = np.load(DER / "terrarium_line.npz")
    band = np.load(DER / "band.npz")
    return cop["lon"], cop["elev"], ter["lon"], ter["elev"], band["lon"], band["elev"]


def main():
    clon, celev, tlon, telev, blon, belev = load()
    n = int(round(360 / STEP))
    lon = -180 + np.arange(n) * STEP  # left edge of each 0.01° cell
    per = int(round(STEP * 1200))  # 12 GLO-90 samples per cell
    blk = celev[: n * per].reshape(n, per)
    with np.errstate(all="ignore"):
        cop_mean = np.nanmean(blk, 1)
        cop_max = np.nanmax(blk, 1)
        cop_min = np.nanmin(blk, 1)
        cop_std = np.nanstd(blk, 1)
    ter = np.interp(lon + STEP / 2, tlon, telev, period=360)
    # band: mean and max over LAT ± BAND_DEG at 30" columns, then averaged into 0.01° cells
    with np.errstate(all="ignore"):
        bmean_col = np.nanmean(belev, 0)
        bmax_col = np.nanmax(belev, 0)
    bmean = np.interp(lon + STEP / 2, blon, np.nan_to_num(bmean_col, nan=-1e4), period=360)
    bmax = np.interp(lon + STEP / 2, blon, np.nan_to_num(bmax_col, nan=-1e4), period=360)
    bmean[bmean < -9000] = np.nan
    bmax[bmax < -9000] = np.nan

    g = gpd.read_file(f"zip://{RAW / 'ne_10m_admin_0_countries_chn.zip'}")[["ADMIN", "NAME_ZH", "geometry"]]
    pts = gpd.GeoDataFrame(geometry=[Point(x + STEP / 2, LAT) for x in lon], crs=g.crs)
    j = gpd.sjoin(pts, g, how="left", predicate="within")
    j = j[~j.index.duplicated()]
    country = j["ADMIN"].fillna("").to_numpy()
    def fix(t):  # Natural Earth 的 dbf 有时被按 latin-1 读进来，中文成了乱码
        try: return t.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError): return t
    NEZH = {a: fix(z) for a, z in zip(g.ADMIN, g.NAME_ZH.fillna(""))}  # Natural Earth 自带的中文名，ZH 表里没有的国家用它

    # Medium. Land = inside a Natural Earth country, or Copernicus has real non-zero ground there
    # (NE 10m coastlines are coarse, so small islands and coastal strips are rescued by the DEM).
    in_poly = country != ""
    dem_land = ~np.isnan(cop_mean) & (np.abs(cop_mean) > 0.5)
    land = in_poly | dem_land
    # points that are land by DEM only: give them the nearest country polygon
    for i in np.where(land & ~in_poly)[0]:
        p = pts.geometry.iloc[i]
        country[i] = g.loc[g.distance(p).idxmin(), "ADMIN"]
    elev = np.where(land, np.where(np.isnan(cop_mean), ter, cop_mean), np.minimum(ter, 0))
    src = np.where(land, np.where(np.isnan(cop_mean), "terrarium", "copernicus"), "terrarium")
    country = np.where(land, country, "ocean")

    df = pd.DataFrame(dict(lon=np.round(lon + STEP / 2, 4), lat=LAT, medium=np.where(land, "land", "ocean"),
                           country=country, country_zh=[ZH.get(c) or NEZH.get(c) or c if c != "ocean" else "海洋" for c in country],
                           elev=np.round(elev, 1), elev_max=np.round(np.where(land, cop_max, elev), 1),
                           elev_min=np.round(np.where(land, cop_min, elev), 1),
                           rough=np.round(np.where(land, cop_std, 0), 2), band_mean=np.round(bmean, 1),
                           band_max=np.round(bmax, 1), source=src))
    # route order: start at START_LON going west, wrap, come back
    k0 = int(round((START_LON + 180) / STEP))
    order = np.r_[np.arange(k0, -1, -1), np.arange(n - 1, k0, -1)] if DIRECTION == "west" else np.r_[np.arange(k0, n), np.arange(0, k0)]
    df = df.iloc[order].reset_index(drop=True)
    df["route_km"] = np.round(np.arange(len(df)) * STEP * KM_PER_DEG, 2)

    # tidy: runs shorter than 3 cells (~3 km) of a different country inside another are noise in the borders
    seg_id = (df[["medium", "country"]] != df[["medium", "country"]].shift()).any(axis=1).cumsum()
    df["seg"] = seg_id
    df.to_csv(DER / "profile.csv", index=False)

    segs = df.groupby("seg").agg(medium=("medium", "first"), country=("country", "first"),
                                 country_zh=("country_zh", "first"), lon_start=("lon", "first"),
                                 lon_end=("lon", "last"), cells=("lon", "size"), elev_max=("elev_max", "max"),
                                 elev_min=("elev_min", "min"), elev_mean=("elev", "mean"))
    segs["km"] = np.round(segs.cells * STEP * KM_PER_DEG, 1)
    segs.to_csv(DER / "segments.csv")
    big = segs[segs.km >= 20]
    print(big[["medium", "country_zh", "lon_start", "lon_end", "km", "elev_max", "elev_min"]].round(1).to_string())
    print("land km", round(segs[segs.medium == "land"].km.sum()), "ocean km", round(segs[segs.medium == "ocean"].km.sum()))
    i = df.elev.idxmax(); k = df.elev.idxmin()
    lm = df[df.medium == "land"]
    print("highest cell", df.loc[i, ["lon", "country", "elev", "elev_max"]].to_dict())
    print("lowest land", lm.loc[lm.elev.idxmin(), ["lon", "country", "elev"]].to_dict())
    print("deepest", df.loc[k, ["lon", "elev"]].to_dict())
    plot(df, big)


def plot(df, big):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "Arial Unicode MS"]
    fig, ax = plt.subplots(figsize=(26, 6), dpi=110)
    x = df.route_km / 1000
    ax.fill_between(x, df.elev.clip(lower=0), color="#7a6a4f", lw=0)
    ax.fill_between(x, df.elev.clip(upper=0), color="#2c5d8a", lw=0)
    ax.plot(x, df.band_max.where(df.medium == "land"), color="#c9a", lw=0.4, label=f"±{BAND_DEG:g}° 带内最高")
    for _, s in big.iterrows():
        if s.medium == "land" and s.km >= 60:
            xm = df.loc[df.seg == s.name, "route_km"].mean() / 1000
            ax.text(xm, 7200, s.country_zh, ha="center", fontsize=9, rotation=90 if s.km < 300 else 0)
    ax.set_xlim(0, x.max()); ax.set_ylim(-9500, 8000)
    ax.set_xlabel(f"沿 {NAME}（{LAT:.3f}°）{'向西' if DIRECTION == 'west' else '向东'}的路程（千公里），起点经度 {START_LON:g}°")
    ax.set_ylabel("海拔 / 水深（米）")
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(DER / "profile.png")


if __name__ == "__main__":
    main()
