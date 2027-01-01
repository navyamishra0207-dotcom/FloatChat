"""Load an "adjusted profiles" parquet table (one row per profile level) into argo.db.

Use it when the Argo server cannot be reached or is too slow for backfill.py. The table needs the columns
platform, cycle, time, latitude, longitude, position_qc, pressure, temperature, salinity, their *_qc (integers)
and temperature_mode / salinity_mode (D or A). The values are already adjusted, so they go into both the raw and
the _adj columns. Safe to run again: a profile that is already loaded is replaced.

    python import_parquet.py path/to/prof.parquet
"""
import json
import sys

import pandas as pd

import config

CHUNK = 200_000


def _qc(series):
    """Integer flags to the one-character strings the database uses; unknown (-1) stays empty."""
    return series.where(series >= 0).astype("Int64").astype(str).replace("<NA>", None)


def _clean(series):
    return series.astype(object).where(series.notna(), None)


def load(conn, path):
    df = pd.read_parquet(path)
    df = df[df["pressure"].notna()].copy()
    df["profile_id"] = df["platform"].astype(str) + "_" + df["cycle"].astype(str) + "_A"
    df = df.drop_duplicates(["profile_id", "level_index"], keep="first")
    df["time"] = df["time"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    first = df.groupby("profile_id", sort=False).first()
    profiles = [
        (pid, str(r.platform), int(r.cycle), "A", "D" if r.temperature_mode == "D" else "A", r.time,
         float(r.latitude), float(r.longitude), str(int(r.position_qc)), r.source_file, r.time)
        for pid, r in first.iterrows()
    ]
    with conn:
        ids = [(p[0],) for p in profiles]
        for table in ("anomalies", "levels", "profiles"):
            conn.executemany(f"DELETE FROM {table} WHERE profile_id=?", ids)
        conn.executemany("INSERT INTO profiles VALUES(?,?,?,?,?,?,?,?,?,?,?)", profiles)

    for start in range(0, len(df), CHUNK):
        part = df.iloc[start:start + CHUNK]
        cols = {
            "pres": _clean(part["pressure"]), "temp": _clean(part["temperature"]), "psal": _clean(part["salinity"]),
            "pres_qc": _qc(part["pressure_qc"]), "temp_qc": _qc(part["temperature_qc"]),
            "psal_qc": _qc(part["salinity_qc"]),
        }
        rows = list(zip(
            part["profile_id"], [0] * len(part), part["level_index"].astype(int),
            cols["pres"], cols["temp"], cols["psal"], cols["pres_qc"], cols["temp_qc"], cols["psal_qc"],
            cols["temp"], cols["psal"], cols["temp_qc"], cols["psal_qc"], cols["pres"], cols["pres_qc"]))
        with conn:
            conn.executemany("INSERT INTO levels VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    return len(profiles), len(df)


def record_coverage(conn):
    """Mark every area and year that now has profiles as fully loaded, so export.py and service.py use it."""
    out = {}
    for area, (lat0, lat1, lon0, lon1) in config.AREAS.items():
        for year, n in conn.execute(
                "SELECT substr(time,1,4), COUNT(*) FROM profiles WHERE latitude BETWEEN ? AND ? "
                "AND longitude BETWEEN ? AND ? GROUP BY 1", (lat0, lat1, lon0, lon1)):
            record = {"matched": n, "done": n, "failed": 0, "source": "parquet"}
            with conn:
                conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (f"backfill:{area}:{year}", json.dumps(record)))
            out[f"{area}:{year}"] = n
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    conn = config.connect()
    print("profiles, levels:", load(conn, sys.argv[1]))
    print(record_coverage(conn))
    conn.close()
