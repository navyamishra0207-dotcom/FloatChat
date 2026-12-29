import config
import ml_interface


def add(conn, pid, temp, psal=35.0, level=0, platform=None, temp_qc="1", psal_qc="1", prof=0):
    conn.execute("INSERT OR IGNORE INTO profiles VALUES(?,?,1,'A','D',NULL,15,65,'1','f','d')",
                 (pid, platform or pid))
    conn.execute(
        "INSERT INTO levels(profile_id,prof,level,pres,temp,psal,temp_adj_qc,psal_adj_qc) "
        "VALUES(?,?,?,5,?,?,?,?)", (pid, prof, level, temp, psal, temp_qc, psal_qc))


def make_db():
    """40 delayed-mode floats in one cell; p00 has a bad temp, p01 a bad psal."""
    conn = config.connect(":memory:")
    for i in range(40):
        add(conn, f"p{i:02d}", 45.0 if i == 0 else 20 + i % 5 * 0.1,
            30.0 if i == 1 else 35 + i % 5 * 0.01,
            temp_qc="4" if i == 0 else "1", psal_qc="4" if i == 1 else "1")
    conn.commit()
    return conn


def rows(conn):
    return conn.execute("SELECT * FROM anomalies ORDER BY 1,2,3").fetchall()


def test_detect_is_idempotent_and_ignores_qc():
    conn = make_db()
    assert ml_interface.detect(conn) == 2
    first = rows(conn)
    assert [r[:4] for r in first] == [("p00", 0, 0, "temp"), ("p01", 0, 0, "psal")]
    conn.execute("UPDATE levels SET temp_qc='9', psal_qc='9', temp_adj_qc='9', psal_adj_qc='9'")
    conn.execute("UPDATE profiles SET position_qc='9'")
    conn.commit()
    assert ml_interface.detect(conn) == 2 and rows(conn) == first


def test_small_group_is_not_flagged():
    conn = make_db()
    conn.execute("DELETE FROM levels WHERE profile_id >= 'p29'")
    conn.commit()
    assert ml_interface.detect(conn) == 0


def test_evaluate():
    conn = make_db()
    perfect = {"tp": 1, "fp": 0, "fn": 0, "unscored": 0, "precision": 1.0, "recall": 1.0}
    assert ml_interface.evaluate(conn) == {"temp": perfect, "psal": perfect}
    conn.execute("UPDATE profiles SET data_mode='R'")
    assert ml_interface.evaluate(conn)["temp"]["precision"] is None


def test_one_dense_float_cannot_define_normal():
    conn = make_db()
    for level in range(1, 500):
        add(conn, "dense", 25.0, level=level, temp_qc="4")
    add(conn, "dense", 25.0, prof=1, level=1, temp_qc="4")  # same level number, other prof
    conn.commit()
    ml_interface.detect(conn)
    found = conn.execute("SELECT profile_id, prof FROM anomalies WHERE variable='temp'").fetchall()
    # The dense float is the outlier; the 39 normal floats are not.
    assert sum(r[0] == "dense" for r in found) == 500 and len(found) == 501
    assert ("dense", 1) in found


def test_too_few_platforms_is_unscored():
    conn = config.connect(":memory:")
    for i in range(config.MIN_PLATFORMS - 1):
        for level in range(20):
            add(conn, f"p{i}", 20.0 if i else 90.0, level=level, temp_qc="4")
    conn.commit()
    assert ml_interface.detect(conn) == 0
    result = ml_interface.evaluate(conn)["temp"]
    assert (result["fn"], result["unscored"]) == (0, 80)


def test_injected_is_deterministic_and_leaves_conn_alone():
    conn = make_db()
    before = list(conn.iterdump())
    result = ml_interface.evaluate_injected(conn, n=5, seed=1)
    assert result == ml_interface.evaluate_injected(conn, n=5, seed=1)
    assert result == {"injected": 5, "found": 5, "recall": 1.0}
    assert list(conn.iterdump()) == before


def test_explain():
    text = ml_interface.explain({"profile_id": "p00", "level": 0, "variable": "temp",
                                 "value": 45.0, "pres": 5.0, "score": 42.0})
    assert "p00" in text and "45.000" in text


def test_injected_without_scoreable_values_and_null_rows():
    conn = config.connect(":memory:")
    add(conn, "only", 20.0)
    add(conn, "only", None, None, level=1)
    conn.commit()
    assert ml_interface.evaluate_injected(conn) == {"injected": 0, "found": 0, "recall": None}
    conn = make_db()
    add(conn, "p00", None, None, level=1)
    conn.commit()
    assert ml_interface.detect(conn) == 2
    assert ml_interface.evaluate(conn)["temp"]["unscored"] == 0
    assert ml_interface.evaluate_injected(conn, n=1000)["injected"] == 78


def test_variation_inside_floats_is_not_flagged():
    """Float medians agree exactly, but every float ranges over several degrees."""
    conn = config.connect(":memory:")
    for i in range(10):
        for level, temp in enumerate((18.0, 20.0, 22.0)):
            add(conn, f"p{i}", temp, level=level)
    add(conn, "p0", 45.0, level=3)
    conn.commit()
    assert ml_interface.detect(conn) == 1
