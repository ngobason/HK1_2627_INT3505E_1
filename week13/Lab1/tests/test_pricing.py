import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "usage.db")
    app.config["TESTING"] = True
    return app.test_client()


def test_pricing_200(client):
    response = client.get("/api/v1/pricing")
    assert response.status_code == 200
    assert response.json["tiers"] == {
        "free": [10000, 0.50], "pro": [1000000, 0.30], "ent": [None, 0.10]
    }
    assert response.headers["Cache-Control"] == "public, max-age=60"


def test_version_match(client):
    response = client.get("/api/v1/pricing")
    assert response.headers["X-Pricing-Version"] == response.json["v"] == "2026-08-31"


def test_free_zero(client):
    response = client.get("/api/v1/usage/c1?tier=free")
    assert response.status_code == 200
    assert response.json["calls"] == 5000
    assert response.json["cost_usd"] == 0.0
    assert response.headers["Cache-Control"] == "no-store"
