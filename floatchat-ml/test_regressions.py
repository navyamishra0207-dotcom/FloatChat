"""Offline end-to-end checks on fixtures/."""
import http.client
import json
import shutil
import threading
from pathlib import Path

import netCDF4
import numpy as np
import pytest

import app
import config
import ml_interface
import pipeline_worker as pw

FIXTURES = Path(__file__).resolve().parent / "fixtures"
INDEX = (FIXTURES / "index_sample.txt").read_text()


def fetch(file):
    # run_once also fetches the index through this hook.
    name = "index_sample.txt" if file == config.INDEX_NAME else Path(file).name
    return FIXTURES / name


def ingest(conn, fetch=fetch):
    return pw.run_once(conn, fetch=fetch)


@pytest.fixture
def db(tmp_path, monkeypatch):
    # run_once must not reach the network, even if it refreshes the index itself.
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "argo.db")
    conn = config.connect()
    yield conn
    conn.close()


def rows(conn, table):
    return sorted(conn.execute(f"SELECT * FROM {table}").fetchall(), key=repr)


def test_run_twice_is_idempotent(db):
    ingest(db)
    ml_interface.detect(db)
    first = pw.checksum(db), rows(db, "anomalies"), rows(db, "files")
    assert db.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 4
    ingest(db)
    ml_interface.detect(db)
    assert (pw.checksum(db), rows(db, "anomalies"), rows(db, "files")) == first


def test_reprocessing_same_file_is_idempotent(db):
    ingest(db)
    before = pw.checksum(db)
    for file, date_update in pw.parse_index(INDEX):
        pw.process_file(db, fetch(file), file, date_update)
    assert pw.checksum(db) == before


def test_integrity_against_source_files(db):
    ingest(db)
    total = matched = 0
    for path in sorted(FIXTURES.glob("*.nc")):
        with netCDF4.Dataset(path) as nc:
            # Only fill values are missing; auto-masking would also hide real readings below valid_min.
            nc.set_auto_mask(False)
            platform = nc["PLATFORM_NUMBER"][0].tobytes().decode().strip(" \0")
            direction = np.ma.getdata(nc["DIRECTION"][0]).tobytes().decode()
            pid = f"{platform}_{int(nc['CYCLE_NUMBER'][0])}_{direction}"
            source = np.stack([np.where(nc[v][:] == nc[v]._FillValue, np.nan, nc[v][:].astype("f8"))
                               for v in ("PRES", "TEMP", "PSAL", "PRES_ADJUSTED")], axis=-1)
        stored = {(r[0], r[1]): np.array([np.nan if x is None else x for x in r[2:]], dtype="f8")
                  for r in db.execute(
                      "SELECT prof,level,pres,temp,psal,pres_adj FROM levels WHERE profile_id=?", (pid,))}
        pres, temp, psal = (source[..., i] for i in range(3))
        valid = ~np.isnan(pres) & ~(np.isnan(temp) & np.isnan(psal))
        expected = {(int(p), int(i)) for p, i in zip(*np.nonzero(valid))}
        assert set(stored) <= expected, f"invented rows in {pid}"
        assert {p for p, _ in stored} == {p for p, _ in expected}, f"missing profiles in {pid}"
        total += len(expected)
        matched += sum(np.allclose(row, source[key], atol=1e-3, equal_nan=True)
                       for key, row in stored.items())
    assert total and matched / total > 0.92, f"integrity {matched}/{total}"


def test_realtime_never_replaces_delayed(db):
    ingest(db)
    before = pw.checksum(db)
    # A file named R... whose content says real-time, claiming a delayed profile.
    rt = config.DATA_DIR / "R1902181_273.nc"
    shutil.copy(FIXTURES / "D1902181_273.nc", rt)
    with netCDF4.Dataset(rt, "a") as nc:
        nc["DATA_MODE"][0] = b"R"
        nc["TEMP"][0, 0] = 99.0
    pw.process_file(db, rt, "aoml/1902181/profiles/R1902181_273.nc", "20991231000000")
    assert pw.checksum(db) == before


def test_bad_file_is_marked_failed_and_retried(db):
    junk = config.DATA_DIR / "junk.nc"
    junk.write_bytes(b"not netcdf")
    ingest(db, lambda f: junk if "1901614" in f else fetch(f))
    assert db.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 3
    assert [f for f, in db.execute("SELECT file FROM files WHERE status='failed'")] == [
        "aoml/1901614/profiles/R1901614_039.nc"]
    pw.run_once(db, fetch=fetch)
    assert db.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 4


def test_parse_index_drops_unsafe_paths():
    bad = "../../etc/passwd,1,0,0,A,1,AO,20260101000000\n/abs/x.nc,1,0,0,A,1,AO,20260101000000\ngarbage\n"
    assert pw.parse_index(bad) == []
    assert len(pw.parse_index(INDEX)) == 4


def seed_platforms(conn, outlier):
    """Enough synthetic floats in one cell (far from the fixtures) to be scored, plus one gross error."""
    with conn:
        for p in range(config.MIN_PLATFORMS):
            pid = f"syn{p}_1_A"
            conn.execute(
                "INSERT INTO profiles(profile_id,platform,cycle,direction,data_mode,latitude,longitude,"
                "source_file,date_update) VALUES(?,?,1,'A','R',75,5,?,'20260101000000')",
                (pid, f"syn{p}", pid))
            conn.executemany(
                "INSERT INTO levels(profile_id,prof,level,pres,temp,psal) VALUES(?,0,?,5,?,?)",
                [(pid, i, 4 + 0.001 * i, 35 + 0.0001 * i) for i in range(config.MIN_GROUP)])
        conn.execute("UPDATE levels SET temp=30 WHERE profile_id=? AND level=?", outlier)


def test_detect_ignores_qc_and_injection_keeps_db(db):
    ingest(db)
    # The fixtures alone have too few platforms to score anything.
    empty = ml_interface.evaluate_injected(db, n=20)
    assert empty == {"injected": 0, "found": 0, "recall": None}
    seed_platforms(db, ("syn0_1_A", 0))
    assert ml_interface.detect(db) == 1
    found = rows(db, "anomalies")
    assert found[0][:4] == ("syn0_1_A", 0, 0, "temp")
    before = pw.checksum(db)
    result = ml_interface.evaluate_injected(db, n=20)
    assert result == {"injected": 20, "found": 20, "recall": 1.0}
    assert pw.checksum(db) == before and rows(db, "anomalies") == found
    with db:
        db.execute("UPDATE levels SET pres_qc='4',temp_qc='4',psal_qc='4',temp_adj_qc='4',psal_adj_qc='4',pres_adj_qc='4'")
        db.execute("UPDATE profiles SET position_qc='4'")
    ml_interface.detect(db)
    assert rows(db, "anomalies") == found


def test_api_serves_snapshot(db):
    ingest(db)
    ml_interface.detect(db)
    server = app.make_server(config.DB_PATH, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    conn = http.client.HTTPConnection(*server.server_address, timeout=5)
    try:
        bodies = {}
        for path in ("/", "/health", "/api/summary", "/api/anomalies"):
            conn.request("GET", path)
            resp = conn.getresponse()
            assert resp.status == 200, path
            bodies[path] = resp.read()
        summary = json.loads(bodies["/api/summary"])
        assert summary["profiles"] == 4
        assert summary["updated"], "meta.last_ingest missing"
        assert summary["levels"] == db.execute("SELECT COUNT(*) FROM levels").fetchone()[0]
        assert len(json.loads(bodies["/api/anomalies"])) == min(summary["anomalies"], 100)
        conn.request("HEAD", "/health")
        resp = conn.getresponse()
        assert resp.status == 200 and resp.read() == b""
        conn.request("GET", "/nope")
        assert conn.getresponse().status == 404
    finally:
        conn.close()
        server.shutdown()
        server.server_close()
