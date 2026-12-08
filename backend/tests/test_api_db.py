import pytest
from fastapi.testclient import TestClient

from app.core import database as dbm
from app.core.config import settings


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    try:
        monkeypatch.setattr(settings, "data_dir", tmp_path)
    except Exception:
        object.__setattr__(settings, "data_dir", tmp_path)
    dbm.init_db()
    return tmp_path


def test_db_run_events_roundtrip(temp_db):
    dbm.create_run("r1", "pallets/click", "a" * 40, {"k": 1})
    dbm.add_event("r1", "info", "hello", 3, {"x": 1})
    dbm.add_event("r1", "warning", "again", 3)
    ev = dbm.list_events("r1")
    assert [e["message"] for e in ev] == ["hello", "again"]
    assert dbm.list_events("r1", after_id=ev[0]["id"])[0]["message"] == "again"
    assert dbm.get_run("r1")["repo"] == "pallets/click"


def test_api_health_and_empty_runs(temp_db):
    from app.main import app
    c = TestClient(app)
    assert c.get("/api/health").status_code == 200
    assert c.get("/api/pipeline/runs").json()["runs"] == []
    assert c.get("/api/validation/certificates").status_code in (200, 404)
    assert c.get("/api/pipeline/runs/nope").status_code == 404


def test_read_only_mode_refuses_to_start_runs(temp_db, monkeypatch):
    from app.main import app
    monkeypatch.setattr(settings, "read_only", True)
    c = TestClient(app)
    assert c.get("/api/health").json()["read_only"] is True
    assert c.post("/api/pipeline/runs", json={"repository": "pallets/click"}).status_code == 403
    assert c.get("/api/pipeline/runs").json()["runs"] == []
    assert c.get("/api/does-not-exist").status_code == 404
