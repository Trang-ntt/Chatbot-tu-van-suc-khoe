import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

VISIT = {"specialty": "Tim mạch", "preferred_at": "2099-01-01T08:00:00+07:00", "reason": "Khám định kỳ"}


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "visit.db"))
    db.init_db()
    with TestClient(app) as client:
        account = {"username": "visituser", "password": "Visit-test-123"}
        client.post("/api/auth/register", json=account)
        token = client.post("/api/auth/login", json=account).json()["access_token"]
        yield client, {"Authorization": "Bearer " + token}


@pytest.mark.parametrize("extra", [
    {"doctor_name": "BS An"},
    {"location": "Phòng khám A"},
    {"doctor_name": "BS An", "location": "Phòng khám A"},
])
def test_doctor_or_location_is_enough(session, extra):
    client, headers = session
    created = client.post("/api/appointments", headers=headers, json={**VISIT, **extra})
    assert created.status_code == 200, created.text
    url = f"/api/appointments/{created.json()['id']}"
    assert client.put(url, headers=headers, json={**VISIT, **extra}).status_code == 200


@pytest.mark.parametrize("extra", [{}, {"doctor_name": "  ", "location": "  "}])
def test_both_empty_is_rejected_and_old_data_kept(session, extra):
    client, headers = session
    assert client.post("/api/appointments", headers=headers, json={**VISIT, **extra}).status_code == 400
    assert client.get("/api/appointments", headers=headers).json() == []
    item = client.post("/api/appointments", headers=headers, json={**VISIT, "location": "A"}).json()["id"]
    assert client.put(f"/api/appointments/{item}", headers=headers, json={**VISIT, **extra}).status_code == 400
    assert client.get("/api/appointments", headers=headers).json()[0]["location"] == "A"
