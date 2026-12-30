import json

import pytest

import config
import export
import service


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    """Two profiles inside arabian_sea 2022 (one delayed mode) and one outside the area."""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "argo.db")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    conn = config.connect()
    for pid, mode, lat, temp in (("1_1_A", "D", 15.0, 11.0), ("2_1_A", "R", 16.0, 13.0), ("3_1_A", "R", -40.0, 2.0)):
        conn.execute("INSERT INTO profiles VALUES(?,?,1,'A',?,'2022-06-01T00:00:00Z',?,65.0,'1','f','1')",
                     (pid, pid.split("_")[0], mode, lat))
        conn.execute("INSERT INTO levels(profile_id,prof,level,pres,temp,temp_qc,temp_adj,temp_adj_qc,pres_adj) "
                     "VALUES(?,0,0,500,?,'1',?,'1',500)", (pid, temp, temp))
    conn.execute("INSERT INTO meta VALUES('backfill:arabian_sea:2022',?)",
                 (json.dumps({"matched": 2, "done": 2, "failed": 0}),))
    conn.commit()
    conn.close()


def test_export_writes_small_json_that_matches_service(loaded, tmp_path):
    out = tmp_path / "out"
    summary = export.export(out)
    assert summary["areas_years"] == [("arabian_sea", 2022)]
    assert summary["bytes"] < export.MAX_BYTES
    stats = json.loads((out / "stats.json").read_text())
    june = stats["arabian_sea"]["2022"]["temp"]["500"]["6"]
    expected = service.query_stats("temp", 500, "arabian_sea", "2022-06-01", "2022-06-30")
    assert june == {"mean": expected["value"], "n": expected["n_profiles"]}
    assert "1" not in stats["arabian_sea"]["2022"]["temp"]["500"]  # empty months are left out
    status = json.loads((out / "status.json").read_text())
    assert status["profiles"] == 3
    anomalies = json.loads((out / "anomalies.json").read_text())
    assert set(anomalies["arabian_sea"]["2022"]) <= {"rule", "forest"}


def test_export_skips_years_that_are_not_loaded(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "argo.db")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    export.export(tmp_path / "out")
    assert json.loads((tmp_path / "out" / "stats.json").read_text())["_depths_dbar"]
    assert export.loaded_years() == []
