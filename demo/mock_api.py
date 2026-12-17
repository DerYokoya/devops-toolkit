#!/usr/bin/env python3
"""Minimal mock REST API for exercising api_report.py and health_check.py.

Stdlib only so it runs on a bare python:alpine image. Endpoints:

  GET /health   -> 200 {"status": "ok"}
  GET /items    -> paginated JSON (5 per page, 12 records total)
  GET /broken   -> always 500, for health_check down-detection demos
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PAGE_SIZE = 5
TOTAL_RECORDS = 12

RECORDS = [
    {
        "id": index,
        "name": f"item-{index:02d}",
        "owner": {
            "name": f"owner-{index % 3}",
            "email": f"owner{index % 3}@example.test",
        },
        "tags": ["alpha", "beta"] if index % 2 else ["gamma"],
        "created_at": f"2026-01-{index % 28 + 1:02d}T00:00:00Z",
    }
    for index in range(1, TOTAL_RECORDS + 1)
]


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            self._send_json({"status": "ok"})
        elif path == "/items":
            page = int(parse_qs(urlparse(self.path).query).get("page", ["1"])[0])
            start = (page - 1) * PAGE_SIZE
            items = RECORDS[start : start + PAGE_SIZE]
            has_next = start + PAGE_SIZE < TOTAL_RECORDS
            self._send_json(
                {
                    "items": items,
                    "page": page,
                    "total": TOTAL_RECORDS,
                    "next": f"/items?page={page + 1}" if has_next else None,
                }
            )
        elif path == "/broken":
            self._send_json({"error": "deliberate failure"}, status=500)
        else:
            self._send_json({"error": "not found"}, status=404)

    def log_message(self, *_args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("mock-api listening on http://localhost:8000")
    server.serve_forever()
