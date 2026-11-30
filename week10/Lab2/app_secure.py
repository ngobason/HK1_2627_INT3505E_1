"""Run with: flask --app app_secure:create_app run --host 127.0.0.1."""

import math
import os
from functools import wraps

import jwt
from flask import Flask, current_app, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman


def verified_claims():
    """Cache verification within this request, including failed verification."""
    if "jwt_claims" not in g:
        g.jwt_claims = None
        parts = request.headers.get("Authorization", "").split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            try:
                claims = jwt.decode(
                    parts[1],
                    current_app.config["JWT_SECRET"],
                    algorithms=["HS256"],
                    options={"require": ["sub", "exp"]},
                )
                # Reject empty subjects and non-numeric/non-finite expiration.
                exp = claims["exp"]
                if (
                    isinstance(claims["sub"], str)
                    and claims["sub"].strip()
                    and type(exp) in (int, float)
                    and math.isfinite(exp)
                ):
                    g.jwt_claims = claims
            except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
                pass
    return g.jwt_claims


def rate_limit_key():
    claims = verified_claims()
    if claims is not None:
        return f"user:{claims['sub']}"
    return f"ip:{get_remote_address()}"


def jwt_required(handler):
    @wraps(handler)
    def wrapped(*args, **kwargs):
        if verified_claims() is None:
            response = jsonify(error="Missing or invalid bearer token")
            response.headers["WWW-Authenticate"] = "Bearer"
            return response, 401
        return handler(*args, **kwargs)

    return wrapped


def create_app(test_config=None):
    app = Flask(__name__)
    mode = os.environ.get("APP_ENV", "production")
    if mode not in {"production", "development"}:
        raise RuntimeError("APP_ENV must be production or development")
    app.config.from_mapping(
        JWT_SECRET=os.environ.get("JWT_SECRET"),
        DATABASE_URL=os.environ.get("DATABASE_URL"),
        RATELIMIT_STORAGE_URI=os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0"),
        RATELIMIT_KEY_PREFIX="lab2",
        RATELIMIT_HEADERS_ENABLED=True,
        RATELIMIT_SWALLOW_ERRORS=False,
        RATELIMIT_IN_MEMORY_FALLBACK_ENABLED=False,
    )
    if test_config is not None:
        app.config.update(test_config)
    for name in ("JWT_SECRET", "DATABASE_URL"):
        if not app.config.get(name) or not app.config[name].strip():
            raise RuntimeError(f"Required environment variable is missing: {name}")
    if len(app.config["JWT_SECRET"].encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 UTF-8 bytes")
    if not app.testing and not app.config["RATELIMIT_STORAGE_URI"].startswith(
        ("redis://", "rediss://")
    ):
        raise RuntimeError("REDIS_URL must use redis:// or rediss://")

    development = mode == "development"
    Talisman(
        app,
        force_https=not development,
        strict_transport_security=not development,
        strict_transport_security_max_age=31536000,
        strict_transport_security_include_subdomains=True,
        content_security_policy={"default-src": "'none'"},
    )
    limiter = Limiter(key_func=rate_limit_key, app=app, default_limits=[])

    @app.errorhandler(429)
    def too_many_requests(error):
        return jsonify(error="Rate limit exceeded: 10 requests per minute"), 429

    @app.post("/items")
    @limiter.limit("10 per minute")
    @jwt_required
    def create_item():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="Expected a JSON object"), 400
        name = payload.get("name")
        if not isinstance(name, str) or not 1 <= len(name) <= 64:
            return jsonify(error="name must be a string of length 1 to 64"), 400
        return jsonify(id=42, name=name), 201

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", debug=False)
