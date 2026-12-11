"""Small HTTP server: JSON API plus the static dashboard in ../web."""
import json
import os
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")


def make_handler(store):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=WEB_DIR, **kw)

        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            if not url.path.startswith("/api/"):
                return super().do_GET()
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            end = float(q.get("end", time.time()))
            start = float(q.get("start", end - 7 * 86400))
            users = store.users()
            demo = any(u["id"] == "__demo__" for u in users)
            users = [u for u in users if u["id"] != "__demo__"]
            if url.path == "/api/users":
                return self._json({"users": users, "simulated": demo})
            if url.path == "/api/intervals":
                return self._json({"intervals": store.intervals(start, end), "simulated": demo})
            if url.path == "/api/summary":
                tz = int(q.get("tz", 0))
                return self._json({**store.summary(start, end, tz), "simulated": demo})
            self._json({"error": "not found"}, 404)

    return Handler


def serve(store, host="127.0.0.1", port=8000):
    httpd = ThreadingHTTPServer((host, port), make_handler(store))
    print(f"Dashboard: http://{host}:{port}")
    httpd.serve_forever()
