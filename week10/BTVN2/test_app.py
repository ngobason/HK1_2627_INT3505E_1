import os
from copy import deepcopy

import pytest

os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-0123456789-abcdef-0123456789"
os.environ["DEMO_PASSWORD"] = "test-only-password"
os.environ["LOCAL_HTTP"] = "1"
os.environ["RATELIMIT_STORAGE_URI"] = "memory://"

from app import (  # noqa: E402
    INITIAL_POSTS,
    POSTS,
    app,
    limiter,
    lock,
    used_refresh,
)


@pytest.fixture(autouse=True)
def reset_in_memory_state():
    with lock:
        POSTS.clear()
        POSTS.update(deepcopy(INITIAL_POSTS))
        used_refresh.clear()
    limiter.reset()
    yield


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def login_as(client, email="an@example.com"):
    response = client.post("/auth/login", json={
        "email": email, "password": "test-only-password",
    })
    assert response.status_code == 200
    return response.get_json()


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def new_post(client, token, **kwargs):
    payload = {"content": "Hello API", "visibility": "private"}
    payload.update(kwargs)
    return client.post("/posts", json=payload, headers=bearer(token))


def test_login_produces_access_and_refresh_jwt(client):
    response = client.post("/auth/login", json={
        "email": "an@example.com", "password": "test-only-password",
    })
    assert response.status_code == 200
    assert response.get_json()["access_token"]
    assert response.get_json()["refresh_token"]
    assert response.headers["Cache-Control"] == "no-store"


def test_wrong_password_returns_401(client):
    r = client.post("/auth/login", json={
        "email": "an@example.com", "password": "wrong",
    })
    assert r.status_code == 401
    assert r.get_json()["error"] == "invalid_credentials"


@pytest.mark.parametrize("payload", [
    {}, {"email": "not-an-email", "password": "password"},
    {"email": "an@example.com", "password": ""},
    {"email": "an@example.com", "password": "p", "admin": True},
])
def test_login_validation_400(client, payload):
    r = client.post("/auth/login", json=payload)
    assert r.status_code == 400
    assert r.get_json()["error"] == "validation_error"


def test_missing_access_token_401(client):
    r = client.get("/posts")
    assert r.status_code == 401


def test_bad_access_token_401(client):
    r = client.get("/posts", headers=bearer("bad.token.here"))
    assert r.status_code == 401


def test_refresh_rotation_rejects_replay(client):
    tokens = login_as(client)
    headers = bearer(tokens["refresh_token"])
    response = client.post("/auth/refresh", headers=headers)
    assert response.status_code == 200
    assert response.get_json()["access_token"]
    assert client.post("/auth/refresh", headers=headers).status_code == 401


def test_full_create_read_update_delete(client):
    token = login_as(client)["access_token"]
    created = new_post(client, token, content="  Demo  ")
    assert created.status_code == 201
    post_id = created.get_json()["id"]
    assert created.get_json()["content"] == "Demo"
    assert created.headers["Location"] == f"/posts/{post_id}"
    assert client.get("/posts", headers=bearer(token)).get_json()["count"] == 2
    assert client.get(f"/posts/{post_id}", headers=bearer(token)).status_code == 200

    patched = client.patch(f"/posts/{post_id}", headers=bearer(token),
                           json={"visibility": "public"})
    assert patched.status_code == 200
    assert patched.get_json()["visibility"] == "public"
    assert "updated_at" in patched.get_json()

    replaced = client.put(f"/posts/{post_id}", headers=bearer(token),
                          json={"content": "Replaced", "visibility": "private"})
    assert replaced.status_code == 200
    assert replaced.get_json()["content"] == "Replaced"

    removed = client.delete(f"/posts/{post_id}", headers=bearer(token))
    assert removed.status_code == 204
    assert client.get(f"/posts/{post_id}", headers=bearer(token)).status_code == 404


@pytest.mark.parametrize("payload", [
    {"content": "", "visibility": "public"},
    {"content": " ", "visibility": "public"},
    {"content": "x" * 501, "visibility": "public"},
    {"content": 123, "visibility": "public"},
    {"content": "ok", "visibility": "friends"},
    {"content": "ok", "visibility": "public", "author_id": "2"},
    {"content": "ok"},
    ["not", "an", "object"],
])
def test_create_post_validation(client, payload):
    token = login_as(client)["access_token"]
    r = client.post("/posts", json=payload, headers=bearer(token))
    assert r.status_code == 400
    assert r.get_json()["error"] == "validation_error"


@pytest.mark.parametrize("method,body", [
    ("patch", {}),
    ("patch", {"unexpected": "bad"}),
    ("put", {"content": "only one"}),
    ("put", {"content": "ok", "visibility": 1}),
])
def test_update_validation(client, method, body):
    token = login_as(client)["access_token"]
    post_id = new_post(client, token).get_json()["id"]
    r = getattr(client, method)(f"/posts/{post_id}",
                                headers=bearer(token), json=body)
    assert r.status_code == 400


def test_scope_denies_user_without_posts_permission(client):
    token = login_as(client, "binh@example.com")["access_token"]
    assert client.get("/posts", headers=bearer(token)).status_code == 403
    assert new_post(client, token).status_code == 403


def test_private_post_hidden_from_non_owner(client):
    an = login_as(client, "an@example.com")["access_token"]
    assert client.get("/posts/550e8400-e29b-41d4-a716-446655440001",
                      headers=bearer(an)).status_code == 404
    assert client.get("/posts", headers=bearer(an)).get_json()["count"] == 1


def test_admin_can_read_and_modify_private_post(client):
    admin = login_as(client, "admin@example.com")["access_token"]
    post_id = "550e8400-e29b-41d4-a716-446655440001"
    assert client.get(f"/posts/{post_id}", headers=bearer(admin)).status_code == 200
    response = client.patch(f"/posts/{post_id}", headers=bearer(admin),
                            json={"content": "Updated by admin"})
    assert response.status_code == 200
    assert response.get_json()["author_id"] == "2"


def test_non_owner_cannot_edit_or_delete(client):
    an = login_as(client)["access_token"]
    post_id = "550e8400-e29b-41d4-a716-446655440001"
    assert client.patch(f"/posts/{post_id}", headers=bearer(an),
                        json={"content": "No"}).status_code == 404
    assert client.delete(f"/posts/{post_id}", headers=bearer(an)).status_code == 404


def test_invalid_post_uuid(client):
    token = login_as(client)["access_token"]
    assert client.get("/posts/invalid", headers=bearer(token)).status_code == 400
    assert client.patch("/posts/invalid", json={"content": "OK"},
                        headers=bearer(token)).status_code == 400


def test_talisman_security_headers(client):
    response = client.get("/posts")
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    # HSTS only applies to HTTPS responses, not plain HTTP.
    secure = client.get("/posts", base_url="https://localhost")
    assert "max-age=" in secure.headers["Strict-Transport-Security"]


def test_login_rate_limited_after_five_attempts(client):
    for _ in range(5):
        r = client.post("/auth/login", json={
            "email": "an@example.com", "password": "incorrect",
        })
        assert r.status_code == 401
    sixth = client.post("/auth/login", json={
        "email": "an@example.com", "password": "incorrect",
    })
    assert sixth.status_code == 429
    assert sixth.get_json()["error"] == "rate_limited"


def test_create_limit_after_ten_attempts(client):
    token = login_as(client)["access_token"]
    for _ in range(10):
        assert new_post(client, token).status_code == 201
    eleventh = new_post(client, token)
    assert eleventh.status_code == 429


def test_delete_requires_token(client):
    assert client.delete("/posts/550e8400-e29b-41d4-a716-446655440000").status_code == 401


def test_https_redirect_is_enabled_by_default():
    import subprocess
    import sys
    from pathlib import Path

    environ = dict(os.environ)
    environ.pop("LOCAL_HTTP", None)
    result = subprocess.run(
        [sys.executable, "-c", (
            "from app import app; "
            "r=app.test_client().get('/posts', base_url='http://localhost'); "
            "assert r.status_code in (301, 302), (r.status_code, r.location); "
            "assert r.location.startswith('https://'), r.location"
        )],
        cwd=Path(__file__).resolve().parent,
        env=environ,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
