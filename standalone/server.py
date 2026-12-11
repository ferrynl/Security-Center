"""Standalone diagnostics UI. Only the Supervisor ingress proxy may connect."""
import ipaddress
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from security_center import cpu_snapshot, memory_snapshot

INGRESS = ipaddress.ip_address("172.30.32.2")
LOCK = threading.Lock()
CACHE = {}
PAGE = Path(__file__).with_name("index.html").read_bytes()


def collect():
    previous = None
    while True:
        cpu, previous = cpu_snapshot(previous)
        snapshot = {"cpu": cpu, "memory": memory_snapshot(), "sampled_at": time.time()}
        with LOCK:
            CACHE.clear()
            CACHE.update(snapshot)
        time.sleep(10)


class Handler(BaseHTTPRequestHandler):
    server_version = "SecurityCenter"
    sys_version = ""
    timeout = 5

    def log_message(self, *_):
        pass

    def reply(self, status, body, kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'self'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if ipaddress.ip_address(self.client_address[0]) != INGRESS:
            return self.reply(403, b'{"error":"Ingress required"}')
        if self.path == "/":
            return self.reply(200, PAGE, "text/html; charset=utf-8")
        if self.path == "/app.js":
            return self.reply(200, Path(__file__).with_name("app.js").read_bytes(), "text/javascript; charset=utf-8")
        if self.path == "/style.css":
            return self.reply(200, Path(__file__).with_name("style.css").read_bytes(), "text/css; charset=utf-8")
        if self.path == "/api/health":
            with LOCK:
                data = json.dumps(CACHE, allow_nan=False).encode()
            return self.reply(200, data)
        return self.reply(404, b'{"error":"Not found"}')


if __name__ == "__main__":
    threading.Thread(target=collect, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8099), Handler).serve_forever()
