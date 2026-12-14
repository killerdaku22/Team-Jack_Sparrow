from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_root_get_returns_200_and_metadata():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "SIH26033" in data["problem_statement"]
    assert data["docs_url"] == "/docs"


def test_root_head_returns_200_with_empty_body():
    response = client.head("/")
    assert response.status_code == 200
    assert response.content == b""


def test_health_get_and_head():
    get_res = client.get("/health")
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["status"] == "ok"
    assert "service" in data
    assert "version" in data

    head_res = client.head("/health")
    assert head_res.status_code == 200
    assert head_res.content == b""


def test_healthz_get_and_head():
    get_res = client.get("/healthz")
    assert get_res.status_code == 200
    assert get_res.json()["status"] == "ok"

    head_res = client.head("/healthz")
    assert head_res.status_code == 200
    assert head_res.content == b""


def test_ready_get_and_head_healthy():
    with patch("app.main._check_database_connectivity", return_value=True):
        get_res = client.get("/ready")
        assert get_res.status_code == 200
        assert get_res.json() == {"status": "ready", "checks": {"database": "ok"}}

        head_res = client.head("/ready")
        assert head_res.status_code == 200
        assert head_res.content == b""


def test_ready_get_and_head_unhealthy():
    with patch("app.main._check_database_connectivity", return_value=False):
        get_res = client.get("/ready")
        assert get_res.status_code == 503
        assert get_res.json() == {"status": "not_ready", "checks": {"database": "unavailable"}}

        head_res = client.head("/ready")
        assert head_res.status_code == 503
        assert head_res.content == b""


def test_cors_preflight_allowed_origin():
    response = client.options(
        "/api/v1/marketplace/listings",
        headers={
            "Origin": "https://team-catalyst-mu.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "https://team-catalyst-mu.vercel.app"
