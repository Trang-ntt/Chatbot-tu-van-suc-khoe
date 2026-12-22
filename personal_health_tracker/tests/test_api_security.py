import bcrypt
from fastapi.testclient import TestClient
from app import db
from app.main import app

def make_user(conn, username, role="user", password="Password123!"):
    return conn.execute(
        "INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
        (username, bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(), role)
    ).lastrowid

def login(client, username, password="Password123!"):
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}

def test_viewer_requires_scope_and_consent_and_can_be_revoked(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    with db.connect() as conn:
        owner = make_user(conn, "owner")
        viewer = make_user(conn, "viewer", "viewer")
        conn.execute("INSERT INTO profiles(user_id,full_name) VALUES(?,?)", (owner, "Demo Owner"))
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at) VALUES(?,?,?,?,?)",
            (owner, "weight", 60.0, "kg", "2026-11-20T08:00:00+00:00")
        )
    with TestClient(app) as client:
        headers = login(client, "viewer")
        assert client.get(f"/api/shared/{owner}/metrics", headers=headers).status_code == 403
        with db.connect() as conn:
            share_id = conn.execute(
                "INSERT INTO shares(owner_id,viewer_id,scope) VALUES(?,?,?)",
                (owner, viewer, "metrics")
            ).lastrowid
        assert client.get(f"/api/shared/{owner}/metrics", headers=headers).status_code == 200
        assert client.get(f"/api/shared/{owner}/profile", headers=headers).status_code == 403
        with db.connect() as conn:
            conn.execute("UPDATE shares SET scope='profile_and_metrics' WHERE id=?", (share_id,))
        assert client.get(f"/api/shared/{owner}/profile", headers=headers).status_code == 200
        with db.connect() as conn:
            conn.execute("UPDATE shares SET revoked_at=CURRENT_TIMESTAMP WHERE id=?", (share_id,))
        assert client.get(f"/api/shared/{owner}/metrics", headers=headers).status_code == 403


def test_viewer_with_multiple_share_scopes(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "multi_share.db"))
    db.init_db()

    with db.connect() as conn:
        owner = make_user(conn, "multi_owner")
        viewer = make_user(conn, "multi_viewer", "viewer")

        conn.execute(
            "INSERT INTO profiles(user_id,full_name) VALUES(?,?)",
            (owner, "Demo Owner")
        )
        conn.execute(
            """
            INSERT INTO metrics(user_id,metric,value,unit,measured_at)
            VALUES(?,?,?,?,?)
            """,
            (owner, "weight", 60.0, "kg", "2026-11-20T08:00:00+00:00")
        )

        conn.execute(
            "INSERT INTO shares(owner_id,viewer_id,scope) VALUES(?,?,?)",
            (owner, viewer, "metrics")
        )
        conn.execute(
            "INSERT INTO shares(owner_id,viewer_id,scope) VALUES(?,?,?)",
            (owner, viewer, "profile_and_metrics")
        )

    with TestClient(app) as client:
        headers = login(client, "multi_viewer")

        metrics = client.get(
            f"/api/shared/{owner}/metrics",
            headers=headers
        )
        profile = client.get(
            f"/api/shared/{owner}/profile",
            headers=headers
        )

        assert metrics.status_code == 200, metrics.text
        assert len(metrics.json()) == 1

        assert profile.status_code == 200, profile.text
        assert profile.json()["full_name"] == "Demo Owner"


def test_blood_pressure_secondary_threshold_creates_alert(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "bp.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "patient")
    with TestClient(app) as client:
        headers = login(client, "patient")
        threshold = client.post("/api/thresholds", headers=headers, json={
            "metric": "blood_pressure", "min_value": 90, "max_value": 140,
            "min_secondary": 60, "max_secondary": 80, "sudden_change_pct": 20,
            "source_name": "WHO reference", "source_url": "https://www.who.int/",
            "context": "Demo configuration only"
        })
        assert threshold.status_code == 200, threshold.text
        saved = client.post("/api/metrics", headers=headers, json={
            "metric": "blood_pressure", "value": 120, "secondary_value": 90,
            "unit": "mmHg", "measured_at": "2026-11-20T08:00:00+00:00"
        })
        assert saved.status_code == 200, saved.text
        alerts = client.get("/api/alerts", headers=headers).json()
        assert any(a["alert_type"] == "threshold" for a in alerts)

def test_admin_can_assign_viewer_role_but_cannot_read_health_data(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "roles.db"))
    db.init_db()
    with db.connect() as conn:
        admin = make_user(conn, "admin", "admin")
        target = make_user(conn, "target")
    with TestClient(app) as client:
        headers = login(client, "admin")
        changed = client.put(f"/api/admin/users/{target}/role", headers=headers, json={"role": "viewer"})
        assert changed.status_code == 200, changed.text
        assert client.get("/api/profile", headers=headers).status_code == 403
        assert client.put(f"/api/admin/users/{admin}/role", headers=headers, json={"role": "admin"}).status_code == 400

def test_csv_import_uses_validation_and_reports_skipped_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "csv.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "csvuser")
    with TestClient(app) as client:
        headers = login(client, "csvuser")
        csv_data = (
            "metric,value,secondary_value,unit,measured_at,note\n"
            "weight,62,,kg,2026-11-20T08:00:00+00:00,synthetic\n"
            "blood_pressure,120,,mmHg,2026-11-20T08:00:00+00:00,missing diastolic\n"
        )
        response = client.post("/api/metrics/import-csv", headers=headers, files={
            "file": ("sample.csv", csv_data.encode(), "text/csv")
        })
        assert response.status_code == 200, response.text
        assert response.json() == {"inserted": 1, "skipped": 1}

def test_home_health_and_both_report_formats(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "reports.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "reportuser")
        user_id = conn.execute("SELECT id FROM users WHERE username='reportuser'").fetchone()["id"]
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at,note) VALUES(?,?,?,?,?,?)",
            (user_id, "weight", 61.5, "kg", "2026-11-20T08:00:00+00:00", "synthetic")
        )
    with TestClient(app) as client:
        assert "HealthTrack" in client.get("/").text
        assert client.get("/api/health").json()["status"] == "ok"
        headers = login(client, "reportuser")
        xlsx = client.get("/api/reports/export.xlsx", headers=headers)
        pdf = client.get("/api/reports/export.pdf", headers=headers)
        assert xlsx.status_code == 200 and xlsx.content.startswith(b"PK")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

def test_registration_creates_user_role(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "register.db"))
    db.init_db()
    with TestClient(app) as client:
        response = client.post("/api/auth/register", json={"username":"newperson","password":"Password123!"})
        assert response.status_code == 200
        headers = login(client, "newperson", "Password123!")
        assert client.get("/api/me", headers=headers).json()["role"] == "user"

def test_profile_computes_age_and_rejects_future_birth_date(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "profile.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "profileuser")
    with TestClient(app) as client:
        headers = login(client, "profileuser")
        saved = client.put("/api/profile", headers=headers, json={
            "full_name":"Demo", "birth_date":"2000-01-01", "sex":"Nữ",
            "height_cm":160, "medical_history":"synthetic", "health_goals":"test"
        })
        assert saved.status_code == 200
        assert isinstance(client.get("/api/profile", headers=headers).json()["age"], int)
        future = client.put("/api/profile", headers=headers, json={"birth_date":"2999-01-01"})
        assert future.status_code == 400

def test_reminder_validates_schedule_and_saves_repeat_rule(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "reminders.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "reminderuser")
    with TestClient(app) as client:
        headers = login(client, "reminderuser")
        bad = client.post("/api/reminders", headers=headers, json={
            "reminder_type":"medicine", "title":"Demo", "due_at":"not-a-date", "repeat_rule":"daily"
        })
        assert bad.status_code == 400
        good = client.post("/api/reminders", headers=headers, json={
            "reminder_type":"medicine", "title":"Demo", "due_at":"2026-11-25T08:00:00+00:00", "repeat_rule":"daily"
        })
        assert good.status_code == 200
        assert client.get("/api/reminders", headers=headers).json()[0]["repeat_rule"] == "daily"

def test_chatbot_session_save_is_scoped_to_owner(tmp_path, monkeypatch):
    from fastapi import HTTPException
    from app.features import chatbot as chatbot_feature

    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "chat-save-owner.db"))
    db.init_db()
    with db.connect() as conn:
        owner_id = make_user(conn, "chat_save_owner")
        other_id = make_user(conn, "chat_save_other")
        conn.execute(
            "INSERT INTO chat_sessions(id,owner_id,age,sex,state_json) VALUES(?,?,?,?,?)",
            ("owner-session", owner_id, 30, "other", '{"messages":[],"title":"Original"}')
        )

    try:
        chatbot_feature._save(
            "owner-session",
            {"messages": [], "title": "Tampered"},
            other_id
        )
        assert False, "Expected owner-scoped save to reject a different account"
    except HTTPException as exc:
        assert exc.status_code == 404

    with db.connect() as conn:
        row = conn.execute(
            "SELECT state_json FROM chat_sessions WHERE id=?", ("owner-session",)
        ).fetchone()
    assert '"Original"' in row["state_json"]
    assert "Tampered" not in row["state_json"]


def test_medication_and_appointment_endpoints_are_owner_scoped(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "care-records-owner-scope.db"))
    db.init_db()
    with db.connect() as conn:
        owner_id = make_user(conn, "care_owner")
        make_user(conn, "care_other")

    medication_payload = {
        "name": "Demo medication",
        "dose": "As prescribed",
        "instructions": "Follow clinician instructions",
        "schedule_times": ["08:00"],
        "start_date": "2026-12-01",
        "end_date": "",
        "repeat_rule": "daily",
        "notes": "Synthetic test record"
    }
    appointment_payload = {
        "specialty": "General practice",
        "preferred_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
        "reason": "Synthetic test appointment",
        "note": "",
        "doctor_name": "",
        "location": "Phòng khám A",
        "remind_before_minutes": 60
    }

    with TestClient(app) as client:
        owner_headers = login(client, "care_owner")
        other_headers = login(client, "care_other")

        medication = client.post(
            "/api/medications", headers=owner_headers, json=medication_payload
        )
        assert medication.status_code == 200, medication.text
        medication_id = medication.json()["id"]

        appointment = client.post(
            "/api/appointments", headers=owner_headers, json=appointment_payload
        )
        assert appointment.status_code == 200, appointment.text
        appointment_id = appointment.json()["id"]

        assert client.get("/api/medications", headers=other_headers).json() == []
        assert client.get("/api/appointments", headers=other_headers).json() == []

        assert client.put(
            f"/api/medications/{medication_id}",
            headers=other_headers,
            json=medication_payload
        ).status_code == 404
        assert client.delete(
            f"/api/medications/{medication_id}", headers=other_headers
        ).status_code == 404
        assert client.get(
            f"/api/medications/{medication_id}/logs", headers=other_headers
        ).status_code == 404
        assert client.post(
            f"/api/medications/{medication_id}/logs",
            headers=other_headers,
            json={"status": "taken", "scheduled_for": "2026-12-01T08:00"}
        ).status_code == 404

        assert client.delete(
            f"/api/appointments/{appointment_id}", headers=other_headers
        ).status_code == 404

        # The original owner can still read and cancel their own appointment.
        assert len(client.get("/api/medications", headers=owner_headers).json()) == 1
        assert len(client.get("/api/appointments", headers=owner_headers).json()) == 1
        assert client.delete(
            f"/api/appointments/{appointment_id}", headers=owner_headers
        ).status_code == 200
