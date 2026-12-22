"""地理线作曲：各脚本共用的路径和线路配置。

一条线 = 一个项目目录，里面放 line.yaml（见 skill 根目录的 line.example.yaml）。
项目目录：环境变量 DLX_PROJ，或者从当前目录往上找 line.yaml。
  data/raw/       下载的原始数据（Natural Earth、Terrarium 瓦片、Copernicus 瓦片清单）
  data/derived/   剖面和中间数据（line.npz、band.npz、profile.csv、segments.csv）
  out/<版本>/      作曲产物（notes.json、MIDI、骨架音频、Suno 分轨和检查结果）
"""
import os, sys
from pathlib import Path
import yaml

SKILL = Path(__file__).resolve().parent.parent


def _proj():
    d = Path(os.environ.get("DLX_PROJ") or os.getcwd()).resolve()
    for x in [d, *d.parents]:
        if (x / "line.yaml").exists():
            return x
    sys.exit("找不到 line.yaml：请在一条线的项目目录里运行，或者设 DLX_PROJ=项目目录。模板见 " + str(SKILL / "line.example.yaml"))


PROJ = _proj()
LINE = yaml.safe_load(open(PROJ / "line.yaml"))
GRID = 120  # 纬度对齐到 1/120°（30″，约 0.9 km），这样 Copernicus 的行和 30″ 条带都落在整数格上
LAT = round(float(LINE["lat"]) * GRID) / GRID
START_LON = float(LINE.get("start_lon", 0.0))
DIRECTION = LINE.get("direction", "west")      # west：从起点往西走一圈；east：往东
BAND_DEG = float(LINE.get("band_deg", 0.5))    # 远山声部看线南北多宽（度）
NAME = LINE.get("name", f"{LAT:g}°")
RAW = PROJ / "data/raw"; DER = PROJ / "data/derived"; OUT = PROJ / "out"
for d in (RAW, DER, OUT):
    d.mkdir(parents=True, exist_ok=True)
_rules = PROJ / LINE.get("rules", "rules.yaml")
# 作曲版本：规则每改一版加一。以规则文件里的 version 为准，compose.py 就是按它建 out/<版本>/ 的
VER = str((yaml.safe_load(open(_rules)) if _rules.exists() else LINE).get("version", "v1"))
QUFENG = Path(os.environ.get("QUFENG_SCRIPTS", Path.home() / ".claude/skills/qufeng-huanyou/scripts"))
