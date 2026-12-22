from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi.testclient import TestClient

from app import db
from app.main import app


def _make_user(conn, username):
    return conn.execute(
        "INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
        (
            username,
            bcrypt.hashpw(b"Password123!", bcrypt.gensalt()).decode(),
            "user",
        ),
    ).lastrowid


def _login(client, username):
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "Password123!"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_blood_pressure_trends_returns_systolic_and_diastolic_separately(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "analytics-bp.db"))
    db.init_db()
    with db.connect() as conn:
        owner_id = _make_user(conn, "bp_owner")
        other_id = _make_user(conn, "bp_other")
        now = datetime.now(timezone.utc)
        for offset, systolic, diastolic in (
            (3, 120, 80),
            (2, 125, 82),
            (1, 130, 84),
        ):
            measured_at = (now - timedelta(days=offset)).isoformat()
            conn.execute(
                """
                INSERT INTO metrics(
                    user_id, metric, value, secondary_value, unit, measured_at
                ) VALUES(?,?,?,?,?,?)
                """,
                (owner_id, "blood_pressure", systolic, diastolic, "mmHg", measured_at),
            )
        conn.execute(
            "INSERT INTO metric_goals(user_id,metric,target_value,unit) VALUES(?,?,?,?)",
            (owner_id, "blood_pressure", 120, "mmHg"),
        )
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,secondary_value,unit,measured_at) "
            "VALUES(?,?,?,?,?,?)",
            (other_id, "blood_pressure", 150, 95, "mmHg", now.isoformat()),
        )

    with TestClient(app) as client:
        owner_headers = _login(client, "bp_owner")
        response = client.get(
            "/api/analytics/trends?metric=blood_pressure&period=all",
            headers=owner_headers,
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["analysis"]["count"] == 3
        assert payload["analysis"]["trend"] == "tăng"
        assert payload["analysis"]["diastolic"]["count"] == 3
        assert payload["analysis"]["diastolic"]["trend"] == "tăng"
        assert payload["analysis"]["diastolic"]["moving_average"][-1] == 82
        assert payload["analysis"]["goal"] == {"target_value": 120.0, "unit": "mmHg"}
        assert [row["value"] for row in payload["records"]] == [120, 125, 130]
        assert [row["secondary_value"] for row in payload["records"]] == [80, 82, 84]

        other_headers = _login(client, "bp_other")
        other_response = client.get(
            "/api/analytics/trends?metric=blood_pressure&period=all",
            headers=other_headers,
        )
        assert other_response.status_code == 200, other_response.text
        assert other_response.json()["analysis"]["count"] == 1
        assert other_response.json()["records"][0]["value"] == 150


def test_trends_with_no_records_returns_empty_analysis(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "analytics-empty.db"))
    db.init_db()
    with db.connect() as conn:
        _make_user(conn, "empty_user")

    with TestClient(app) as client:
        response = client.get(
            "/api/analytics/trends?metric=blood_pressure&period=all",
            headers=_login(client, "empty_user"),
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["records"] == []
        assert payload["analysis"]["count"] == 0
        assert payload["analysis"]["diastolic"]["count"] == 0
        assert payload["analysis"]["trend"] == "chưa đủ dữ liệu"


def test_trends_rejects_unknown_metric_and_period(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "analytics-invalid.db"))
    db.init_db()
    with db.connect() as conn:
        _make_user(conn, "invalid_user")

    with TestClient(app) as client:
        headers = _login(client, "invalid_user")
        bad_metric = client.get(
            "/api/analytics/trends?metric=unknown&period=all", headers=headers
        )
        bad_period = client.get(
            "/api/analytics/trends?metric=weight&period=year", headers=headers
        )
        assert bad_metric.status_code == 400
        assert bad_period.status_code == 400
