import http.client
import json
import threading

import pytest

import app
import config

EVIL = "<img src=x onerror=alert(1)>"


def add(conn, pid, lat, lon, qc):
    conn.execute("INSERT INTO profiles VALUES (?,?,1,'A','R','2026-01-01T00:00:00Z',?,?,'1','f','d')",
                 (pid, pid, lat, lon))
    for level, flag in enumerate(qc):
        conn.execute("INSERT INTO levels(profile_id,prof,level,pres,temp,psal,temp_qc) VALUES (?,0,?,?,?,35.0,?)",
                     (pid, level, 10.0 * level, 20.0 + level, flag))
    conn.commit()


@pytest.fixture
def served(tmp_path):
    db = tmp_path / "t.db"
    conn = config.connect(db)
    add(conn, "1_1_A", 12.5, 65.0, ["1", "4", None])
    add(conn, EVIL, -0.5, -0.5, ["1"])
    # same profile and level number in a second N_PROF slot, with its own values
    conn.execute("INSERT INTO levels(profile_id,prof,level,pres,temp,psal) VALUES ('1_1_A',1,1,11.0,99.0,35.0)")
    conn.executemany("INSERT INTO anomalies VALUES (?,?,?,?,?)",
                     [("1_1_A", 0, 1, "temp", 9.0), ("1_1_A", 1, 1, "temp", 8.0),
                      ("1_1_A", 0, 0, "psal", 7.0), (EVIL, 0, 0, "temp", 6.0)])
    conn.commit()
    server = app.make_server(db, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    yield server, client, conn
    client.close()
    server.shutdown()
    server.server_close()
    conn.close()


def get(client, path):
    client.request("GET", path)
    r = client.getresponse()
    return r.status, r.getheader("Content-Type"), r.read()


def test_api_over_one_keepalive_connection(served):
    server, client, conn = served
    status, _, body = get(client, "/api/summary")
    sock = client.sock
    s = json.loads(body)
    assert status == 200
    assert (s["profiles"], s["levels"], s["rejects"], s["anomalies"]) == (2, 5, 0, 4)
    assert s["temp_qc"] == {"1": 2, "4": 1, "none": 2}
    assert s["regions"] == [{"region": "10N 60E", "profiles": 1, "anomalies": 3},
                            {"region": "10S 10W", "profiles": 1, "anomalies": 1}]
    rows = json.loads(get(client, "/api/anomalies?x=1")[2])
    assert [r["score"] for r in rows] == [9.0, 8.0, 7.0, 6.0]
    assert [r["prof"] for r in rows] == [0, 1, 0, 0]
    assert [r["value"] for r in rows] == [21.0, 99.0, 35.0, 20.0]
    assert set(rows[0]) == {"profile_id", "prof", "level", "variable", "score", "value", "pres",
                            "latitude", "longitude", "time"}
    assert get(client, "/")[2] == config.WEB_PAGE.read_bytes()
    assert json.loads(get(client, "/health")[2])["status"] == "ok"
    assert get(client, "/../config.py")[0] == 404
    assert client.sock is sock


def test_snapshot_only_changes_on_refresh(served):
    server, client, conn = served
    add(conn, "2_1_A", 1.0, 1.0, ["1"])
    assert json.loads(get(client, "/api/summary")[2])["profiles"] == 2
    server.refresh()
    assert json.loads(get(client, "/api/summary")[2])["profiles"] == 3


def test_updated_is_last_ingest(served):
    server, client, conn = served
    assert json.loads(get(client, "/api/summary")[2])["updated"] is None
    conn.execute("INSERT INTO meta VALUES ('last_ingest', '2026-12-26T00:00:00Z')")
    conn.commit()
    server.refresh()
    assert json.loads(get(client, "/api/summary")[2])["updated"] == "2026-12-26T00:00:00Z"


def test_head_health(served):
    _, client, _ = served
    client.request("HEAD", "/health")
    r = client.getresponse()
    assert (r.status, r.read()) == (200, b"")
    assert int(r.getheader("Content-Length")) > 0
    assert get(client, "/health")[0] == 200  # no stray body left on the connection


def test_page_is_self_contained_and_safe():
    page = config.WEB_PAGE.read_text()
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "http://", "https://"):
        assert banned not in page
