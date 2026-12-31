"""Offline checks for pipeline_worker on the fixtures."""
import io
import urllib.request

import netCDF4
import pytest

import config
import pipeline_worker as pw

FIX = config.ROOT / "fixtures"
INDEX = (FIX / "index_sample.txt").read_text()


def fetch(file):
    return FIX / ("index_sample.txt" if file == config.INDEX_NAME else file.rsplit("/", 1)[1])


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_parse_index_drops_bad_lines():
    bad = "".join(
        f"{f},d,0,0,A,1,AO,20260101000000\n"
        for f in ("../../etc/passwd", "/a/1/profiles/x.nc", "aoml/1/profiles/../../x.nc", "http://h/1/profiles/x.nc")
    )
    assert len(pw.parse_index(INDEX + bad + "junk\n")) == 4


def test_ingest_is_idempotent():
    conn = config.connect(":memory:")
    stats = pw.run_once(conn, fetch=fetch)
    assert stats == {"queued": 4, "done": 4, "failed": 0, "rejected": stats["rejected"]}
    first = pw.checksum(conn)
    assert count(conn, "profiles") == 4
    assert count(conn, "levels") / (count(conn, "levels") + count(conn, "rejects")) > 0.92
    assert pw.run_once(conn, fetch=fetch) == {"queued": 0, "done": 0, "failed": 0, "rejected": 0}
    for file, date_update in pw.parse_index(INDEX):
        pw.process_file(conn, fetch(file), file, date_update)
    assert pw.checksum(conn) == first
    assert conn.execute("SELECT COUNT(DISTINCT prof) FROM levels").fetchone()[0] > 1


def test_bad_file_is_retried_and_does_not_stop_run(tmp_path):
    bad = tmp_path / "bad.nc"
    bad.write_bytes(b"not netcdf")
    conn = config.connect(":memory:")

    def broken(file):
        return bad if file.endswith("R1901614_039.nc") else fetch(file)

    stats = pw.run_once(conn, fetch=broken)
    assert (stats["done"], stats["failed"]) == (3, 1)
    assert pw.run_once(conn, fetch=fetch)["done"] == 1


def test_rank_and_date():
    conn = config.connect(":memory:")
    delayed = FIX / "D1902181_273.nc"
    pw.process_file(conn, delayed, "a/1/profiles/D.nc", "20260102000000")
    pw.process_file(conn, delayed, "a/1/profiles/old.nc", "20260101000000")
    assert conn.execute("SELECT source_file FROM profiles").fetchone()[0] == "a/1/profiles/D.nc"


def test_rejects_and_outliers(tmp_path):
    path = tmp_path / "x.nc"
    path.write_bytes((FIX / "D1902181_273.nc").read_bytes())
    with netCDF4.Dataset(path, "a") as ds:
        ds.set_auto_mask(False)
        ds["PRES"][0, 1] = 99999.0
        ds["TEMP"][0, 2] = 99999.0
        ds["PSAL"][0, 2] = 99999.0
        ds["TEMP"][0, 3] = 77.0  # above valid_max, must survive
    _, levels, rejects = pw.parse_profile(path)
    assert [r[:2] for r in rejects] == [(0, 1)]
    bare = next(r for r in levels if (r["prof"], r["level"]) == (0, 2))
    assert (bare["temp"], bare["psal"]) == (None, None) and bare["pres"] is not None
    assert next(r for r in levels if (r["prof"], r["level"]) == (0, 3))["temp"] == 77.0


def test_truncated_download_leaves_nothing(tmp_path, monkeypatch):
    class Short(io.BytesIO):
        headers = {"Content-Length": "10"}

        def geturl(self):
            return config.BASE_URL + "/x"

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(pw, "open_url", lambda *a, **k: Short(b"abc"))
    with pytest.raises(IOError):
        pw.download("a/1/profiles/x.nc")
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
    with pytest.raises(ValueError):
        pw.download("../x.nc")


def test_queue_is_newest_first_with_retry_share():
    conn = config.connect(":memory:")
    old = [(f"a/1/profiles/f{i}.nc", "20250101000000") for i in range(5)]
    pw.enqueue(conn, old)
    conn.execute("UPDATE files SET status='failed'")
    pw.enqueue(conn, [(f"a/1/profiles/p{i:02}.nc", f"202601{i + 1:02}000000") for i in range(20)])
    seen = []

    def down(file):
        if file != config.INDEX_NAME:
            seen.append(file)
        raise OSError("down")

    pw.run_once(conn, limit=10, fetch=down)
    assert [f.split("/")[-1] for f in seen[:9]] == [f"p{i:02}.nc" for i in range(19, 10, -1)]
    assert len(seen) == 10 and "/f" in seen[9]


def test_last_ingest_needs_a_success():
    conn = config.connect(":memory:")

    def only_index(file):
        if file != config.INDEX_NAME:
            raise OSError("down")
        return fetch(file)

    pw.run_once(conn, fetch=only_index)
    assert count(conn, "meta") == 0
    pw.run_once(conn, fetch=fetch)
    assert count(conn, "meta") == 1


def test_offhost_redirect_is_refused_before_it_is_followed():
    with pytest.raises(IOError):
        pw.SameHostRedirect().redirect_request(None, None, 302, "", {}, "https://example.com/x")


def test_oversized_file_is_rejected(monkeypatch):
    monkeypatch.setattr(pw, "MAX_CELLS", 10)
    path = sorted((config.ROOT / "fixtures").glob("R*.nc"))[0]
    assert pw.parse_profile(path) == (None, [], [(-1, -1, "too large")])


def test_download_retries_a_refused_connection(tmp_path, monkeypatch):
    import urllib.error
    calls = []

    def flaky(file):
        calls.append(file)
        if len(calls) < 3:
            raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
        return "ok"

    monkeypatch.setattr(pw, "download_once", flaky)
    monkeypatch.setattr(pw.time, "sleep", lambda s: None)
    assert pw.download("a/1/profiles/x.nc") == "ok" and len(calls) == 3


def test_download_does_not_retry_a_missing_file(monkeypatch):
    import urllib.error
    calls = []

    def missing(file):
        calls.append(file)
        raise urllib.error.HTTPError("u", 404, "Not Found", None, None)

    monkeypatch.setattr(pw, "download_once", missing)
    monkeypatch.setattr(pw.time, "sleep", lambda s: None)
    with pytest.raises(urllib.error.HTTPError):
        pw.download("a/1/profiles/x.nc")
    assert len(calls) == 1


def test_download_gives_up_after_the_last_retry(monkeypatch):
    import urllib.error
    calls = []

    def refused(file):
        calls.append(file)
        raise ConnectionRefusedError("no")

    monkeypatch.setattr(pw, "download_once", refused)
    monkeypatch.setattr(pw.time, "sleep", lambda s: None)
    with pytest.raises(ConnectionRefusedError):
        pw.download("a/1/profiles/x.nc")
    assert len(calls) == len(pw.RETRY_DELAYS) + 1

