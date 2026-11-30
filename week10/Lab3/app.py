from flask import Flask, jsonify
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)

# Tu dong thu thap HTTP metrics
metrics = PrometheusMetrics(app)


@app.post("/orders")
def create_order():
    return jsonify({"id": 42}), 201


@app.get("/health")
def health():
    return "ok", 200


if __name__ == "__main__":
    app.run(debug=False)
