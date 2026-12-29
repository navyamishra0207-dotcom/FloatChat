"""The tools an AI can call. Fixed queries only; every input is validated."""
import json
import statistics
from datetime import date

from mcp.server.mcpserver.exceptions import ToolError

import config

GOOD_QC = ("1", "2")
VARIABLES = {"temp": "degC", "psal": "PSU"}
STATISTICS = {"mean": statistics.fmean, "median": statistics.median, "min": min, "max": max}


class Refused(ToolError):  # ToolError so the calling AI is shown the reason
    """The request is invalid or asks for data that is not loaded."""


def _day(text, name):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise Refused(f"{name} must be a date like 2022-03-31") from None


def _area_and_range(conn, area, start, end):
    if area not in config.AREAS:
        raise Refused(f"unknown area; choose one of {sorted(config.AREAS)}")
    first, last = _day(start, "start"), _day(end, "end")
    if first > last:
        raise Refused("start is after end")
    coverage = {}
    for year in range(first.year, last.year + 1):
        row = conn.execute("SELECT value FROM meta WHERE key=?", (f"backfill:{area}:{year}",)).fetchone()
        record = json.loads(row[0]) if row else None
        if not record or not record["matched"] or record["done"] / record["matched"] < 0.92:
            raise Refused(f"{area} {year} is not loaded; run: python backfill.py {area} {year}")
        coverage[str(year)] = record
    return first, last, coverage


def _where(area, first, last):
    lat0, lat1, lon0, lon1 = config.AREAS[area]
    return ("p.latitude BETWEEN ? AND ? AND p.longitude BETWEEN ? AND ? AND substr(p.time,1,10) BETWEEN ? AND ?",
            (lat0, lat1, lon0, lon1, first.isoformat(), last.isoformat()))


def query_stats(variable: str, depth_dbar: float, area: str, start: str, end: str,
                statistic: str = "mean") -> dict:
    """One statistic of temperature (temp) or salinity (psal) at a pressure level, in a named area and
    date range (YYYY-MM-DD). Uses one quality-controlled value per profile."""
    if variable not in VARIABLES:
        raise Refused(f"variable must be one of {sorted(VARIABLES)}")
    if statistic not in STATISTICS:
        raise Refused(f"statistic must be one of {sorted(STATISTICS)}")
    if isinstance(depth_dbar, bool) or not isinstance(depth_dbar, (int, float)) or not 0 <= depth_dbar <= 2000:
        raise Refused("depth_dbar must be a number from 0 to 2000")
    tolerance = max(10.0, depth_dbar * 0.05)
    conn = config.connect()
    try:
        first, last, coverage = _area_and_range(conn, area, start, end)
        clause, params = _where(area, first, last)
        # Delayed and adjusted modes carry corrected values in the _adj columns.
        adjusted = "p.data_mode IN ('D','A')"
        rows = conn.execute(
            f"""SELECT profile_id, platform, x FROM (
                  SELECT p.profile_id, p.platform,
                    CASE WHEN {adjusted} THEN l.{variable}_adj ELSE l.{variable} END AS x,
                    CASE WHEN {adjusted} THEN l.{variable}_adj_qc ELSE l.{variable}_qc END AS qc,
                    CASE WHEN {adjusted} THEN l.pres_adj ELSE l.pres END AS z
                  FROM profiles p JOIN levels l USING(profile_id)
                  WHERE l.prof = 0 AND {clause})
                WHERE x IS NOT NULL AND qc IN (?,?) AND z BETWEEN ? AND ?
                ORDER BY profile_id, ABS(z - ?), z""",
            (*params, *GOOD_QC, depth_dbar - tolerance, depth_dbar + tolerance, depth_dbar)).fetchall()
    finally:
        conn.close()
    nearest = {}
    for pid, platform, x in rows:
        nearest.setdefault(pid, (platform, x))
    if not nearest:
        raise Refused("no good-quality values match that request")
    values = [x for _, x in nearest.values()]
    return {"value": round(STATISTICS[statistic](values), 4), "unit": VARIABLES[variable],
            "statistic": statistic, "variable": variable, "depth_dbar": depth_dbar,
            "tolerance_dbar": tolerance, "area": area, "bounds": config.AREAS[area],
            "start": start, "end": end, "n_profiles": len(values),
            "n_floats": len({p for p, _ in nearest.values()}), "coverage": coverage}


def find_anomalies(area: str, start: str, end: str, detector: str = "rule", limit: int = 20) -> dict:
    """Profiles with the most suspicious readings, worst reading of each. detector is 'rule' or 'forest'. These are unverified flags,
    not confirmed bad data."""
    if detector not in ("rule", "forest"):
        raise Refused("detector must be rule or forest")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise Refused("limit must be 1 to 100")
    table = "anomalies" if detector == "rule" else "model_anomalies"
    conn = config.connect()
    try:
        first, last, coverage = _area_and_range(conn, area, start, end)
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone():
            raise Refused("the model has not been run; run: python model.py")
        clause, params = _where(area, first, last)
        variable = "a.variable" if detector == "rule" else "'temp/psal'"
        source = f"""FROM {table} a JOIN profiles p USING(profile_id)
                JOIN levels l ON l.profile_id=a.profile_id AND l.prof=a.prof AND l.level=a.level
                WHERE {clause}"""
        # One row per profile, or one broken profile fills the whole list. SQLite takes the
        # bare columns from the row holding MAX(score).
        rows = conn.execute(
            f"""SELECT p.profile_id, a.prof, a.level, {variable}, MAX(a.score) AS top, l.pres, l.temp, l.psal,
                       p.latitude, p.longitude, p.time, COUNT(DISTINCT a.prof || ':' || a.level)
                {source} GROUP BY p.profile_id ORDER BY top DESC, p.profile_id LIMIT ?""",
            (*params, limit)).fetchall()
        flagged = conn.execute(f"SELECT COUNT(DISTINCT p.profile_id) {source}", params).fetchone()[0]
        total = conn.execute(f"SELECT COUNT(*) FROM profiles p WHERE {clause}", params).fetchone()[0]
    finally:
        conn.close()
    keys = ("profile_id", "prof", "level", "variable", "score", "pres", "temp", "psal",
            "latitude", "longitude", "time", "flagged_levels")
    return {"detector": detector, "anomalies": [dict(zip(keys, r)) for r in rows],
            "flagged_profiles": flagged, "total_profiles": total, "coverage": coverage}


def data_status() -> dict:
    """What is loaded: areas and years available, profile count, time range and last live ingest."""
    conn = config.connect()
    try:
        count, first, last = conn.execute("SELECT COUNT(*), MIN(time), MAX(time) FROM profiles").fetchone()
        meta = dict(conn.execute("SELECT key, value FROM meta"))
    finally:
        conn.close()
    return {"profiles": count, "first": first, "last": last, "areas": config.AREAS,
            "loaded": {k.removeprefix("backfill:"): json.loads(v)
                       for k, v in meta.items() if k.startswith("backfill:")},
            "last_live_ingest": meta.get("last_ingest")}


def search_literature(query: str, k: int = 3) -> dict:
    """Passages from the loaded papers, with their source, to support an explanation. Cite the source.
    An empty list means nothing relevant was found: say so instead of explaining from memory."""
    if not isinstance(query, str) or not 3 <= len(query) <= 500:
        raise Refused("query must be 3 to 500 characters")
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 5:
        raise Refused("k must be 1 to 5")
    import literature  # heavy import, only when asked
    return {"passages": literature.search(query, k)}


TOOLS = (query_stats, find_anomalies, data_status, search_literature)
