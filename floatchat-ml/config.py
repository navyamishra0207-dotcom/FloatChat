import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("ARGO_DATA_DIR", ROOT / "data"))
DB_PATH = DATA_DIR / "argo.db"
WEB_PAGE = ROOT / "index.html"

BASE_URL = "https://data-argo.ifremer.fr"
INDEX_NAME = "ar_index_this_week_prof.txt"
MAX_FILES = int(os.environ.get("ARGO_MAX_FILES", "200"))
POLL_SECONDS = int(os.environ.get("ARGO_POLL_SECONDS", "3600"))
HTTP_TIMEOUT = 60

HOST = os.environ.get("ARGO_HOST", "127.0.0.1")
PORT = int(os.environ.get("ARGO_PORT", "8000"))
REFRESH_SECONDS = 30

REGION_DEG = 10
DEPTH_EDGES = (0, 10, 25, 50, 100, 200, 300, 500, 750, 1000, 1500, 2000, 12000)
MIN_GROUP = 30
MIN_PLATFORMS = 5
Z_THRESHOLD = 5.0
MIN_MAD = {"temp": 0.1, "psal": 0.02}
QC_BAD = ("3", "4")

SCHEMA = """
CREATE TABLE IF NOT EXISTS files(
  file TEXT PRIMARY KEY, date_update TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profiles(
  profile_id TEXT PRIMARY KEY, platform TEXT NOT NULL, cycle INTEGER NOT NULL,
  direction TEXT NOT NULL, data_mode TEXT NOT NULL, time TEXT,
  latitude REAL, longitude REAL, position_qc TEXT,
  source_file TEXT NOT NULL, date_update TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS levels(
  profile_id TEXT NOT NULL, prof INTEGER NOT NULL, level INTEGER NOT NULL,
  pres REAL NOT NULL, temp REAL, psal REAL,
  pres_qc TEXT, temp_qc TEXT, psal_qc TEXT,
  temp_adj REAL, psal_adj REAL, temp_adj_qc TEXT, psal_adj_qc TEXT,
  pres_adj REAL, pres_adj_qc TEXT,
  PRIMARY KEY(profile_id, prof, level));
CREATE TABLE IF NOT EXISTS rejects(
  source_file TEXT NOT NULL, prof INTEGER NOT NULL, level INTEGER NOT NULL, reason TEXT NOT NULL,
  PRIMARY KEY(source_file, prof, level));
CREATE TABLE IF NOT EXISTS anomalies(
  profile_id TEXT NOT NULL, prof INTEGER NOT NULL, level INTEGER NOT NULL, variable TEXT NOT NULL,
  score REAL NOT NULL, PRIMARY KEY(profile_id, prof, level, variable));
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def connect(path=None):
    path = Path(path or DB_PATH)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn

GLOBAL_INDEX = "ar_index_global_prof.txt.gz"
# name: (lat_min, lat_max, lon_min, lon_max). Rectangles, not true coastlines.
AREAS = {
    "arabian_sea": (5.0, 25.0, 50.0, 78.0),
    "bay_of_bengal": (5.0, 23.0, 80.0, 95.0),
}
