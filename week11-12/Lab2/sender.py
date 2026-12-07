import hashlib
import hmac
import json
import os
import random
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

URL = "http://127.0.0.1:8003/webhook"
SECRET = os.environ.get("WEBHOOK_SECRET", "local-demo-secret").encode()


def send(body):
    signature = "sha256=" + hmac.new(SECRET, body, hashlib.sha256).hexdigest()
    request = Request(URL, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "X-Webhook-Signature": signature,
    })
    try:
        with urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)
    except (URLError, TimeoutError):
        return 0, {"error": "connection_failure"}


def main():
    event = {
        "id": f"evt_{uuid4().hex}",
        "type": "payment.paid",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "data": {
            "payment_id": "pay_001", "merchant_id": "m_001",
            "order_id": "ord_001", "amount": 150000,
            "currency": "VND", "status": "paid",
        },
    }
    body = json.dumps(event).encode()
    print(f"Event ID: {event['id']}", flush=True)
    for attempt in range(1, 4):
        status, result = send(body)
        print(f"Attempt {attempt}: HTTP {status} {result}", flush=True)
        if 200 <= status < 300:
            break
        if attempt == 3 or status not in (0, 408, 500, 502, 503, 504):
            raise SystemExit("Delivery failed")
        delay = 2 ** (attempt - 1) + random.uniform(0, 0.2)
        print(f"Retry after {delay:.2f}s", flush=True)
        time.sleep(delay)

    # Gửi lại cùng event để kiểm tra receiver không cộng doanh thu lần hai.
    duplicate_status, duplicate = send(body)
    print(f"Redelivery: HTTP {duplicate_status} {duplicate}", flush=True)
    if (attempt == 2 and status == 200 and result.get("status") == "processed"
            and duplicate_status == 200 and duplicate.get("status") == "duplicate"
            and duplicate.get("revenue") == result.get("revenue")):
        print("PASS: retry and deduplication", flush=True)
    else:
        raise SystemExit("FAIL: unexpected demo result")


if __name__ == "__main__":
    main()
