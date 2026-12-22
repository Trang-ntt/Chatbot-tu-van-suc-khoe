
"""Regression tests for FastAPI route registration."""

from app.main import app


def test_api_routes_are_not_registered_more_than_once():
    seen = {}
    duplicates = []

    for route in app.routes:
        path = getattr(route, "path", "")
        methods = getattr(route, "methods", None) or set()

        for method in methods:
            if method in {"HEAD", "OPTIONS"}:
                continue

            key = (method, path)

            if key in seen:
                duplicates.append(
                    f"{method} {path}: {seen[key]} and {route.name}"
                )
            else:
                seen[key] = route.name

    assert not duplicates, (
        "Duplicate API routes found:\n" + "\n".join(duplicates)
    )


def test_dedicated_medication_and_appointment_routes_are_registered():
    # Dùng OpenAPI để kiểm tra các endpoint đã đăng ký.
    paths = app.openapi()["paths"]

    assert "/api/medications" in paths
    assert "get" in paths["/api/medications"]
    assert "post" in paths["/api/medications"]

    assert "/api/appointments" in paths
    assert "get" in paths["/api/appointments"]
    assert "post" in paths["/api/appointments"]
