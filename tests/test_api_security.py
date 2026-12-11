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


def test_excel_report_contains_only_current_users_data(api):
    from io import BytesIO
    from openpyxl import load_workbook

    database.execute(
        "INSERT INTO Symptoms (UserId, SymptomName, Description, Severity) VALUES (?, ?, ?, ?)",
        (api["owner"]["UserId"], "OWNER_ONLY_SYMPTOM", "private", 2),
    )
    database.execute(
        "INSERT INTO Symptoms (UserId, SymptomName, Description, Severity) VALUES (?, ?, ?, ?)",
        (api["viewer"]["UserId"], "VIEWER_ONLY_SYMPTOM", "private", 1),
    )
    response = api["client"].get("/api/export/mine", headers=api["owner_headers"])
    assert response.status_code == 200
    workbook = load_workbook(BytesIO(response.content), read_only=True)
    values = [cell for row in workbook["Triệu chứng"].iter_rows(values_only=True) for cell in row]
    assert "OWNER_ONLY_SYMPTOM" in values
    assert "VIEWER_ONLY_SYMPTOM" not in values


def test_pdf_report_requires_login_and_returns_pdf(api):
    denied = api["client"].get("/api/export/mine/pdf")
    assert denied.status_code == 401
    response = api["client"].get("/api/export/mine/pdf", headers=api["owner_headers"])
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF")


def test_user_cannot_promote_self_or_other_user(api):
    response = api["client"].patch(
        f"/api/admin/users/{api['viewer']['UserId']}",
        json={"role": "admin"},
        headers=api["owner_headers"],
    )
    assert response.status_code == 403


def test_account_profile_requires_authentication(api):
    response = api["client"].patch("/api/account/me", json={"full_name": "New Name"})
    assert response.status_code == 401
