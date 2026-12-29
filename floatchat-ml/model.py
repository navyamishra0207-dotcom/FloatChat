"""Isolation Forest on level readings, compared with the rule on delayed-mode quality flags."""
import hashlib
import logging

import joblib
import mlflow
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score

import config
import ml_interface

SHARE_FLAGGED = 0.01  # fixed in advance; never tuned on the labels
PARAMS = {"n_estimators": 200, "max_samples": 20000, "random_state": 0}
WINDOW = 3  # neighbours each side within the same dive


def held_out(platform):
    """About 30% of floats, stable across runs, never used for training."""
    return hashlib.sha256(platform.encode()).digest()[0] < 77


def neighbour_residual(x):
    """Value minus the median of its neighbours in the same profile."""
    out = np.zeros(len(x))
    for i in range(len(x)):
        near = np.concatenate((x[max(0, i - WINDOW):i], x[i + 1:i + 1 + WINDOW]))
        if len(near):
            out[i] = x[i] - np.median(near)
    return out


def load(conn):
    """Features plus (profile_id, level), float, label (1 bad, 0 good, -1 none). Raw readings only."""
    rows = conn.execute(
        "SELECT l.profile_id, l.level, p.platform, p.data_mode, l.pres, p.latitude, p.longitude, "
        "l.temp, l.psal, l.temp_adj_qc, l.psal_adj_qc FROM levels l JOIN profiles p USING(profile_id) "
        "WHERE l.prof = 0 AND l.temp IS NOT NULL AND l.psal IS NOT NULL "
        "AND p.latitude IS NOT NULL AND p.longitude IS NOT NULL ORDER BY l.profile_id, l.level")
    keys, floats, labels, base, spans, start, current = [], [], [], [], [], 0, None
    for pid, level, platform, mode, pres, lat, lon, temp, psal, tq, sq in rows:
        if pid != current:
            if current is not None:
                spans.append((start, len(keys)))
            current, start = pid, len(keys)
        keys.append((pid, level))
        floats.append(platform)
        graded = mode == "D" and bool((tq or "").strip()) and bool((sq or "").strip())
        labels.append(int(tq in config.QC_BAD or sq in config.QC_BAD) if graded else -1)
        base.append((temp, psal, np.log1p(max(pres, 0)), lat, lon))
    if not keys:
        raise SystemExit("no data; run backfill.py first")
    spans.append((start, len(keys)))
    base = np.array(base, dtype=np.float32)
    residual = np.zeros((len(keys), 2), dtype=np.float32)
    for a, b in spans:
        for col in (0, 1):
            residual[a:b, col] = neighbour_residual(base[a:b, col])
    return np.hstack((base, residual)), keys, floats, np.array(labels)


def scores_for(flags, labels):
    tp = int(np.sum(flags & (labels == 1)))
    fp = int(np.sum(flags & (labels == 0)))
    fn = int(np.sum(~flags & (labels == 1)))
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None}


def train(conn):
    features, keys, floats, labels = load(conn)
    test = np.array([held_out(f) for f in floats])
    if test.all() or not test.any():
        raise SystemExit("too few floats to hold some out")
    forest = IsolationForest(**{**PARAMS, "max_samples": min(PARAMS["max_samples"], int((~test).sum()))})
    forest.fit(features[~test])
    score = -forest.score_samples(features)
    cut = float(np.quantile(score[~test], 1 - SHARE_FLAGGED))
    flagged = score > cut

    ml_interface.detect(conn)
    rule_flags, rule_scored = ml_interface._score(ml_interface._values(conn))
    rule = np.array([any((p, 0, lv, v) in rule_flags for v in config.MIN_MAD) for p, lv in keys])
    scoreable = np.array([all((p, 0, lv, v) in rule_scored for v in config.MIN_MAD) for p, lv in keys])

    graded = test & (labels >= 0)
    both = graded & scoreable  # like for like: levels the rule can actually score
    report = {
        "test_levels_labelled": int(graded.sum()), "test_levels_bad": int((labels[graded] == 1).sum()),
        "common_levels": int(both.sum()), "common_bad": int((labels[both] == 1).sum()),
        "forest_all": scores_for(flagged[graded], labels[graded]),
        "forest_common": scores_for(flagged[both], labels[both]),
        "rule_common": scores_for(rule[both], labels[both]),
        "forest_average_precision": float(average_precision_score(labels[graded], score[graded]))
        if (labels[graded] == 1).any() else None,
    }
    with conn:
        conn.execute("CREATE TABLE IF NOT EXISTS model_anomalies(profile_id TEXT, prof INTEGER, "
                     "level INTEGER, score REAL, PRIMARY KEY(profile_id, prof, level))")
        conn.execute("DELETE FROM model_anomalies")
        conn.executemany("INSERT INTO model_anomalies VALUES(?,0,?,?)",
                         [(p, lv, float(s)) for (p, lv), s, f in zip(keys, score, flagged) if f])
    return forest, report


def main():
    logging.getLogger("mlflow").setLevel(logging.WARNING)
    conn = config.connect()
    forest, report = train(conn)
    conn.close()
    path = config.DATA_DIR / "forest.joblib"
    joblib.dump(forest, path)
    mlflow.set_tracking_uri(f"sqlite:///{config.DATA_DIR / 'mlflow.db'}")
    mlflow.set_experiment("anomaly-detection")
    with mlflow.start_run():
        mlflow.log_params({**PARAMS, "share_flagged": SHARE_FLAGGED, "window": WINDOW})
        for name, value in report.items():
            if isinstance(value, dict):
                mlflow.log_metrics({f"{name}_{k}": v for k, v in value.items() if v is not None})
            elif value is not None:
                mlflow.log_metric(name, value)
    for name, value in report.items():
        print(name, value)


if __name__ == "__main__":
    main()
