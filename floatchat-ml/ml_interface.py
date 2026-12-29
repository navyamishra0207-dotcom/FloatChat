import random
from bisect import bisect_right

import numpy as np

import config

# Gross errors added by evaluate_injected, in degC and PSU.
SPIKE = {"temp": 10.0, "psal": 3.0}


def _values(conn):
    """{(profile_id, prof, level, variable): (group, platform, value)}. Reads no QC column."""
    rows = conn.execute(
        "SELECT l.profile_id, l.prof, l.level, p.platform, l.pres, p.latitude, p.longitude, "
        "l.temp, l.psal FROM levels l JOIN profiles p USING(profile_id) "
        "WHERE p.latitude IS NOT NULL AND p.longitude IS NOT NULL "
        "ORDER BY l.profile_id, l.prof, l.level")
    out = {}
    last = len(config.DEPTH_EDGES) - 2
    for pid, prof, level, platform, pres, lat, lon, temp, psal in rows:
        # Slightly negative surface pressures belong to the first bin.
        depth = min(max(bisect_right(config.DEPTH_EDGES, pres) - 1, 0), last)
        cell = (lat // config.REGION_DEG, lon // config.REGION_DEG, depth)
        for variable, x in (("temp", temp), ("psal", psal)):
            if x is not None:
                out[pid, prof, level, variable] = ((*cell, variable), platform, x)
    return out


def _score(values):
    """({key: score} of anomalies, set of keys that were in an eligible group)."""
    # ponytail: all values held in memory; stream group by group if the table outgrows RAM.
    groups = {}
    for key, (group, platform, x) in values.items():
        groups.setdefault(group, []).append((key, platform, x))
    flags, scored = {}, set()
    for group, members in groups.items():
        by_platform = {}
        for _, platform, x in members:
            by_platform.setdefault(platform, []).append(x)
        if len(members) < config.MIN_GROUP or len(by_platform) < config.MIN_PLATFORMS:
            continue
        # One vote per platform, so a high-resolution float cannot define what is normal.
        medians = np.array([np.median(v) for v in by_platform.values()], dtype=float)
        centre = np.median(medians)
        # Spread of readings, not of float medians: medians agree far more closely than the readings
        # do, which made ordinary variation look extreme.
        spread = np.median([np.median(np.abs(np.asarray(v, dtype=float) - centre)) for v in by_platform.values()])
        mad = max(float(spread), config.MIN_MAD[group[-1]])
        for key, _, x in members:
            scored.add(key)
            score = 0.6745 * abs(x - centre) / mad
            if score > config.Z_THRESHOLD:
                flags[key] = float(score)
    return flags, scored


def detect(conn):
    with conn:
        conn.execute("DELETE FROM anomalies")  # first, so the read is in the same transaction
        flags, _ = _score(_values(conn))
        conn.executemany(
            "INSERT INTO anomalies(profile_id, prof, level, variable, score) VALUES(?,?,?,?,?)",
            [(*key, score) for key, score in sorted(flags.items())])
    return len(flags)


def evaluate(conn, data_mode="D"):
    flags, scored = _score(_values(conn))
    result = {}
    for variable in config.MIN_MAD:
        rows = conn.execute(
            f"SELECT l.profile_id, l.prof, l.level, l.{variable}_adj_qc "
            "FROM levels l JOIN profiles p USING(profile_id) "
            f"WHERE p.data_mode = ? AND l.{variable} IS NOT NULL "
            f"AND TRIM(COALESCE(l.{variable}_adj_qc, '')) != ''", (data_mode,))
        tp = fp = fn = unscored = 0
        for pid, prof, level, qc in rows:
            key = (pid, prof, level, variable)
            if key not in scored:
                unscored += 1
                continue
            flagged = key in flags
            bad = qc in config.QC_BAD
            tp += flagged and bad
            fp += flagged and not bad
            fn += bad and not flagged
        result[variable] = {
            "tp": tp, "fp": fp, "fn": fn, "unscored": unscored,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
        }
    return result


def evaluate_injected(conn, n=100, seed=0):
    copy = config.connect(":memory:")
    try:
        conn.backup(copy)
        before = _values(copy)
        flagged, scored = _score(before)
        candidates = sorted(scored - flagged.keys())
        rng = random.Random(seed)
        chosen = rng.sample(candidates, min(n, len(candidates)))
        for pid, prof, level, variable in chosen:
            copy.execute(
                f"UPDATE levels SET {variable} = {variable} + ? WHERE profile_id = ? AND prof = ? AND level = ?",
                (rng.choice((-1, 1)) * SPIKE[variable], pid, prof, level))
        flags, _ = _score(_values(copy))
    finally:
        copy.close()
    found = sum(key in flags for key in chosen)
    return {"injected": len(chosen), "found": found,
            "recall": found / len(chosen) if chosen else None}


def explain(anomaly):
    return (f"Profile {anomaly['profile_id']}, level {anomaly['level']}: {anomaly['variable']} "
            f"{anomaly['value']:.3f} at {anomaly['pres']:.0f} dbar is unusual for its "
            f"{config.REGION_DEG} degree region and depth range "
            f"(score {anomaly['score']:.1f}, threshold {config.Z_THRESHOLD:g}).")


def main():
    conn = config.connect()
    print("anomalies:", detect(conn))
    print("delayed-mode evaluation:", evaluate(conn))
    print("injected evaluation:", evaluate_injected(conn))
    conn.close()


if __name__ == "__main__":
    main()
