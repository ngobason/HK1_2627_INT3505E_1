import time

import requests


class APIError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(f"{status} {code}: {message}")
        self.code, self.status = code, status


class UetShopClient:
    def __init__(self, api_key, base="http://localhost:5000", retries=3, timeout=10):
        if not isinstance(api_key, str) or not api_key.startswith(("sk_test_", "sk_live_")):
            raise ValueError("API key must start with sk_test_ or sk_live_")
        if not isinstance(retries, int) or retries < 1:
            raise ValueError("retries must be a positive integer")
        self.session = requests.Session()
        self.session.headers["Authorization"] = f"Bearer {api_key}"
        self.base = base.rstrip("/")
        self.retries, self.timeout = retries, timeout

    def _request(self, method, path, **kwargs) -> dict:
        for i in range(self.retries):
            response = self.session.request(
                method, f"{self.base}{path}", timeout=self.timeout, **kwargs
            )
            status = response.status_code
            if status == 429 or 500 <= status < 600:
                if i + 1 == self.retries:
                    raise APIError("max_retries", "exhausted", status)
                time.sleep(2 ** i)
                continue
            if response.ok:
                return response.json()
            try:
                body = response.json()
            except ValueError:
                body = {}
            error = body.get("error", {}) if isinstance(body, dict) else {}
            if isinstance(error, str):
                error = {"message": error}
            if not isinstance(error, dict):
                error = {}
            raise APIError(error.get("code", "http_error"),
                           error.get("message", response.text), status)

    def pricing(self) -> dict:
        return self._request("GET", "/api/v1/pricing")
