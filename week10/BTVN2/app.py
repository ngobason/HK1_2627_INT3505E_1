import os
import re
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from threading import Lock
from uuid import UUID, uuid4

from flask import Flask, jsonify, request
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    create_refresh_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
from werkzeug.security import check_password_hash, generate_password_hash

SECRET = os.environ.get("JWT_SECRET_KEY", "")
PASSWORD = os.environ.get("DEMO_PASSWORD", "")
if len(SECRET.encode("utf-8")) < 32 or not PASSWORD:
    raise RuntimeError("Can dat JWT_SECRET_KEY (>=32 bytes) va DEMO_PASSWORD.")

LOCAL_HTTP = os.environ.get("LOCAL_HTTP", "0") == "1"

app = Flask(__name__)
app.json.ensure_ascii = False
app.config.update(
    JWT_SECRET_KEY=SECRET,
    JWT_ALGORITHM="HS256",
    JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=15),
    JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=30),
)
app.debug = False
jwt = JWTManager(app)

Talisman(
    app,
    force_https=not LOCAL_HTTP,
    strict_transport_security=True,
    strict_transport_security_max_age=31536000,
    content_security_policy={"default-src": "'none'"},
    frame_options="DENY",
    referrer_policy="no-referrer",
)

limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=["60 per minute"],
    storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"),
    headers_enabled=True,
)


pwd_hash = generate_password_hash(PASSWORD)
USERS = {
    "an@example.com": {
        "id": "1", "hash": pwd_hash, "role": "user",
        "scopes": ["posts:read", "posts:write"], "active": True,
    },
    "binh@example.com": {
        "id": "2", "hash": pwd_hash, "role": "user",
        "scopes": [], "active": True,
    },
    "admin@example.com": {
        "id": "3", "hash": pwd_hash, "role": "admin",
        "scopes": ["posts:read", "posts:write"], "active": True,
    },
}
INITIAL_POSTS = {
    "550e8400-e29b-41d4-a716-446655440000": {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "author_id": "1", "content": "Bài công khai của An",
        "visibility": "public", "created_at": "2026-10-25T09:30:00Z",
    },
    "550e8400-e29b-41d4-a716-446655440001": {
        "id": "550e8400-e29b-41d4-a716-446655440001",
        "author_id": "2", "content": "Bài riêng tư của Bình",
        "visibility": "private", "created_at": "2026-10-25T09:45:00Z",
    },
}
POSTS = deepcopy(INITIAL_POSTS)
used_refresh = set()  # Refresh tokens are revoked on rotation; reset on restart.
lock = Lock()


def error(status, code, message):
    return jsonify(error=code, message=message), status


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def token_pair(user):
    claims = {"scopes": user["scopes"]}
    response = jsonify(
        access_token=create_access_token(user["id"], additional_claims=claims),
        refresh_token=create_refresh_token(user["id"]),
        token_type="Bearer", expires_in=900,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def token_error(_reason=None):
    code = "invalid_refresh_token" if request.path == "/auth/refresh" else "unauthorized"
    return error(401, code, "Token khong hop le hoac da het han")


jwt.unauthorized_loader(token_error)
jwt.invalid_token_loader(token_error)
jwt.expired_token_loader(lambda _header, _payload: token_error())
jwt.revoked_token_loader(lambda _header, _payload: token_error())


@jwt.token_in_blocklist_loader
def is_revoked(_header, claims):
    if claims.get("type") != "refresh":
        return False
    with lock:
        return claims["jti"] in used_refresh


@app.errorhandler(429)
def on_rate_limit(_exception):
    return error(429, "rate_limited", "Qua nhieu yeu cau")


@app.after_request
def no_store_private_api(response):
    if request.path.startswith("/posts"):
        response.headers["Cache-Control"] = "no-store"
    return response


def active_user():
    """Read current user from verified access token identity."""
    uid = get_jwt_identity()
    return next((user for user in USERS.values()
                 if user["id"] == uid and user["active"]), None)


def require_scope(user, scope):
    if not user:
        return token_error()
    if scope not in get_jwt().get("scopes", []):
        return error(403, "insufficient_scope", f"Thieu quyen {scope}")
    return None


def parse_post_id(post_id):
    try:
        return str(UUID(post_id))
    except (ValueError, TypeError, AttributeError):
        return None


def can_read(user, post):
    return (post["visibility"] == "public"
            or user["id"] == post["author_id"]
            or user["role"] == "admin")


def can_modify(user, post):
    return user["id"] == post["author_id"] or user["role"] == "admin"


def validate_post_payload(data, partial=False):
    """Return (validated_fields, error_message), never trust user-supplied IDs."""
    if not isinstance(data, dict):
        return None, "Body phai la JSON object"
    fields = {"content", "visibility"}
    supplied = set(data)
    if partial:
        if not supplied or not supplied.issubset(fields):
            return None, "PATCH can it nhat 1 truong content/visibility"
    elif supplied != fields:
        return None, "Can dung 2 truong content va visibility"

    validated = {}
    if "content" in data:
        value = data["content"]
        if not isinstance(value, str) or not (1 <= len(value.strip()) <= 500):
            return None, "content phai la chuoi tu 1 den 500 ky tu"
        validated["content"] = value.strip()
    if "visibility" in data:
        if data["visibility"] not in ("public", "private") or not isinstance(data["visibility"], str):
            return None, "visibility phai la public hoac private"
        validated["visibility"] = data["visibility"]
    return validated, None


# Original login and refresh behavior retained from week 6.
@app.post("/auth/login")
@limiter.limit("5 per minute", override_defaults=True)
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {"email", "password"}:
        return error(400, "validation_error", "Can email va password")
    email, password = data["email"], data["password"]
    if (
        not isinstance(email, str) or len(email) > 254
        or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
        or not isinstance(password, str) or not password
    ):
        return error(400, "validation_error", "Email hoac password khong hop le")
    user = USERS.get(email)
    if not user or not check_password_hash(user["hash"], password) or not user["active"]:
        return error(401, "invalid_credentials", "Thong tin dang nhap khong dung")
    return token_pair(user)


@app.post("/auth/refresh")
@jwt_required(refresh=True)
def refresh():
    claims = get_jwt()
    user = active_user()
    if not user:
        return token_error()
    with lock:
        if claims["jti"] in used_refresh:
            return token_error()
        used_refresh.add(claims["jti"])
    return token_pair(user)


# Complete CRUD for /posts (Auth + Authorization + Input Validation).
@app.get("/posts")
@jwt_required()
def list_posts():
    user = active_user()
    denied = require_scope(user, "posts:read")
    if denied:
        return denied
    with lock:
        posts = [deepcopy(p) for p in POSTS.values() if can_read(user, p)]
    return jsonify(posts=posts, count=len(posts))


@app.post("/posts")
@limiter.limit("10 per minute", override_defaults=True)
@jwt_required()
def create_post():
    user = active_user()
    denied = require_scope(user, "posts:write")
    if denied:
        return denied
    values, reason = validate_post_payload(request.get_json(silent=True))
    if reason:
        return error(400, "validation_error", reason)
    post_id = str(uuid4())
    post = {
        "id": post_id,
        "author_id": user["id"],
        "content": values["content"],
        "visibility": values["visibility"],
        "created_at": utc_now(),
    }
    with lock:
        POSTS[post_id] = post
    return jsonify(post), 201, {"Location": f"/posts/{post_id}"}


@app.get("/posts/<post_id>")
@jwt_required()
def get_post(post_id):
    uid = parse_post_id(post_id)
    if not uid:
        return error(400, "invalid_post_id", "ID khong hop le")
    user = active_user()
    denied = require_scope(user, "posts:read")
    if denied:
        return denied
    with lock:
        post = POSTS.get(uid)
        if not post or not can_read(user, post):
            return error(404, "post_not_found", "Khong tim thay bai viet")
        return jsonify(deepcopy(post))


@app.put("/posts/<post_id>")
@app.patch("/posts/<post_id>")
@jwt_required()
def update_post(post_id):
    uid = parse_post_id(post_id)
    if not uid:
        return error(400, "invalid_post_id", "ID khong hop le")
    user = active_user()
    denied = require_scope(user, "posts:write")
    if denied:
        return denied
    values, reason = validate_post_payload(
        request.get_json(silent=True), partial=request.method == "PATCH"
    )
    if reason:
        return error(400, "validation_error", reason)
    with lock:
        post = POSTS.get(uid)
        # Return 404 for inaccessible resources (do not reveal their existence).
        if not post or not can_modify(user, post):
            return error(404, "post_not_found", "Khong tim thay bai viet")
        post.update(values)
        post["updated_at"] = utc_now()
        result = deepcopy(post)
    return jsonify(result)


@app.delete("/posts/<post_id>")
@jwt_required()
def delete_post(post_id):
    uid = parse_post_id(post_id)
    if not uid:
        return error(400, "invalid_post_id", "ID khong hop le")
    user = active_user()
    denied = require_scope(user, "posts:write")
    if denied:
        return denied
    with lock:
        post = POSTS.get(uid)
        if not post or not can_modify(user, post):
            return error(404, "post_not_found", "Khong tim thay bai viet")
        del POSTS[uid]
    return "", 204


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
