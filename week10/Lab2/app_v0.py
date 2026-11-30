from flask import Flask, jsonify

app = Flask(__name__)


@app.post("/items")
def create_item():
    return jsonify({
        "id": 42,
        "name": "book"
    }), 201


if __name__ == "__main__":
    app.run(debug=False)