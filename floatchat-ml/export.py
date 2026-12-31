"""Write the small JSON files the web app serves.

Anomalies and data status come from the functions in service.py. Monthly statistics are computed in one pass
per area, year and variable with the same rules as service.query_stats (one quality-controlled value per
profile, nearest to the depth, delayed and adjusted modes use the _adj columns). test_export.py checks that
the two agree. Calling query_stats once per month and depth scans the whole database every time, which does
not scale to several years.

Usage: python export.py [output_dir]   (default: ../web/data)
"""
import json
import statistics
import sys
from pathlib import Path

import config
import service

DEPTHS = (0, 10, 25, 50, 75, 100, 150, 200, 300, 500, 750, 1000)  # dbar
VARIABLES = tuple(service.VARIABLES)
DETECTORS = ("rule", "forest")
TOP = 20
MIN_COVERAGE = 0.92  # same threshold as service._area_and_range
MAX_BYTES = 5_000_000
DEFAULT_OUT = config.ROOT.parent / "web" / "data"
STATS = {"mean": statistics.fmean, "min": min, "max": max, "median": statistics.median}


def loaded_years():
    """Sorted (area, year) pairs loaded well enough for service.py to answer."""
    conn = config.connect()
    try:
        rows = conn.execute("SELECT key, value FROM meta WHERE key LIKE 'backfill:%'").fetchall()
    finally:
        conn.close()
    pairs = []
    for key, value in rows:
        _, area, year = key.split(":")
        record = json.loads(value)
        if area in config.AREAS and record["matched"] and record["done"] / record["matched"] >= MIN_COVERAGE:
            pairs.append((area, int(year)))
    return sorted(pairs)


def anomalies(area, year):
    out = {}
    for detector in DETECTORS:
        try:
            found = service.find_anomalies(area, f"{year}-01-01", f"{year}-12-31", detector, TOP)
        except service.Refused:
            continue  # for example the model has not been run
        found.pop("coverage", None)
        out[detector] = found
    return out


def _profiles(conn, area, year, variable):
    """{profile_id: (month, [(pressure, value)])} of good-quality readings for one area, year and variable."""
    lat0, lat1, lon0, lon1 = config.AREAS[area]
    adjusted = "p.data_mode IN ('D','A')"
    rows = conn.execute(
        f"""SELECT p.profile_id, CAST(substr(p.time,6,2) AS INTEGER),
                   CASE WHEN {adjusted} THEN l.{variable}_adj ELSE l.{variable} END,
                   CASE WHEN {adjusted} THEN l.{variable}_adj_qc ELSE l.{variable}_qc END,
                   CASE WHEN {adjusted} THEN l.pres_adj ELSE l.pres END
            FROM profiles p JOIN levels l USING(profile_id)
            WHERE l.prof = 0 AND p.latitude BETWEEN ? AND ? AND p.longitude BETWEEN ? AND ?
              AND substr(p.time,1,4) = ? ORDER BY p.profile_id""",
        (lat0, lat1, lon0, lon1, str(year)))
    out = {}
    for pid, month, x, qc, z in rows:
        if month and x is not None and z is not None and qc in service.GOOD_QC:
            out.setdefault(pid, (month, []))[1].append((z, x))
    return out


def monthly_stats(conn, area, year):
    """{variable: {depth: {month: {"mean", "min", "max", "median", "n"}}}}; empty months are left out."""
    out = {}
    for variable in VARIABLES:
        profiles = _profiles(conn, area, year, variable)
        for depth in DEPTHS:
            tolerance = max(10.0, depth * 0.05)
            by_month = {}
            for month, levels in profiles.values():
                near = [(abs(z - depth), z, x) for z, x in levels if depth - tolerance <= z <= depth + tolerance]
                if near:  # nearest level, the shallower one on a tie: the order service.query_stats uses
                    by_month.setdefault(month, []).append(min(near)[2])
            for month, values in by_month.items():
                cell = {name: round(fn(values), 4) for name, fn in STATS.items()}
                cell["n"] = len(values)
                out.setdefault(variable, {}).setdefault(str(depth), {})[str(month)] = cell
    return out


def profile_counts(conn, area, year):
    lat0, lat1, lon0, lon1 = config.AREAS[area]
    return conn.execute(
        "SELECT COUNT(*) FROM profiles WHERE latitude BETWEEN ? AND ? AND longitude BETWEEN ? AND ? "
        "AND substr(time,1,4) = ?", (lat0, lat1, lon0, lon1, str(year))).fetchone()[0]


def export(out_dir=DEFAULT_OUT):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs = loaded_years()
    if not pairs:  # keep the data already published rather than replace it with nothing
        raise SystemExit("no area and year is loaded well enough to export; web/data left as it was")
    status = service.data_status()
    files = {"status.json": status, "anomalies.json": {}, "stats.json": {}}
    status["profiles_by_year"] = {}
    conn = config.connect()
    try:
        for area, year in pairs:
            files["anomalies.json"].setdefault(area, {})[str(year)] = anomalies(area, year)
            files["stats.json"].setdefault(area, {})[str(year)] = monthly_stats(conn, area, year)
            status["profiles_by_year"].setdefault(area, {})[str(year)] = profile_counts(conn, area, year)
    finally:
        conn.close()
    files["stats.json"]["_units"] = service.VARIABLES
    files["stats.json"]["_depths_dbar"] = list(DEPTHS)
    total = 0
    for name, data in files.items():
        text = json.dumps(data, separators=(",", ":"), sort_keys=True)
        total += len(text)
        if total > MAX_BYTES:
            raise SystemExit(f"export is over {MAX_BYTES:,} bytes; reduce DEPTHS or TOP")
        (out_dir / name).write_text(text + "\n", encoding="utf-8")
    return {"files": sorted(files), "bytes": total, "areas_years": pairs}


if __name__ == "__main__":
    print(export(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT))
