from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from analytics import ApiEvent, utc_now
from app import create_app


@pytest.fixture
def app(tmp_path):
    application = create_app(tmp_path / "test.db")
    application.config.update(TESTING=True)
    yield application
    application.extensions["analytics_engine"].dispose()


def test_counts_and_exclusions(app):
    client = app.test_client()
    for cid in ("c1", "c1", "c2"):
        assert client.get("/api/v1/products", headers={"X-Customer-Id": cid}).status_code == 200
    client.get("/health")
    for _ in range(2):
        assert client.get("/api/v1/admin/metrics").json == {
            "today_calls": 3, "api_mau_30d": 2
        }


def test_event_fields(app):
    client = app.test_client()
    client.get("/api/v1/products", headers={"X-Customer-Id": "c1"})
    client.get("/missing", headers={"X-Customer-Id": "c2"})
    with Session(app.extensions["analytics_engine"]) as db:
        rows = db.scalars(select(ApiEvent).order_by(ApiEvent.id)).all()
        assert len(rows) == 2
        assert (rows[0].customer_id, rows[0].endpoint, rows[0].status) == ("c1", "get_products", 200)
        assert (rows[1].customer_id, rows[1].status) == ("c2", 404)
        assert all(row.latency_ms >= 0 and row.ts is not None for row in rows)


def test_time_windows(app):
    now = utc_now()
    with Session(app.extensions["analytics_engine"]) as db:
        for cid, age in (("c1", 0), ("c1", 2), ("c2", 5), ("c3", 31)):
            db.add(ApiEvent(customer_id=cid, endpoint="get_products", status=200,
                            latency_ms=1.0, ts=now - timedelta(days=age)))
        db.commit()
    assert app.test_client().get("/api/v1/admin/metrics").json == {
        "today_calls": 1, "api_mau_30d": 2
    }
