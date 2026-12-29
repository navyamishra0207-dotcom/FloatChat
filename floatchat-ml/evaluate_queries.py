"""30 questions answered by the service and again straight from the NetCDF files; logged to MLflow."""
import statistics
import time
from datetime import datetime, timedelta

import mlflow
import netCDF4
import numpy as np

import config
import service

AREA, YEAR = "arabian_sea", 2022


def direct_profiles():
    """Independent of the parser and database: (month, [(pres, {temp, psal}) good levels]) per file."""
    conn = config.connect()
    files = [f for (f,) in conn.execute("SELECT file FROM files WHERE status='done'")]
    conn.close()
    lat0, lat1, lon0, lon1 = config.AREAS[AREA]
    out = []
    for file in files:
        path = config.DATA_DIR / "dac" / file
        if not path.exists():
            continue
        with netCDF4.Dataset(path) as ds:
            ds.set_auto_mask(False)
            juld, lat, lon = (float(ds[n][0]) for n in ("JULD", "LATITUDE", "LONGITUDE"))
            if juld > 90000:
                continue
            when = datetime(1950, 1, 1) + timedelta(seconds=round(juld * 86400))
            if when.year != YEAR or not (lat0 <= lat <= lat1 and lon0 <= lon <= lon1):
                continue
            suffix = "_ADJUSTED" if ds["DATA_MODE"][0].decode() in "DA" else ""

            def column(name):
                var = ds[name + suffix]
                fill = var._FillValue
                return [None if v == fill else float(str(v)) for v in var[0]]

            def flags(name):
                return [c.decode() for c in ds[f"{name}{suffix}_QC"][0]]

            out.append((when.month, column("PRES"), {v: (column(v.upper()), flags(v.upper()))
                                                    for v in ("temp", "psal")}))
    return out


def direct_answer(profiles, variable, depth, months, statistic):
    tolerance = max(10.0, depth * 0.05)
    values = []
    for month, pres, columns in profiles:
        if month not in months:
            continue
        x, qc = columns[variable]
        near = [(abs(p - depth), p, x[i]) for i, p in enumerate(pres)
                if p is not None and x[i] is not None and qc[i] in ("1", "2") and abs(p - depth) <= tolerance]
        if near:
            values.append(min(near, key=lambda n: n[:2])[2])
    return (len(values), round(service.STATISTICS[statistic](values), 4)) if values else (0, None)


def questions():
    spans = [(1, 3, 31), (4, 6, 30), (7, 9, 30), (10, 12, 31), (1, 12, 31)]
    depths = [10, 100, 200, 500, 1000, 1500]
    for i in range(30):
        first, last, day = spans[i % len(spans)]
        yield (("temp", "psal")[i % 2], depths[i % len(depths)], first, last, day,
               ("mean", "median", "min", "max")[i % 4])


def main():
    profiles = direct_profiles()
    correct, times, wrong = 0, [], []
    for variable, depth, first, last, day, statistic in questions():
        expected = direct_answer(profiles, variable, depth, range(first, last + 1), statistic)
        began = time.perf_counter()
        try:
            got = service.query_stats(variable, depth, AREA, f"{YEAR}-{first:02}-01",
                                      f"{YEAR}-{last:02}-{day}", statistic)
            answer = (got["n_profiles"], got["value"])
        except service.Refused:
            answer = (0, None)
        times.append((time.perf_counter() - began) * 1000)
        if answer[0] == expected[0] and (answer[1] is None or abs(answer[1] - expected[1]) < 1e-3):
            correct += 1
        else:
            wrong.append((variable, depth, first, last, statistic, expected, answer))
    metrics = {"query_accuracy": correct / 30, "query_ms_median": statistics.median(times),
               "query_ms_max": max(times)}
    mlflow.set_tracking_uri(f"sqlite:///{config.DATA_DIR / 'mlflow.db'}")
    mlflow.set_experiment("query-accuracy")
    with mlflow.start_run():
        mlflow.log_metrics(metrics)
    print(f"source profiles {len(profiles)}; correct {correct}/30; "
          f"median {metrics['query_ms_median']:.0f} ms, max {metrics['query_ms_max']:.0f} ms")
    for row in wrong:
        print("mismatch", row)


if __name__ == "__main__":
    main()
