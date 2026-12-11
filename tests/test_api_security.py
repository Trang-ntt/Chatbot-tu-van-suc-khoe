import pytest
from fastapi.testclient import TestClient

import database
from auth import make_token
from main import app


def add_user(role, email):
    user_id = database.execute(
        """INSERT INTO Users
           (Username, PasswordHash, FullName, Email, Role, IsActive)
           VALUES (?, ?, ?, ?, ?, 1)""",
        (email, "test-hash", role.title(), email, role),
    )
    return {"UserId": user_id, "FullName": role.title(), "Email": email, "Role": role}


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test_healthbot.db")
    with TestClient(app) as client:
        owner = add_user("user", "owner@example.com")
        viewer = add_user("viewer", "viewer@example.com")
        admin = add_user("admin", "admin@example.com")
        yield {
            "client": client,
            "owner": owner,
            "viewer": viewer,
            "admin": admin,
            "owner_headers": {"Authorization": f"Bearer {make_token(owner)}"},
            "viewer_headers": {"Authorization": f"Bearer {make_token(viewer)}"},
            "admin_headers": {"Authorization": f"Bearer {make_token(admin)}"},
        }


def test_viewer_cannot_access_unshared_health_data(api):
    response = api["client"].get(
        f"/api/shares/data/{api['owner']['UserId']}",
        headers=api["viewer_headers"],
    )
    assert response.status_code == 403


def test_viewer_can_access_only_after_owner_grants_consent(api):
    database.execute(
        "INSERT INTO Symptoms (UserId, SymptomName, Description, Severity) VALUES (?, ?, ?, ?)",
        (api["owner"]["UserId"], "Đau đầu", "Đau nhẹ", 1),
    )
    database.execute(
        "INSERT INTO DataShares (OwnerUserId, ViewerUserId) VALUES (?, ?)",
        (api["owner"]["UserId"], api["viewer"]["UserId"]),
    )
    response = api["client"].get(
        f"/api/shares/data/{api['owner']['UserId']}",
        headers=api["viewer_headers"],
    )
    assert response.status_code == 200
    assert response.json()["symptoms"][0]["SymptomName"] == "Đau đầu"


def test_revoked_share_blocks_viewer(api):
    share_id = database.execute(
        "INSERT INTO DataShares (OwnerUserId, ViewerUserId) VALUES (?, ?)",
        (api["owner"]["UserId"], api["viewer"]["UserId"]),
    )
    revoke = api["client"].delete(
        f"/api/shares/{share_id}",
        headers=api["owner_headers"],
    )
    assert revoke.status_code == 200
    response = api["client"].get(
        f"/api/shares/data/{api['owner']['UserId']}",
        headers=api["viewer_headers"],
    )
    assert response.status_code == 403


def test_viewer_is_read_only(api):
    response = api["client"].post(
        "/api/notifications",
        json={"title": "test", "message": "test"},
        headers=api["viewer_headers"],
    )
    assert response.status_code == 403


def test_admin_cannot_read_private_health_records(api):
    response = api["client"].get("/api/admin/users", headers=api["admin_headers"])
    assert response.status_code == 200
    # Các endpoint đọc hồ sơ sức khỏe trực tiếp của admin đã bị loại bỏ.
    private_response = api["client"].get("/api/admin/medications", headers=api["admin_headers"])
    assert private_response.status_code == 404
