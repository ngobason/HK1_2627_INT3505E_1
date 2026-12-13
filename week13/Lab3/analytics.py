from datetime import datetime, timedelta, timezone
from time import perf_counter

from flask import g, request
from sqlalchemy import Column, DateTime, Float, Integer, String, func, select
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ApiEvent(Base):
    __tablename__ = "api_events"

    id = Column(Integer, primary_key=True)
    customer_id = Column(String(64), nullable=False, index=True)
    endpoint = Column(String(128), nullable=False, index=True)
    status = Column(Integer, nullable=False, index=True)
    latency_ms = Column(Float, nullable=False)
    ts = Column(DateTime, nullable=False, default=utc_now, index=True)


def install_analytics(app, engine):
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    @app.before_request
    def start_timer():
        g.t0 = perf_counter()

    @app.after_request
    def log_event(response):
        if request.path in ("/health", "/api/v1/health") or request.path.startswith(
            ("/admin/", "/api/v1/admin/")
        ):
            return response

        with Session.begin() as db:
            db.add(ApiEvent(
                customer_id=request.headers.get("X-Customer-Id", "anon"),
                endpoint=request.endpoint or "?",
                status=response.status_code,
                latency_ms=(perf_counter() - g.t0) * 1000,
            ))
        return response

    @app.get("/api/v1/admin/metrics")
    def get_metrics():
        now = utc_now()
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        with Session() as db:
            today = db.scalar(select(func.count(ApiEvent.id)).where(
                ApiEvent.ts >= midnight, ApiEvent.ts <= now
            ))
            mau = db.scalar(select(func.count(func.distinct(ApiEvent.customer_id))).where(
                ApiEvent.ts >= now - timedelta(days=30), ApiEvent.ts <= now
            ))
        return {"today_calls": today, "api_mau_30d": mau}
