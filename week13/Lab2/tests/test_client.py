from unittest.mock import Mock, patch

import pytest

from uetshop_sdk import APIError, UetShopClient


def response(status, body):
    result = Mock(status_code=status, ok=200 <= status < 400, text=str(body))
    result.json.return_value = body
    return result


@pytest.fixture
def client():
    return UetShopClient("sk_test_demo")


def test_pricing(client):
    client.session.request = Mock(return_value=response(200, {"tiers": {}}))
    assert client.pricing() == {"tiers": {}}
    client.session.request.assert_called_once_with(
        "GET", "http://localhost:5000/api/v1/pricing", timeout=10
    )
    assert client.session.headers["Authorization"] == "Bearer sk_test_demo"


@pytest.mark.parametrize("status", [429, 503])
def test_retry(client, status):
    client.session.request = Mock(side_effect=[response(status, {}), response(status, {}), response(200, {"v": "2026-08-31"})])
    with patch("uetshop_sdk.client.time.sleep") as sleep:
        assert client.pricing() == {"v": "2026-08-31"}
    assert client.session.request.call_count == 3
    assert [call.args[0] for call in sleep.call_args_list] == [1, 2]


def test_no_retry_401(client):
    client.session.request = Mock(return_value=response(401, {"error": {"code": "unauthorized", "message": "Invalid key"}}))
    with patch("uetshop_sdk.client.time.sleep") as sleep:
        with pytest.raises(APIError) as exc:
            client.pricing()
    assert (exc.value.code, exc.value.status) == ("unauthorized", 401)
    assert client.session.request.call_count == 1
    sleep.assert_not_called()


def test_retry_exhausted(client):
    client.session.request = Mock(return_value=response(503, {}))
    with patch("uetshop_sdk.client.time.sleep") as sleep:
        with pytest.raises(APIError) as exc:
            client.pricing()
    assert (exc.value.code, exc.value.status) == ("max_retries", 503)
    assert client.session.request.call_count == 3
    assert sleep.call_count == 2


def test_invalid_key():
    with pytest.raises(ValueError):
        UetShopClient("invalid")
