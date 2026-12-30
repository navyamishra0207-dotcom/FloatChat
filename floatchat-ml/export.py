"""Write the small JSON files the web app serves, by calling the functions in service.py.

Usage: python export.py [output_dir]   (default: ../web/data)
"""
import calendar
import json
import sys
from pathlib import Path

import config
import service

DEPTHS = (0, 10, 50, 100, 200, 500, 1000)  # dbar
VARIABLES = ("temp", "psal")
DETECTORS = ("rule", "forest")
TOP = 20
MAX_BYTES = 5_000_000
DEFAULT_OUT = config.ROOT.parent / "web" / "data"


def loaded_years():
    """(area, year) pairs whose backfill is complete enough for service.py to answer."""
    conn = config.connect()
    try:
        keys = [k for (k,) in conn.execute("SELECT key FROM meta WHERE key LIKE 'backfill:%'")]
    finally:
        conn.close()
    pairs = []
    for key in sorted(keys):
        _, area, year = key.split(":")
        if area in config.AREAS:
            pairs.append((area, int(year)))
    return pairs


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


def monthly_stats(area, year):
    """{variable: {depth: {month: {"mean": x, "n": profiles}}}}; months with no good data are left out."""
    out = {}
    for variable in VARIABLES:
        for depth in DEPTHS:
            for month in range(1, 13):
                last = calendar.monthrange(year, month)[1]
                try:
                    r = service.query_stats(variable, depth, area, f"{year}-{month:02d}-01",
                                            f"{year}-{month:02d}-{last:02d}", "mean")
                except service.Refused:
                    continue
                out.setdefault(variable, {}).setdefault(str(depth), {})[str(month)] = {
                    "mean": r["value"], "n": r["n_profiles"]}
    return out


def export(out_dir=DEFAULT_OUT):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs = loaded_years()
    files = {"status.json": service.data_status(), "anomalies.json": {}, "stats.json": {}}
    for area, year in pairs:
        files["anomalies.json"].setdefault(area, {})[str(year)] = anomalies(area, year)
        files["stats.json"].setdefault(area, {})[str(year)] = monthly_stats(area, year)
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
