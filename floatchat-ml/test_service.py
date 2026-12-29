import json
import threading
import urllib.error
import urllib.request

import pytest

import api
import config
import literature
import service

YEAR = {"area": "arabian_sea", "start": "2022-01-01", "end": "2022-12-31"}


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    """Two profiles inside the area (one delayed mode, one bad-flagged level) and one outside."""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "argo.db")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    conn = config.connect()
    for pid, mode, lat, levels in (
        # pid, data_mode, latitude, [(pres, temp, temp_qc, temp_adj, temp_adj_qc)]
        ("1_1_A", "D", 15.0, [(498.0, 99.0, "1", 11.0, "1"), (520.0, 50.0, "1", 50.0, "1")]),
        ("2_1_A", "R", 16.0, [(499.0, 77.0, "4", None, None), (505.0, 13.0, "1", None, None)]),
        ("3_1_A", "R", -40.0, [(500.0, 2.0, "1", None, None)]),
    ):
        conn.execute("INSERT INTO profiles VALUES(?,?,1,'A',?,'2022-06-01T00:00:00Z',?,65.0,'1','f','1')",
                     (pid, pid.split("_")[0], mode, lat))
        for i, (pres, temp, qc, adj, adj_qc) in enumerate(levels):
            conn.execute("INSERT INTO levels(profile_id,prof,level,pres,temp,temp_qc,temp_adj,temp_adj_qc,pres_adj) "
                         "VALUES(?,0,?,?,?,?,?,?,?)", (pid, i, pres, temp, qc, adj, adj_qc, adj and pres))
    conn.execute("INSERT INTO meta VALUES('backfill:arabian_sea:2022',?)",
                 (json.dumps({"matched": 2, "done": 2, "failed": 0}),))
    conn.commit()
    conn.close()


def test_uses_nearest_good_value_per_profile(loaded):
    result = service.query_stats("temp", 500, **YEAR)
    assert (result["value"], result["n_profiles"], result["n_floats"]) == (12.0, 2, 2)


@pytest.mark.parametrize("change", [
    {"area": "atlantis"}, {"start": "2021-01-01"}, {"start": "2022-13-01"}, {"end": "2021-01-01"},
    {"variable": "oxygen"}, {"statistic": "sum"}, {"depth_dbar": -1}, {"depth_dbar": "500"}, {"depth_dbar": 1500}])
def test_bad_or_unloaded_requests_are_refused(loaded, change):
    with pytest.raises(service.Refused):
        service.query_stats(**{"variable": "temp", "depth_dbar": 500, **YEAR, **change})


def test_anomalies_list_each_profile_once(loaded):
    conn = config.connect()
    conn.execute("CREATE TABLE IF NOT EXISTS model_anomalies(profile_id TEXT, prof INTEGER, level INTEGER, score REAL)")
    conn.executemany("INSERT INTO model_anomalies VALUES(?,0,?,?)", [("1_1_A", 0, 0.7), ("1_1_A", 1, 0.9), ("2_1_A", 1, 0.8)])
    conn.commit()
    conn.close()
    result = service.find_anomalies(**YEAR, detector="forest")
    assert [(a["profile_id"], a["level"], a["flagged_levels"]) for a in result["anomalies"]] == [("1_1_A", 1, 2), ("2_1_A", 1, 1)]
    assert (result["flagged_profiles"], result["total_profiles"]) == (2, 2)


def test_http_connector_checks_token_and_fields(loaded):
    server = api.make_server("127.0.0.1", 0, "secret")
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def post(body, token="secret", path="/tools/query_stats"):
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}",
                                         json.dumps(body).encode(), {"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as exc:
            return exc.code, json.load(exc)

    good = {"variable": "temp", "depth_dbar": 500, **YEAR}
    assert post(good)[1]["value"] == 12.0
    assert post(good, token="wrong")[0] == 401
    assert post({**good, "sql": "drop"})[0] == 400
    assert post({"variable": "temp"})[0] == 400
    assert post(good, path="/tools/nope")[0] == 404
    server.shutdown()


def test_literature_ingest_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    papers = tmp_path / "papers"
    papers.mkdir()
    (papers / "monsoon.txt").write_text("The southwest monsoon drives upwelling off Oman, cooling the sea surface.")
    assert literature.ingest(papers) == literature.ingest(papers)
    assert literature.search("why is the sea cooler near Oman in summer?")[0]["source"] == "monsoon.txt"
    (papers / "monsoon.txt").unlink()
    literature.ingest(papers)
    assert literature.search("upwelling") == []
