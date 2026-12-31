import json

import pytest

import config
import export
import service

# (profile_id, data_mode, latitude, month, [(pres, temp, temp_qc, temp_adj, temp_adj_qc)])
PROFILES = (
    ("1_1_A", "D", 15.0, 6, [(0.0, 29.0, "1", 28.5, "1"), (98.0, 99.0, "1", 20.0, "1"), (510.0, 12.0, "1", 12.1, "1")]),
    ("2_1_A", "R", 16.0, 6, [(2.0, 30.0, "1", None, None), (101.0, 77.0, "4", None, None), (104.0, 21.0, "2", None, None),
                              (505.0, 13.0, "1", None, None)]),
    ("3_1_A", "R", 17.0, 7, [(99.0, 22.5, "1", None, None), (1000.0, 5.0, "1", None, None)]),
    ("4_1_A", "A", 18.0, 7, [(100.0, 25.0, "1", 23.0, "1"), (97.0, 24.0, "1", 24.0, "3")]),
    ("5_1_A", "R", -40.0, 6, [(100.0, 2.0, "1", None, None)]),  # outside the area
    ("6_1_A", "R", 15.0, 6, [(100.0, 50.0, "4", None, None)]),  # only bad readings
)


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "argo.db")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    conn = config.connect()
    for pid, mode, lat, month, levels in PROFILES:
        conn.execute("INSERT INTO profiles VALUES(?,?,1,'A',?,?,?,65.0,'1','f','1')",
                     (pid, pid.split("_")[0], mode, f"2022-{month:02d}-10T00:00:00Z", lat))
        for i, (pres, temp, qc, adj, adj_qc) in enumerate(levels):
            conn.execute("INSERT INTO levels(profile_id,prof,level,pres,temp,temp_qc,temp_adj,temp_adj_qc,pres_adj) "
                         "VALUES(?,0,?,?,?,?,?,?,?)", (pid, i, pres, temp, qc, adj, adj_qc, adj and pres))
    conn.execute("INSERT INTO meta VALUES('backfill:arabian_sea:2022',?)",
                 (json.dumps({"matched": 5, "done": 5, "failed": 0}),))
    conn.execute("INSERT INTO meta VALUES('backfill:arabian_sea:2021',?)",
                 (json.dumps({"matched": 10, "done": 5, "failed": 5}),))  # under 92%: not served
    conn.commit()
    conn.close()


def test_export_matches_service_for_every_depth_month_and_statistic(loaded, tmp_path):
    out = tmp_path / "out"
    summary = export.export(out)
    assert summary["areas_years"] == [("arabian_sea", 2022)]
    assert summary["bytes"] < export.MAX_BYTES
    temp = json.loads((out / "stats.json").read_text())["arabian_sea"]["2022"]["temp"]
    checked = 0
    for depth in export.DEPTHS:
        for month, last in ((6, 30), (7, 31), (8, 31)):
            for statistic in export.STATS:
                try:
                    want = service.query_stats("temp", depth, "arabian_sea", f"2022-{month:02d}-01",
                                               f"2022-{month:02d}-{last}", statistic)
                except service.Refused:
                    assert str(month) not in temp.get(str(depth), {})
                    continue
                cell = temp[str(depth)][str(month)]
                assert cell[statistic] == want["value"], (depth, month, statistic)
                assert cell["n"] == want["n_profiles"]
                checked += 1
    assert checked >= 20


def test_export_skips_unloaded_years_and_adds_counts(loaded, tmp_path):
    export.export(tmp_path / "out")
    status = json.loads((tmp_path / "out" / "status.json").read_text())
    assert status["profiles_by_year"] == {"arabian_sea": {"2022": 5}}
    assert "2021" not in json.loads((tmp_path / "out" / "stats.json").read_text())["arabian_sea"]
    anomalies = json.loads((tmp_path / "out" / "anomalies.json").read_text())
    assert set(anomalies["arabian_sea"]["2022"]) <= {"rule", "forest"}


def test_export_with_an_empty_database_keeps_the_published_data(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "argo.db")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "stats.json").write_text("kept")
    with pytest.raises(SystemExit):
        export.export(out)
    assert (out / "stats.json").read_text() == "kept"
    assert export.loaded_years() == []
