from app import app

def test_healthz_status():
    client = app.test_client()
    response = client.get("/healthz")

    assert response.status_code == 200

def test_healthz_response():
    client = app.test_client()
    response = client.get("/healthz")

    assert response.get_json() == {"status": "ok"}
