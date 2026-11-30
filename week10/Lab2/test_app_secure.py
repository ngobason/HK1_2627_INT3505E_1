"""Default: isolated memory tests. TEST_REDIS_URL enables real Redis tests."""

import os
import secrets
import time
import uuid

import jwt
import pytest
import redis

from app_secure import create_app


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    return create_app({
        "TESTING": True,
        "RATELIMIT_STORAGE_URI": os.environ.get("TEST_REDIS_URL", "memory://"),
        "RATELIMIT_KEY_PREFIX": f"lab2-test-{uuid.uuid4().hex}",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def token(app, sub="student", **overrides):
    claims = {"sub": sub, "exp": int(time.time()) + 300}
    claims.update(overrides)
    return jwt.encode(claims, app.config["JWT_SECRET"], algorithm="HS256")


def auth(value):
    return {"Authorization": f"Bearer {value}"}


@pytest.mark.parametrize("header", [None, "Bearer invalid", "Basic abc", "Bearer", "Bearer a b"])
def test_missing_or_malformed_token(client, header):
    response = client.post("/items", json={"name": "book"},
                           headers={} if header is None else {"Authorization": header})
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("kind", ["signature", "expired", "no_sub", "no_exp", "empty_sub",
                                  "numeric_sub", "string_exp", "boolean_exp", "algorithm"])
def test_invalid_claims(client, app, kind):
    claims = {"sub": "student", "exp": int(time.time()) + 300}
    key = app.config["JWT_SECRET"]
    algorithm = "HS256"
    if kind == "signature":
        key = secrets.token_hex(32)
    elif kind == "expired":
        claims["exp"] = int(time.time()) - 60
    elif kind == "no_sub":
        del claims["sub"]
    elif kind == "no_exp":
        del claims["exp"]
    elif kind == "empty_sub":
        claims["sub"] = " "
    elif kind == "numeric_sub":
        claims["sub"] = 123
    elif kind == "string_exp":
        claims["exp"] = str(claims["exp"])
    elif kind == "boolean_exp":
        claims["exp"] = True
    elif kind == "algorithm":
        algorithm = "HS384"
        key = secrets.token_hex(64)
    response = client.post("/items", json={"name": "book"},
                           headers=auth(jwt.encode(claims, key, algorithm=algorithm)))
    assert response.status_code == 401


@pytest.mark.parametrize("payload", [{}, {"name": None}, {"name": 42}, {"name": True},
                                     {"name": ""}, {"name": "a" * 65}, [], "book"])
def test_invalid_payload(client, app, payload):
    assert client.post("/items", json=payload, headers=auth(token(app))).status_code == 400


@pytest.mark.parametrize("body,content_type", [("{", "application/json"),
                                               ('{"name":"book"}', "text/plain"),
                                               ("null", "application/json")])
def test_invalid_json(client, app, body, content_type):
    assert client.post("/items", data=body, content_type=content_type,
                       headers=auth(token(app))).status_code == 400


@pytest.mark.parametrize("name", ["a", "book", "a" * 64, "Sách tiếng Việt"])
def test_created(client, app, name):
    response = client.post("/items", json={"name": name}, headers=auth(token(app)))
    assert response.status_code == 201
    assert response.json == {"id": 42, "name": name}


def test_user_limit_and_identity_isolation(client, app):
    first_token = token(app, sub="first")
    for _ in range(10):
        assert client.post("/items", json={"name": "book"}, headers=auth(first_token)).status_code == 201
    # A newly issued token for the same sub must share the existing bucket.
    response = client.post("/items", json={"name": "book"},
                           headers=auth(token(app, sub="first", jti=uuid.uuid4().hex)))
    assert response.status_code == 429
    assert "Retry-After" in response.headers
    assert client.post("/items", json={"name": "book"},
                       headers=auth(token(app, sub="second"))).status_code == 201
    assert client.post("/items", json={"name": "book"}).status_code == 401


def test_anonymous_limit_and_untrusted_subject(client, app):
    for index in range(10):
        forged = jwt.encode({"sub": f"forged-{index}", "exp": int(time.time()) + 300},
                            secrets.token_hex(32), algorithm="HS256")
        assert client.post("/items", headers=auth(forged)).status_code == 401
    assert client.post("/items").status_code == 429
    # Anonymous and authenticated buckets stay separate on the same IP.
    assert client.post("/items", json={"name": "book"},
                       headers=auth(token(app))).status_code == 201
    assert client.post("/items", environ_overrides={"REMOTE_ADDR": "127.0.0.2"}).status_code == 401


def test_auth_before_validation(client):
    assert client.post("/items", data="{", content_type="application/json").status_code == 401


def test_development_headers(client):
    response = client.post("/items")
    assert response.status_code == 401
    assert response.headers["Content-Security-Policy"] == "default-src 'none'"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "Strict-Transport-Security" not in response.headers


def test_production_headers(app, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    production = create_app({"TESTING": True, "RATELIMIT_STORAGE_URI": "memory://"})
    assert production.debug is False
    client = production.test_client()
    redirect = client.post("/items", base_url="http://localhost")
    assert redirect.status_code in (301, 302, 307, 308)
    assert redirect.headers["Location"].startswith("https://")
    response = client.post("/items", base_url="https://localhost")
    assert response.status_code == 401
    assert response.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
    assert response.headers["Content-Security-Policy"] == "default-src 'none'"


@pytest.mark.parametrize("name", ["JWT_SECRET", "DATABASE_URL"])
def test_missing_secrets_fail_at_startup(monkeypatch, name):
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.delenv(name)
    with pytest.raises(RuntimeError, match=name):
        create_app()


def test_redis_storage_shared_between_app_instances(app):
    url = os.environ.get("TEST_REDIS_URL")
    if not url:
        pytest.skip("Set TEST_REDIS_URL to verify real Redis across app instances")
    assert redis.Redis.from_url(url).ping()
    other = create_app({
        "TESTING": True,
        "RATELIMIT_STORAGE_URI": url,
        "RATELIMIT_KEY_PREFIX": app.config["RATELIMIT_KEY_PREFIX"],
    })
    clients = [app.test_client(), other.test_client()]
    for index in range(10):
        response = clients[index % 2].post("/items", json={"name": "book"},
                                           headers=auth(token(app)))
        assert response.status_code == 201
    assert clients[1].post("/items", json={"name": "book"},
                           headers=auth(token(app))).status_code == 429
