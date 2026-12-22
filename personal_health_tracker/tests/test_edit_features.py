import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

PASSWORD = "Edit-test-123"
METRIC = {"metric": "weight", "value": 60, "unit": "kg", "measured_at": "2026-12-01T08:00:00+07:00"}
REMINDER = {"reminder_type": "measure", "title": "Đo cân", "due_at": "2099-01-01T08:00:00+07:00"}
VISIT = {"specialty": "Nội tổng quát", "preferred_at": "2099-01-01T08:00:00+07:00", "reason": "Khám định kỳ", "location": "Phòng khám A"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "edit.db"))
    db.init_db()
    with TestClient(app) as c:
        yield c


def login(client, name, password=PASSWORD):
    client.post("/api/auth/register", json={"username": name, "password": PASSWORD})
    r = client.post("/api/auth/login", json={"username": name, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.mark.parametrize("path,original,change,field", [
    ("/api/metrics", METRIC, {"value": 65}, "value"),
    ("/api/reminders", REMINDER, {"title": "Đo huyết áp"}, "title"),
    ("/api/appointments", VISIT, {"reason": "Tái khám"}, "reason"),
])
def test_owner_can_edit_and_others_cannot(client, path, original, change, field):
    owner, other = login(client, "owner1"), login(client, "other1")
    item = client.post(path, headers=owner, json=original).json()["id"]
    new = {**original, **change}
    assert client.put(f"{path}/{item}", headers=other, json=new).status_code == 404
    assert client.put(f"{path}/{item}", json=new).status_code == 401
    r = client.put(f"{path}/{item}", headers=owner, json=new)
    assert r.status_code == 200, r.text
    rows = client.get(path, headers=owner).json()
    assert len(rows) == 1 and rows[0][field] == change[field]


def test_edit_validation_keeps_old_data(client):
    h = login(client, "owner2")
    item = client.post("/api/metrics", headers=h, json=METRIC).json()["id"]
    for bad in ({"value": -1}, {"unit": " "}, {"metric": "x"}, {"measured_at": "hôm qua"}):
        assert client.put(f"/api/metrics/{item}", headers=h, json={**METRIC, **bad}).status_code in (400, 422)
    assert client.get("/api/metrics", headers=h).json()[0]["value"] == 60


def test_editing_metric_recalculates_alerts(client):
    h = login(client, "owner3")
    client.post("/api/metrics", headers=h, json=METRIC)
    later = {**METRIC, "value": 120, "measured_at": "2026-12-02T08:00:00+07:00"}
    item = client.post("/api/metrics", headers=h, json=later).json()["id"]
    assert client.get("/api/alerts", headers=h).json()
    client.put(f"/api/metrics/{item}", headers=h, json={**later, "value": 61})
    assert not client.get("/api/alerts", headers=h).json()


def test_password_change_revokes_old_token_and_email_updates(client):
    h = login(client, "owner4")
    assert client.put("/api/account", headers=h, json={"email": "sai"}).status_code == 400
    assert client.put("/api/account", headers=h, json={"email": "a@example.com"}).status_code == 200
    assert client.get("/api/me", headers=h).json()["email"] == "a@example.com"
    body = {"current_password": "Wrong-pass-1", "new_password": "New-pass-456"}
    assert client.put("/api/account/password", headers=h, json=body).status_code == 400
    body["current_password"] = PASSWORD
    assert client.put("/api/account/password", headers=h, json=body).status_code == 200
    assert client.get("/api/me", headers=h).status_code == 401
    assert client.get("/api/me", headers=login(client, "owner4", "New-pass-456")).status_code == 200


def test_share_scope_and_expiry(client):
    owner, other = login(client, "owner5"), login(client, "other5")
    login(client, "viewer5")
    with db.connect() as conn:
        conn.execute("UPDATE users SET role='viewer' WHERE username='viewer5'")
    viewer = login(client, "viewer5")
    client.post("/api/shares", headers=owner, json={"viewer_username": "viewer5", "consent": True})
    share = client.get("/api/shares", headers=owner).json()[0]
    url = f"/api/shares/{share['id']}"
    update = {"scope": "profile_and_metrics", "expires_at": "2099-01-01T00:00:00Z"}
    assert client.put(url, headers=other, json=update).status_code == 404
    assert client.put(url, headers=owner, json={**update, "expires_at": "2000-01-01T00:00:00Z"}).status_code == 400
    assert client.put(url, headers=owner, json=update).status_code == 200
    profile = f"/api/shared/{share['owner_id']}/profile"
    assert client.get(profile, headers=viewer).status_code == 200
    with db.connect() as conn:
        conn.execute("UPDATE shares SET expires_at='2000-01-01 00:00:00'")
    assert client.get(profile, headers=viewer).status_code == 403
    assert client.get(f"/api/shared/{share['owner_id']}/metrics", headers=viewer).status_code == 403
    assert client.get("/api/shared/mine", headers=viewer).json() == []


def test_report_filters(client):
    h = login(client, "owner6")
    client.post("/api/metrics", headers=h, json=METRIC)
    for kind in ("xlsx", "pdf"):
        url = f"/api/reports/export.{kind}"
        assert client.get(url + "?metric=weight&from_date=2026-12-01&to_date=2026-12-31", headers=h).status_code == 200
        assert client.get(url + "?from_date=2026-12-31&to_date=2026-12-01", headers=h).status_code == 400


def test_old_database_is_migrated(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "old.db"))
    with db.connect() as conn:
        conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT, role TEXT, created_at TEXT, active INTEGER DEFAULT 1)")
        conn.execute("INSERT INTO users(username,password_hash,role) VALUES('cu','x','user')")
    db.init_db()
    db.init_db()
    with db.connect() as conn:
        row = conn.execute("SELECT username,email,token_version FROM users").fetchone()
    assert tuple(row) == ("cu", "", 0)


def test_repeated_wrong_password_is_throttled(client):
    login(client, "owner7")
    bad = {"username": "owner7", "password": "Wrong-pass-1"}
    codes = [client.post("/api/auth/login", json=bad).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]


def test_backup_and_restore(client, tmp_path):
    from scripts.backup_db import copy_database
    h = login(client, "owner8")
    client.post("/api/metrics", headers=h, json=METRIC)
    saved = str(tmp_path / "backup.db")
    copy_database(db.DB_PATH, saved)
    client.delete(f"/api/metrics/{client.get('/api/metrics', headers=h).json()[0]['id']}", headers=h)
    copy_database(saved, db.DB_PATH)
    assert len(client.get("/api/metrics", headers=h).json()) == 1


def test_navigation_ids_do_not_overwrite_content():
    import re
    from pathlib import Path
    page = Path("app/static/index.html").read_text(encoding="utf-8")
    nav_ids = re.findall(r"\['[^'\[\]]*','(card-[a-z]+)'\]", page)
    assert {"card-history", "card-reminders", "card-alerts", "card-shares"} <= set(nav_ids)


def test_clearing_profile_only_affects_owner_and_keeps_metrics(client):
    owner, other = login(client, "owner9"), login(client, "other9")
    for h in (owner, other):
        client.put("/api/profile", headers=h, json={"full_name": "Tên thử", "height_cm": 165})
    client.post("/api/metrics", headers=owner, json=METRIC)
    assert client.delete("/api/profile").status_code == 401
    assert client.delete("/api/profile", headers=owner).status_code == 200
    assert client.get("/api/profile", headers=owner).json()["full_name"] == ""
    assert client.get("/api/profile", headers=other).json()["full_name"] == "Tên thử"
    assert len(client.get("/api/metrics", headers=owner).json()) == 1
