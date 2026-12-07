import hashlib
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

SECRET = os.environ.get("WEBHOOK_SECRET", "local-demo-secret").encode()
failed_once = set()
processed = set()
revenue = 0


class Receiver(BaseHTTPRequestHandler):
    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        global revenue
        if self.path != "/webhook":
            return self.reply(404, {"error": "not_found"})

        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        expected = "sha256=" + hmac.new(SECRET, raw, hashlib.sha256).hexdigest()
        signature = self.headers.get("X-Webhook-Signature", "")
        if not hmac.compare_digest(signature.encode(), expected.encode()):
            return self.reply(401, {"error": "invalid_signature"})

        try:
            event = json.loads(raw)
            event_id = event["id"]
            amount = event["data"]["amount"]
            if (not isinstance(event_id, str) or not event_id
                    or event["type"] != "payment.paid"
                    or event["data"]["status"] != "paid"
                    or type(amount) is not int or amount <= 0
                    or event["data"]["currency"] != "VND"):
                raise ValueError
        except (ValueError, TypeError, KeyError):
            return self.reply(400, {"error": "invalid_event"})

        if event_id not in failed_once:
            failed_once.add(event_id)
            print(f"{event_id}: simulated HTTP 500", flush=True)
            return self.reply(500, {"error": "temporary_failure"})

        if event_id in processed:
            print(f"{event_id}: duplicate ignored; revenue={revenue}", flush=True)
            return self.reply(200, {"status": "duplicate", "revenue": revenue})

        revenue += amount
        processed.add(event_id)
        print(f"{event_id}: processed once; revenue={revenue}", flush=True)
        return self.reply(200, {"status": "processed", "revenue": revenue})


if __name__ == "__main__":
    print("Receiver listening on http://127.0.0.1:8003/webhook", flush=True)
    with HTTPServer(("127.0.0.1", 8003), Receiver) as server:
        server.serve_forever()
