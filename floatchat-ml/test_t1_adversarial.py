"""Tester 1: NULL positions, empty DB, concurrent refresh, main() loop errors. Offline."""
import json
import sqlite3
import sys
import threading

import pytest

import app
import config
import ml_interface
import pipeline_worker as pw

FIX = config.ROOT / "fixtures"


def add(conn, pid, lat, lon, temps, mode="D", bad=()):
    conn.execute("INSERT OR REPLACE INTO profiles VALUES(?,?,1,'A',?,NULL,?,?,'1','f','d')",
                 (pid, pid, mode, lat, lon))
    conn.executemany(
        "INSERT OR REPLACE INTO levels(profile_id,prof,level,pres,temp,psal,temp_adj_qc) VALUES(?,0,?,5,?,35,?)",
        [(pid, i, t, "4" if i in bad else "1") for i, t in enumerate(temps)])


def add_region(conn, outlier=()):
    """Six platforms in one cell, 60 levels: an eligible group. Platform id == profile id."""
    for i in range(6):
        add(conn, f"g{i}", 1.0, 1.0, [20.0] * 10 + (list(outlier) if i == 0 else []))


def snap(conn, path):
    return json.loads(app.build_snapshot(conn)[path][1])


def test_null_positions_through_detect_and_api():
    conn = config.connect(":memory:")
    add_region(conn, outlier=[99.0])  # positive control: detection is live in this cell
    add(conn, "nolat", None, 1.0, [99.0], bad=(0,))
    add(conn, "nolon", 1.0, None, [99.0], bad=(0,))
    conn.commit()
    assert ml_interface.detect(conn) == 1
    s = snap(conn, "/api/summary")
    assert (s["profiles"], s["levels"]) == (8, 63)
    assert sum(r["profiles"] for r in s["regions"]) == 6
    assert [a["profile_id"] for a in snap(conn, "/api/anomalies")] == ["g0"]


def test_unscored_profiles_are_not_counted_as_missed():
    conn = config.connect(":memory:")
    add_region(conn)
    add(conn, "nolat", None, None, [99.0], bad=(0,))
    conn.commit()
    result = ml_interface.evaluate(conn)["temp"]
    assert (result["fn"], result["unscored"]) == (0, 1)


def test_dense_float_does_not_define_normal():
    conn = config.connect(":memory:")
    add(conn, "dense", 1.0, 1.0, [30.0] * 1000)
    for i in range(5):
        add(conn, f"s{i}", 1.0, 1.0, [20.0] * 10)
    conn.commit()
    ml_interface.detect(conn)
    assert {a["profile_id"] for a in snap(conn, "/api/anomalies")} == {"dense"}


def test_updated_is_last_successful_ingest_and_head_works():
    conn = config.connect(":memory:")
    assert snap(conn, "/api/summary")["updated"] is None
    pw.run_once(conn, fetch=lambda f: FIX / ("index_sample.txt" if f == config.INDEX_NAME else f.rsplit("/", 1)[1]))
    conn.execute("UPDATE meta SET value='2000-01-01T00:00:00Z'")
    conn.commit()

    def down(_):
        raise OSError("network down")

    assert pw.run_once(conn, fetch=down).index_ok is False
    assert snap(conn, "/api/summary")["updated"] == "2000-01-01T00:00:00Z"
    assert hasattr(app.Handler, "do_HEAD")


def test_empty_database():
    conn = config.connect(":memory:")
    assert ml_interface.detect(conn) == 0
    s = snap(conn, "/api/summary")
    assert s["temp_qc"] == {} and s["regions"] == [] and s["profiles"] == 0
    assert ml_interface.evaluate(conn)["temp"]["precision"] is None
    assert ml_interface.evaluate_injected(conn) == {"injected": 0, "found": 0, "recall": None}


def test_refresh_while_writer_is_busy(tmp_path):
    db = tmp_path / "c.db"
    conn = config.connect(db)
    server = app.make_server(db, "127.0.0.1", 0)
    stop, errors = threading.Event(), []

    def reader():
        while not stop.is_set():
            try:
                server.refresh()
                s = json.loads(server.snapshot["/api/summary"][1])
                assert s["levels"] == 40 * s["profiles"], s
            except Exception as exc:
                errors.append(repr(exc))

    thread = threading.Thread(target=reader)
    thread.start()
    try:
        for i in range(150):
            add(conn, f"p{i}", 1.0, 1.0, [20.0] * 39 + [99.0])
            conn.commit()
            ml_interface.detect(conn)
    finally:
        stop.set()
        thread.join()
        server.server_close()
    assert not errors, errors[:3]
    assert conn.execute("SELECT COUNT(*) FROM anomalies").fetchone()[0] == 150


class Stop(Exception):
    pass


def run_main(monkeypatch, tmp_path, argv, sleeps=2):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "argo.db")
    monkeypatch.setattr(sys, "argv", ["pipeline_worker.py", *argv])
    calls = []

    def sleep(_):
        calls.append(1)
        if len(calls) >= sleeps:
            raise Stop

    monkeypatch.setattr(pw.time, "sleep", sleep)
    pw.main()


def offline(*a, **k):
    raise OSError("network down")


def test_loop_survives_network_down(monkeypatch, tmp_path):
    monkeypatch.setattr(pw, "open_url", offline)
    with pytest.raises(Stop):
        run_main(monkeypatch, tmp_path, [])


def test_once_with_network_down_reports_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(pw, "open_url", offline)
    with pytest.raises((SystemExit, OSError)):
        run_main(monkeypatch, tmp_path, ["--once"])


def test_loop_survives_failing_detect(monkeypatch, tmp_path):
    monkeypatch.setattr(pw, "open_url", offline)

    def boom(conn):
        raise sqlite3.OperationalError("boom")

    monkeypatch.setattr(ml_interface, "detect", boom)
    with pytest.raises(Stop):
        run_main(monkeypatch, tmp_path, [])
    with pytest.raises(sqlite3.OperationalError):
        run_main(monkeypatch, tmp_path, ["--once"])


def test_failed_detect_keeps_previous_anomalies(monkeypatch):
    conn = config.connect(":memory:")
    add_region(conn, outlier=[99.0])
    conn.commit()
    assert ml_interface.detect(conn) == 1

    def boom(_):
        raise RuntimeError

    monkeypatch.setattr(ml_interface, "_score", boom)
    with pytest.raises(RuntimeError):
        ml_interface.detect(conn)
    assert conn.execute("SELECT COUNT(*) FROM anomalies").fetchone()[0] == 1


@pytest.mark.parametrize("limit", [1, 10])
def test_permanently_bad_files_do_not_starve_queue(tmp_path, limit):
    """More broken files than the limit, all newer than the good ones."""
    conn = config.connect(":memory:")
    index = tmp_path / "empty_index.txt"
    index.write_text("")
    bad = [(f"a/1/profiles/bad{i}.nc", "20260102000000") for i in range(3 * limit)]
    good = [(f"a/1/profiles/ok{i}.nc", "20260101000000") for i in range(limit)]
    pw.enqueue(conn, bad)

    def fetch(file):
        if file == config.INDEX_NAME:
            return index
        if "bad" in file:
            raise OSError("404")
        return FIX / "D1902181_273.nc"

    for _ in range(4):  # every broken file is now marked failed
        pw.run_once(conn, limit=limit, fetch=fetch)
    pw.enqueue(conn, good)
    for _ in range(2):  # the 10% retry reserve may push one good file to a second run
        pw.run_once(conn, limit=limit, fetch=fetch)
    done = conn.execute("SELECT COUNT(*) FROM files WHERE status='done'").fetchone()[0]
    assert done == len(good)


def test_failed_file_is_retried_despite_pending_backlog(tmp_path):
    conn = config.connect(":memory:")
    index = tmp_path / "empty_index.txt"
    index.write_text("")
    pw.enqueue(conn, [("a/1/profiles/flaky.nc", "20260101000000")])
    conn.execute("UPDATE files SET status='failed'")
    conn.commit()
    pw.enqueue(conn, [(f"a/1/profiles/new{i}.nc", "20260102000000") for i in range(50)])
    pw.run_once(conn, limit=10,
                fetch=lambda f: index if f == config.INDEX_NAME else FIX / "D1902181_273.nc")
    status = conn.execute("SELECT status FROM files WHERE file LIKE '%flaky.nc'").fetchone()[0]
    assert status == "done"
