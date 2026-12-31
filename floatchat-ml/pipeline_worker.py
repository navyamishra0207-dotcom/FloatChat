"""Poll the Argo index, download new profile files and ingest them into SQLite."""
import argparse
import hashlib
import logging
import math
import os
import re
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import netCDF4
import numpy as np

import config

log = logging.getLogger("pipeline")

# Allowlist: no dots in directory names, so no "..", absolute paths, schemes or queries.
SAFE_PATH = re.compile(r"[A-Za-z0-9_-]+/[0-9]+/profiles/[A-Za-z0-9_-]+\.nc")
MAX_BYTES = 200 * 1024 * 1024
MAX_CELLS = 2_000_000  # N_PROF x N_LEVELS; a compressed file can expand far past its size
FALLBACK_CA = "/etc/ssl/cert.pem"


class Stats(dict):
    """run_once counters; index_ok is an attribute so the dict keeps its four keys."""
    index_ok = True


def ssl_context():
    """Verifying context; some installs (python.org on macOS) ship without any CA bundle."""
    context = ssl.create_default_context()
    if not context.cert_store_stats()["x509_ca"] and os.path.exists(FALLBACK_CA):
        context.load_verify_locations(FALLBACK_CA)
    return context


def parse_index(text):
    entries = {}
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 8:
            continue
        file, date_update = parts[0], parts[7]
        # The header and "#" lines fail these checks too.
        if SAFE_PATH.fullmatch(file) and re.fullmatch(r"[0-9]{14}", date_update):
            entries[file] = max(date_update, entries.get(file, ""))
    return list(entries.items())


def enqueue(conn, entries):
    with conn:
        before = conn.total_changes
        conn.executemany(
            "INSERT INTO files VALUES(?,?,'pending') ON CONFLICT(file) DO UPDATE SET "
            "date_update=excluded.date_update, status='pending' "
            "WHERE excluded.date_update > files.date_update",
            entries,
        )
        return conn.total_changes - before


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse an off-host redirect before the request is made."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(config.BASE_URL + "/"):
            raise IOError("redirected off the data host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_url(url):
    opener = urllib.request.build_opener(
        SameHostRedirect, urllib.request.HTTPSHandler(context=ssl_context()))
    return opener.open(url, timeout=config.HTTP_TIMEOUT)


RETRY_DELAYS = (2, 6, 15, 40, 90)  # seconds; the data host sometimes refuses connections for a while


def _transient(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or exc.code >= 500
    return isinstance(exc, (urllib.error.URLError, ConnectionError, TimeoutError))


def download(file):
    """download_once, trying again after a pause when the server refuses or drops the connection."""
    for delay in RETRY_DELAYS:
        try:
            return download_once(file)
        except Exception as exc:
            if not _transient(exc):
                raise
            time.sleep(delay)
    return download_once(file)


def download_once(file):
    """Fetch the index or one profile file into DATA_DIR; the target only appears when complete."""
    if file in (config.INDEX_NAME, config.GLOBAL_INDEX):
        rel = file
    elif SAFE_PATH.fullmatch(file):
        rel = f"dac/{file}"
    else:
        raise ValueError(f"unsafe path: {file!r}")
    dest = config.DATA_DIR / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dest.parent, suffix=".part")
    try:
        with os.fdopen(fd, "wb") as out, open_url(f"{config.BASE_URL}/{rel}") as resp:
            size = 0
            while chunk := resp.read(1 << 16):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise IOError("file too large")
                out.write(chunk)
            expected = resp.headers.get("Content-Length")
            if expected is not None and size != int(expected):
                raise IOError(f"truncated download: {size} of {expected} bytes")
        os.replace(tmp, dest)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return dest


def _values(ds, name, prof=0):
    """One profile of a variable with missing values as None.

    Auto-masking is off because it also hides values outside valid_min/valid_max,
    and those outliers must be kept.
    """
    if name not in ds.variables:
        return None
    var = ds.variables[name]
    raw = np.atleast_1d(var[prof])
    if raw.dtype.kind == "S":
        return [c.decode("ascii", "replace").strip("\x00 ") or None for c in raw.tolist()]
    fill = getattr(var, "_FillValue", netCDF4.default_fillvals.get(var.dtype.str[1:]))
    missing = (raw == fill) if fill is not None else np.zeros(raw.shape, bool)
    out = []
    # str() of a float32 is its shortest form, so 25.905 is not stored as 25.90500068...
    for v, gone in zip(raw, missing):
        x = None if gone else float(str(v))
        out.append(x if x is not None and math.isfinite(x) else None)
    return out


def _read(ds):
    def one(name):
        values = _values(ds, name)
        return values[0] if values else None

    platform = "".join(c or "" for c in _values(ds, "PLATFORM_NUMBER") or [])
    cycle = one("CYCLE_NUMBER")
    direction = one("DIRECTION")
    if not re.fullmatch(r"[A-Za-z0-9]+", platform) or cycle is None or direction not in ("A", "D"):
        return None, [], [(-1, -1, "no id")]
    if "PRES" not in ds.variables:
        return None, [], [(-1, -1, "missing pressure")]
    if ds.variables["PRES"].size > MAX_CELLS:
        return None, [], [(-1, -1, "too large")]

    juld = one("JULD")
    try:
        when = None if juld is None else (
            datetime(1950, 1, 1) + timedelta(seconds=round(juld * 86400))
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
    except OverflowError:
        when = None
    profile = {
        "profile_id": f"{platform}_{int(cycle)}_{direction}",
        "platform": platform,
        "cycle": int(cycle),
        "direction": direction,
        "data_mode": one("DATA_MODE") or "R",
        "time": when,
        "latitude": one("LATITUDE"),
        "longitude": one("LONGITUDE"),
        "position_qc": one("POSITION_QC"),
    }

    levels, rejects = [], []
    for prof in range(len(ds.variables["PRES"])):
        pres = _values(ds, "PRES", prof)
        columns = {
            key: _values(ds, name, prof) or [None] * len(pres)
            for key, name in (
                ("temp", "TEMP"), ("psal", "PSAL"),
                ("pres_qc", "PRES_QC"), ("temp_qc", "TEMP_QC"), ("psal_qc", "PSAL_QC"),
                ("temp_adj", "TEMP_ADJUSTED"), ("psal_adj", "PSAL_ADJUSTED"),
                ("temp_adj_qc", "TEMP_ADJUSTED_QC"), ("psal_adj_qc", "PSAL_ADJUSTED_QC"),
                ("pres_adj", "PRES_ADJUSTED"), ("pres_adj_qc", "PRES_ADJUSTED_QC"),
            )
        }
        for i, value in enumerate(pres):
            row = {"profile_id": profile["profile_id"], "prof": prof, "level": i, "pres": value}
            row.update((key, col[i]) for key, col in columns.items())
            if value is None and row["temp"] is None and row["psal"] is None:
                continue  # N_LEVELS padding, not a row
            if value is None:
                rejects.append((prof, i, "missing pressure"))
            else:
                levels.append(row)  # pressure alone is a valid record
    if not levels:
        return None, [], [(-1, -1, "no usable levels")]
    return profile, levels, rejects


def parse_profile(path):
    try:
        with netCDF4.Dataset(str(path)) as ds:
            ds.set_auto_mask(False)
            return _read(ds)
    except Exception as exc:  # untrusted file: any parse failure rejects it, never the run
        log.warning("unreadable %s: %s", path, exc)
        return None, [], [(-1, -1, "unreadable file")]


def _insert(conn, table, row):
    # Table and column names come from this module, never from the file.
    conn.execute(
        f"INSERT INTO {table}({','.join(row)}) VALUES({','.join('?' * len(row))})", list(row.values())
    )


def process_file(conn, path, file, date_update):
    """Ingest one file in one transaction. Returns False if the whole file was rejected."""
    profile, levels, rejects = parse_profile(path)
    with conn:
        conn.execute("DELETE FROM rejects WHERE source_file=?", (file,))  # opens the transaction
        conn.executemany(
            "INSERT INTO rejects VALUES(?,?,?,?)", [(file, *reject) for reject in rejects]
        )
        if profile is not None:
            pid = profile["profile_id"]
            # A reissue under a new id drops what this file contributed under the old one.
            stale = conn.execute(
                "SELECT profile_id FROM profiles WHERE source_file=? AND profile_id<>? AND date_update<=?",
                (file, pid, date_update),
            ).fetchall()
            for table in ("anomalies", "levels", "profiles"):
                conn.executemany(f"DELETE FROM {table} WHERE profile_id=?", stale)
            old = conn.execute(
                "SELECT data_mode, date_update, source_file FROM profiles WHERE profile_id=?", (pid,)
            ).fetchone()
            # Delayed mode outranks real time; the file name breaks ties so order never matters.
            if old is None or (profile["data_mode"] == "D", date_update, file) >= (old[0] == "D", old[1], old[2]):
                conn.execute("DELETE FROM anomalies WHERE profile_id=?", (pid,))
                conn.execute("DELETE FROM levels WHERE profile_id=?", (pid,))
                conn.execute("DELETE FROM profiles WHERE profile_id=?", (pid,))
                _insert(conn, "profiles", {**profile, "source_file": file, "date_update": date_update})
                for row in levels:
                    _insert(conn, "levels", row)
        conn.execute(
            "UPDATE files SET status=? WHERE file=? AND date_update=?",
            ("failed" if profile is None else "done", file, date_update),
        )
    return profile is not None


def run_once(conn, limit=config.MAX_FILES, fetch=download):
    stats = Stats(queued=0, done=0, failed=0, rejected=0)
    try:
        text = Path(fetch(config.INDEX_NAME)).read_text(errors="replace")
        stats["queued"] = enqueue(conn, parse_index(text))
    except Exception:
        stats.index_ok = False
        log.exception("index fetch failed; working through the existing queue")
    # Newest pending first, with up to 10% of the limit held back for retries so neither starves.
    # Retries are picked at random, so permanently broken files cannot hog the reserved slots.
    def queued(status, order, count):
        return conn.execute(
            f"SELECT file, date_update FROM files WHERE status=? ORDER BY {order} LIMIT ?",
            (status, max(count, 0)),
        ).fetchall()

    limit = max(limit, 0)
    reserved = len(queued("failed", "file", limit // 10))
    todo = queued("pending", "date_update DESC, file", limit - reserved)
    todo += queued("failed", "RANDOM()", limit - len(todo))
    for file, date_update in todo:
        try:
            path = fetch(file)
            # Marked failed first: if netCDF crashes the process, the restart does not
            # pick this file up again ahead of everything else.
            with conn:
                conn.execute("UPDATE files SET status='failed' WHERE file=?", (file,))
            ok = process_file(conn, path, file, date_update)
            stats["done" if ok else "failed"] += 1
            stats["rejected"] += conn.execute(
                "SELECT COUNT(*) FROM rejects WHERE source_file=?", (file,)
            ).fetchone()[0]
        except Exception:
            log.exception("failed: %s", file)
            with conn:
                conn.execute("UPDATE files SET status='failed' WHERE file=?", (file,))
            stats["failed"] += 1
    if stats.index_ok and (stats["done"] or not todo):
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO meta VALUES('last_ingest', ?)",
                (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),),
            )
    return stats


def checksum(conn):
    digest = hashlib.sha256()
    for table, order in (
        ("profiles", "profile_id"),
        ("levels", "profile_id, prof, level"),
        ("rejects", "source_file, prof, level"),
    ):
        digest.update(table.encode())
        for row in conn.execute(f"SELECT * FROM {table} ORDER BY {order}"):
            digest.update(repr(row).encode())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="run one poll and exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    import ml_interface

    while True:
        stats = None
        try:
            conn = config.connect()
            try:
                stats = run_once(conn)
                log.info("ingest %s", stats)
                log.info("anomalies %d", ml_interface.detect(conn))
            finally:
                conn.close()
        except Exception:
            if args.once:
                raise
            log.exception("poll failed")
        if args.once:
            if not stats.index_ok:
                sys.exit(1)
            return
        time.sleep(config.POLL_SECONDS)


if __name__ == "__main__":
    main()
