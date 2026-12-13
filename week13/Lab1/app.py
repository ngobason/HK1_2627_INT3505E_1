import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request, abort

VERSION = "2026-08-31"
# (quota, USD per 1,000 calls over quota)
T = {"free": (10_000, 0.50), "pro": (1_000_000, 0.30), "ent": (None, 0.10)}


def create_app(db_path=None):
    app = Flask(__name__)
    database = db_path or Path(__file__).with_name("usage.db")

    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE IF NOT EXISTS usage (cid TEXT PRIMARY KEY, calls INTEGER NOT NULL)")
        db.executemany("INSERT OR IGNORE INTO usage VALUES (?, ?)",
                       [("c1", 5000), ("c2", 15000), ("c3", 1250000)])

    def _call_count(cid):
        with sqlite3.connect(database) as db:
            row = db.execute("SELECT calls FROM usage WHERE cid = ?", (cid,)).fetchone()
        return row[0] if row else 0

    @app.get("/api/v1/pricing")
    def get_pricing():
        response = jsonify({"v": VERSION, "tiers": T})
        response.headers["X-Pricing-Version"] = VERSION
        response.headers["Cache-Control"] = "public, max-age=60"
        return response

    @app.get("/api/v1/usage/<cid>")
    def get_usage(cid):
        info = T.get(request.args.get("tier", "free"))
        if info is None:
            abort(400)
        quota, rate = info
        calls = _call_count(cid)
        billable = 0 if quota is None else max(0, calls - quota)
        response = jsonify(cid=cid, calls=calls,
                           cost_usd=round(billable / 1000 * rate, 4), v=VERSION)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Pricing-Version"] = VERSION
        return response

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
