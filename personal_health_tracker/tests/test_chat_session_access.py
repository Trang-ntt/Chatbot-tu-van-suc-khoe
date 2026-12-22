import bcrypt
from fastapi.testclient import TestClient

from app import db
from app.main import app


def _make_user(conn, username):
    return conn.execute(
        "INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
        (username, bcrypt.hashpw(b"Password123!", bcrypt.gensalt()).decode(), "user"),
    ).lastrowid


def _auth(client, username):
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "Password123!"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def _create_profile(conn, user_id):
    conn.execute(
        "INSERT INTO profiles(user_id,birth_date,sex) VALUES(?,?,?)",
        (user_id, "2000-01-01", "Nữ"),
    )


def test_personal_chat_history_is_restorable_only_by_owner(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "session-owner.db"))
    db.init_db()
    with db.connect() as conn:
        owner_id = _make_user(conn, "session_owner")
        other_id = _make_user(conn, "session_other")
        _create_profile(conn, owner_id)
        _create_profile(conn, other_id)

    with TestClient(app) as client:
        owner = _auth(client, "session_owner")
        other = _auth(client, "session_other")
        started = client.post("/api/assistant/start", headers=owner)
        assert started.status_code == 200, started.text
        session_id = started.json()["session_id"]

        sent = client.post(
            "/api/assistant/message",
            headers=owner,
            json={"session_id": session_id, "message": "Tôi bị sốt và ho"},
        )
        assert sent.status_code == 200, sent.text

        restored = client.get(
            f"/api/assistant/sessions/{session_id}", headers=owner
        )
        assert restored.status_code == 200, restored.text
        history = restored.json()
        assert history["session_id"] == session_id
        assert history["message_count"] if "message_count" in history else len(history["messages"]) == 2
        assert history["messages"][0]["content"] == "Tôi bị sốt và ho"
        assert history["messages"][1]["role"] == "assistant"

        denied = client.get(
            f"/api/assistant/sessions/{session_id}", headers=other
        )
        assert denied.status_code == 404

        listed_by_other = client.get("/api/assistant/sessions", headers=other)
        assert listed_by_other.status_code == 200, listed_by_other.text
        assert all(item["session_id"] != session_id for item in listed_by_other.json())


def test_guest_and_personal_session_endpoints_cannot_cross_access(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "guest-personal-isolation.db"))
    db.init_db()
    with db.connect() as conn:
        user_id = _make_user(conn, "session_user")
        _create_profile(conn, user_id)

    with TestClient(app) as client:
        headers = _auth(client, "session_user")
        personal = client.post("/api/assistant/start", headers=headers)
        assert personal.status_code == 200, personal.text
        personal_id = personal.json()["session_id"]

        guest_access = client.post(
            "/api/symptoms/message",
            json={"session_id": personal_id, "message": "Tôi bị đau đầu"},
        )
        assert guest_access.status_code == 404

        guest = client.post(
            "/api/symptoms/start",
            json={"age": 24, "sex": "Nữ"},
        )
        assert guest.status_code == 200, guest.text
        guest_id = guest.json()["session_id"]

        personal_access = client.get(
            f"/api/assistant/sessions/{guest_id}", headers=headers
        )
        assert personal_access.status_code == 404
