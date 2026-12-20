"""Run the whole app on your laptop, no AWS account needed.

DynamoDB and SNS are simulated in memory (moto). The agent uses Bedrock if
you have AWS credentials and USE_BEDROCK=1, otherwise the fixed messages.

    pip install -r backend/requirements.txt "moto[server]"
    python scripts/local_server.py          # then open http://localhost:8000
"""

import os
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

use_bedrock = os.environ.get("USE_BEDROCK") == "1"
if not use_bedrock:
    os.environ.update(AWS_ACCESS_KEY_ID="local", AWS_SECRET_ACCESS_KEY="local", AGENT_DISABLED="1")
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("TABLE_NAME", "sardi-local")

if use_bedrock:
    # Real Bedrock for the agent; DynamoDB and SNS go to a local moto server.
    from moto.server import ThreadedMotoServer  # noqa: E402

    ThreadedMotoServer(ip_address="127.0.0.1", port=5055, verbose=False).start()
    os.environ["AWS_ENDPOINT_URL_DYNAMODB"] = "http://127.0.0.1:5055"
    os.environ["AWS_ENDPOINT_URL_SNS"] = "http://127.0.0.1:5055"
else:
    from moto import mock_aws  # noqa: E402

    mock_aws().start()

import boto3  # noqa: E402

boto3.client("dynamodb").create_table(
    TableName=os.environ["TABLE_NAME"],
    BillingMode="PAY_PER_REQUEST",
    AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
    KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
)
os.environ["ALERT_TOPIC_ARN"] = boto3.client("sns").create_topic(Name="alerts")["TopicArn"]

from handlers import api  # noqa: E402

ROUTES = [(m, re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", p) + "$"), f"{m} {p}") for m, p in
          (r.split(" ", 1) for r in list(api.ROUTES) + list(api.DEMO_ROUTES))]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT / "frontend"), **kw)

    def end_headers(self):
        # Never let a proxy in front (e.g. a CloudFront port preview) cache anything.
        self.send_header("cache-control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))

    def _api(self, method):
        url = urlparse(self.path)
        path = url.path[len("/api"):]
        for m, rx, key in ROUTES:
            match = rx.match(path)
            if m == method and match:
                length = int(self.headers.get("content-length") or 0)
                event = {
                    "routeKey": key,
                    "pathParameters": match.groupdict(),
                    "queryStringParameters": {k: v[0] for k, v in parse_qs(url.query).items()} or None,
                    "body": self.rfile.read(length).decode() if length else None,
                }
                res = api.handler(event, None)
                return self._send(res["statusCode"], res["body"].encode())
        self._send(404, b'{"error":"no route"}')

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self._api("GET")
        if self.path.split("?")[0] == "/config.js":
            js = 'window.SARDI_CONFIG = { API_BASE: "api", ELDER_ID: "kamla" };'  # relative, works behind a proxy path
            return self._send(200, js.encode(), "application/javascript")
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            return self._api("POST")
        self._send(404, b"")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"Sardi Saathi running at http://localhost:{port}  (agent: {'Bedrock' if use_bedrock else 'fixed messages'})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
