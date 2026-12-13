from pathlib import Path

from flask import Flask
from sqlalchemy import URL, create_engine

from analytics import install_analytics


def create_app(db_path=None):
    app = Flask(__name__)
    database = db_path or Path(__file__).with_name("analytics.db")
    engine = create_engine(URL.create("sqlite", database=str(database)))
    app.extensions["analytics_engine"] = engine
    install_analytics(app, engine)

    @app.get("/api/v1/products")
    def get_products():
        return {"products": [{"id": 1, "name": "Book"}]}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
