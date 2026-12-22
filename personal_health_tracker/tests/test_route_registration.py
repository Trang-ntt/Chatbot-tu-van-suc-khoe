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
                duplicates.append(f"{method} {path}: {seen[key]} and {route.name}")
            else:
                seen[key] = route.name

    assert not duplicates, "Duplicate API routes found:\n" + "\n".join(duplicates)


def test_dedicated_medication_and_appointment_routes_are_registered():
    route_keys = {
        (method, getattr(route, "path", ""))
        for route in app.routes
        for method in (getattr(route, "methods", None) or set())
    }
    assert ("GET", "/api/medications") in route_keys
    assert ("POST", "/api/medications") in route_keys
    assert ("GET", "/api/appointments") in route_keys
    assert ("POST", "/api/appointments") in route_keys
