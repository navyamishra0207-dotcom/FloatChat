"""Tester 2: order and version edge cases. A failing test is a finding."""
import itertools
import shutil
from pathlib import Path

import netCDF4
import pytest

import config
import pipeline_worker as pw

SRC = Path(__file__).parent / "fixtures" / "R1901614_039.nc"


def variant(path, mode=None, cycle=None, no_pres=False):
    shutil.copy(SRC, path)
    with netCDF4.Dataset(path, "a") as ds:
        ds.set_auto_mask(False)
        if mode:
            ds["DATA_MODE"][0] = mode.encode()
        if cycle:
            ds["CYCLE_NUMBER"][0] = cycle
        if no_pres:
            ds["PRES"][0] = ds["PRES"]._FillValue
    return path


def db(*steps):
    conn = config.connect(":memory:")
    for path, file, date in steps:
        pw.enqueue(conn, [(file, date)])
        pw.process_file(conn, path, file, date)
    return conn


def test_realtime_and_delayed_any_order(tmp_path):
    steps = [
        (variant(tmp_path / "r.nc"), "a/1/profiles/R1.nc", "20260103000000"),
        (variant(tmp_path / "d.nc", mode="D"), "a/1/profiles/D1.nc", "20260101000000"),
        (variant(tmp_path / "a.nc", mode="A"), "a/1/profiles/A1.nc", "20260102000000"),
    ]
    sums = set()
    for order in itertools.permutations(steps):
        conn = db(*order, *order)
        sums.add(pw.checksum(conn))
        assert conn.execute("SELECT data_mode FROM profiles").fetchall() == [("D",)]
    # rejects are per source file, so every order must give one checksum
    assert len(sums) == 1


def test_reissued_file_matches_fresh_ingest(tmp_path):
    """An updated file that is re-ingested must leave what a fresh database would hold."""
    old = (variant(tmp_path / "old.nc"), "a/1/profiles/R1.nc", "20260101000000")
    new = (variant(tmp_path / "new.nc", cycle=999), "a/1/profiles/R1.nc", "20260102000000")
    assert pw.checksum(db(old, new)) == pw.checksum(db(new))


def test_unusable_reissue_keeps_last_good_data(tmp_path):
    old = (variant(tmp_path / "old.nc"), "a/1/profiles/R1.nc", "20260101000000")
    new = (variant(tmp_path / "new.nc", no_pres=True), "a/1/profiles/R1.nc", "20260102000000")
    # every profile's pressure must go, or a secondary profile still makes the file usable
    with netCDF4.Dataset(new[0], "a") as ds:
        ds.set_auto_mask(False)
        ds["PRES"][:] = ds["PRES"]._FillValue
    conn, good = db(old, new), db(old)
    for table in ("profiles", "levels"):
        query = f"SELECT * FROM {table} ORDER BY 1, 2, 3"
        assert conn.execute(query).fetchall() == good.execute(query).fetchall()
    assert conn.execute("SELECT status FROM files").fetchone()[0] == "failed"
    assert conn.execute("SELECT COUNT(*) FROM rejects").fetchone()[0] > 0
