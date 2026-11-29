"""取一条纬线的真实海拔。在项目目录里运行：python fetch_dem.py [ne] [ter] [cop]

  ne   Natural Earth 10m 国家边界（中国视角版，公有领域），只用来判断某个点在陆地还是海上、属于哪个音乐地区
  ter  AWS Terrarium 瓦片（z9）里这条纬线那一行，含海底地形
  cop  Copernicus GLO-90 高程（欧空局，90 米），只按 HTTP 范围读需要的几行，不下载整块瓦片：
       data/derived/line.npz   纬线上每 3″（1/1200°）一个点：lon, elev（NaN = 那里没有瓦片，通常是海）
       data/derived/band.npz   纬线南北 ±band_deg 的 30″ 网格平均值：lat, lon, elev（远山声部用）

纬度会对齐到 1/120°（common.GRID）。高纬度的 GLO-90 瓦片更窄（50° 以上），读的时候统一重采样到每度 1200 个点。
"""
import math, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, requests, rasterio
from rasterio.enums import Resampling
from rasterio.windows import Window
from PIL import Image
from common import RAW, DER, LAT, BAND_DEG

os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                  GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", VSI_CACHE="TRUE")
COP = "https://copernicus-dem-90m.s3.amazonaws.com"
N = 1200          # 每度 1200 个点（GLO-90 在 50° 以内的原生分辨率）
B = 120           # 条带每度 120 格（30″）


def tile_name(k, lon):
    """k = 瓦片下边的纬度（整数）。瓦片 k 覆盖纬度 (k, k+1]，第 0 行就是 k+1。"""
    ns = "N" if k >= 0 else "S"
    ew = "E" if lon >= 0 else "W"
    return f"Copernicus_DSM_COG_30_{ns}{abs(k):02d}_00_{ew}{abs(lon):03d}_00_DEM"


def natural_earth():
    p = RAW / "ne_10m_admin_0_countries_chn.zip"
    if not p.exists():
        r = requests.get("https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries_chn.zip", timeout=120)
        r.raise_for_status(); p.write_bytes(r.content)
    print("natural earth", p.stat().st_size)


def copernicus():
    have = set(requests.get(f"{COP}/tileList.txt", timeout=60).text.split())
    k_line = math.ceil(LAT - 1e-9) - 1                         # 纬线所在的瓦片（纬线正好在整数度上时，取它下面那块的第 0 行）
    r_line = round((k_line + 1 - LAT) * N)
    top, bot = LAT + BAND_DEG, LAT - BAND_DEG
    ks = range(math.floor(bot), math.ceil(top))                # 条带跨过的瓦片
    nb = round((top - bot) * B)
    jobs = [(lo, k) for lo in range(-180, 180) for k in sorted(set(ks) | {k_line}) if tile_name(k, lo) in have]
    (RAW / "copernicus_tiles.txt").write_text("\n".join(f"{COP}/{tile_name(k, lo)}/{tile_name(k, lo)}.tif" for lo, k in jobs) + "\n")

    def read(job):
        lo, k = job
        name = tile_name(k, lo); line = None
        with rasterio.open(f"/vsicurl/{COP}/{name}/{name}.tif") as d:
            sy = d.height / N                                  # 行一般是每度 1200；列在高纬度会少
            if k == k_line:
                line = d.read(1, window=Window(0, round(r_line * sy), d.width, 1), out_shape=(1, N),
                              resampling=Resampling.bilinear)[0].astype(np.float32)
            a, b = max(k, bot), min(k + 1, top)                # 这块瓦片在条带里的那一段
            band = None
            if b > a:
                r0, r1 = round((k + 1 - b) * N), round((k + 1 - a) * N)
                rows = round((b - a) * B)
                band = (round((top - b) * B), d.read(1, window=Window(0, round(r0 * sy), d.width, round((r1 - r0) * sy)),
                                                     out_shape=(rows, B), resampling=Resampling.average).astype(np.float32))
        return lo, line, band

    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(read, jobs))
    print("copernicus tiles read:", len(res))
    full_line = np.full(360 * N, np.nan, np.float32)
    full_band = np.full((nb, 360 * B), np.nan, np.float32)
    for lo, line, band in res:
        i = lo + 180
        if line is not None: full_line[i * N:(i + 1) * N] = line
        if band is not None:
            off, arr = band; full_band[off:off + arr.shape[0], i * B:(i + 1) * B] = arr
    full_line[full_line < -1000] = np.nan                      # 无数据值
    full_band[full_band < -1000] = np.nan
    np.savez_compressed(DER / "line.npz", lon=-180 + np.arange(360 * N) / N, elev=full_line, lat=LAT)
    np.savez_compressed(DER / "band.npz", lat=top - (np.arange(nb) + .5) / B, lon=-180 + (np.arange(360 * B) + .5) / B, elev=full_band)
    print(f"line {LAT:.4f}°: land points {np.isfinite(full_line).sum()}, max {np.nanmax(full_line):.0f} m")


def terrarium(z=9):
    n = 2 ** z
    ypix = (1 - math.log(math.tan(math.radians(LAT)) + 1 / math.cos(math.radians(LAT))) / math.pi) / 2 * n * 256
    ty, py = int(ypix // 256), int(ypix % 256)
    d = RAW / f"terrarium_z{z}_y{ty}"; d.mkdir(exist_ok=True)

    def get(x):
        p = d / f"{x}.png"
        if not p.exists():
            r = requests.get(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{ty}.png", timeout=60)
            r.raise_for_status(); p.write_bytes(r.content)
        a = np.asarray(Image.open(p).convert("RGB"), dtype=np.float64)[py]
        return a[:, 0] * 256 + a[:, 1] + a[:, 2] / 256 - 32768

    with ThreadPoolExecutor(16) as ex:
        elev = np.concatenate(list(ex.map(get, range(n)))).astype(np.float32)
    (d / "README.txt").write_text(f"terrarium z{z}, tile row y={ty}, pixel row {py} (lat {LAT})\n"
                                  "source: https://registry.opendata.aws/terrain-tiles/ ; attribution: "
                                  "https://github.com/tilezen/joerd/blob/master/docs/attribution.md\n")
    np.savez_compressed(DER / "terrarium_line.npz", lon=-180 + (np.arange(n * 256) + .5) / (n * 256) * 360, elev=elev)
    print("terrarium px", elev.size, "min", elev.min(), "max", elev.max())


if __name__ == "__main__":
    what = sys.argv[1:] or ["ne", "ter", "cop"]
    if "ne" in what: natural_earth()
    if "ter" in what: terrarium()
    if "cop" in what: copernicus()
