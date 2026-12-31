"""Load one area and year from the Argo global index. Safe to stop and run again."""
import argparse
import gzip
import json
import logging
from concurrent.futures import ThreadPoolExecutor

import config
import pipeline_worker as pw

log = logging.getLogger("backfill")
WORKERS = 4  # polite to a public server that refuses connections when pushed


def select(lines, area, year):
    """(file, date_update) for profiles inside the area box during that year."""
    lat0, lat1, lon0, lon1 = config.AREAS[area]
    out = []
    for line in lines:
        parts = line.strip().split(",")
        if len(parts) != 8 or not parts[1].startswith(str(year)):
            continue
        try:
            lat, lon = float(parts[2]), float(parts[3])
        except ValueError:
            continue
        if lat0 <= lat <= lat1 and lon0 <= lon <= lon1:
            out.extend(pw.parse_index(line))
    return out


def run(conn, area, year, entries, fetch=pw.download):
    pw.enqueue(conn, entries)
    status = dict(conn.execute("SELECT file, status FROM files"))
    todo = [(f, d) for f, d in entries if status.get(f) != "done"]

    def get(entry):
        try:
            return entry, fetch(entry[0])
        except Exception as exc:
            log.warning("download failed %s: %s", entry[0], exc)
            return entry, None

    with ThreadPoolExecutor(WORKERS) as pool:  # downloads in parallel, one database writer
        for i, ((file, date_update), path) in enumerate(pool.map(get, todo), 1):
            with conn:  # marked failed first so a parser crash is not retried at the head
                conn.execute("UPDATE files SET status='failed' WHERE file=?", (file,))
            if path is not None:
                try:
                    pw.process_file(conn, path, file, date_update)
                except Exception:
                    log.exception("failed: %s", file)
            if i % 100 == 0:
                log.info("%d of %d", i, len(todo))
    status = dict(conn.execute("SELECT file, status FROM files"))
    done = sum(status.get(f) == "done" for f, _ in entries)
    record = {"matched": len(entries), "done": done, "failed": len(entries) - done}
    with conn:
        conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)",
                     (f"backfill:{area}:{year}", json.dumps(record)))
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("area", choices=config.AREAS)
    parser.add_argument("year", type=int)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with gzip.open(pw.download(config.GLOBAL_INDEX), "rt", errors="replace") as f:
        entries = select(f, args.area, args.year)
    log.info("%d profile files match", len(entries))
    conn = config.connect()
    log.info("%s", run(conn, args.area, args.year, entries))
    conn.close()


if __name__ == "__main__":
    main()
