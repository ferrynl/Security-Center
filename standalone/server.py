"""Standalone diagnostics UI. Only the Supervisor ingress proxy may connect."""
import ipaddress
import json
import os
from collections import deque
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from security_center import cpu_snapshot, memory_snapshot
from security_center.runtime_checks import check_runtime
from security_center.supervisor import fetch_incidents
from security_center.history import CORE_LIMIT, HARDWARE_LIMITS, load_history, save_history
from security_center.apps import collect_apps
from security_center.hardware import hardware_snapshot
from security_center.local_usage import scan_usage
from security_center.daily_storage import record_daily
from security_center.archive import load_archive, merge_archive
from security_center.storage import filesystem_usage, backup_inventory, supervisor_disk_usage, disk_health

INGRESS = ipaddress.ip_address("172.30.32.2")
LOCK = threading.Lock()
CACHE = {}
HISTORY_PATH = Path(os.environ.get('SC_HISTORY_PATH', '/data/security-center/history.json'))
HISTORY = deque(load_history(HISTORY_PATH), maxlen=1440)
ARCHIVE_PATH = HISTORY_PATH.with_name('hourly.json')
ARCHIVE = load_archive(ARCHIVE_PATH)
INCIDENTS = {}
APPS = {}
STORAGE = {}
LOG_INTERVAL = 300
BUILD = {"version": os.environ.get("SC_VERSION", "0.2.0-beta.1"), "sha": os.environ.get("SC_BUILD_SHA", "unknown")}
PAGE = Path(__file__).with_name("index.html").read_bytes()


def collect():
    global ARCHIVE
    _, previous = cpu_snapshot(None)
    time.sleep(1)
    first = True
    while True:
        cpu, previous = cpu_snapshot(previous)
        snapshot = {"cpu": cpu, "memory": memory_snapshot(), "sampled_at": time.time()}
        record = first or not HISTORY or snapshot['sampled_at'] - HISTORY[-1]['sampled_at'] >= 60
        if record:
            snapshot['hardware'] = hardware_snapshot()
            snapshot['history_core_limit'] = CORE_LIMIT
        with LOCK:
            CACHE.update(snapshot)
            if record:
                HISTORY.append({
                    'sampled_at': snapshot['sampled_at'],
                    'cpu': cpu['utilization_percent'],
                    'ram': snapshot['memory']['ram']['used_percent'],
                    'swap': snapshot['memory']['swap']['used_percent'],
                    'cores': dict(list(cpu['cores'].items())[:CORE_LIMIT]),
                    'cpu_pressure': (cpu.get('pressure_percent') or {}).get('some', {}).get('avg300'),
                    'memory_pressure': (snapshot['memory']['pressure_percent'].get('memory') or {}).get('some', {}).get('avg300'),
                    'io_pressure': (snapshot['memory']['pressure_percent'].get('io') or {}).get('some', {}).get('avg300'),
                    **{key: snapshot['hardware'][key] for key in HARDWARE_LIMITS},
                })
                persist = list(HISTORY)
                first = False
        if record:
            updated = merge_archive(ARCHIVE, persist)
            if updated != ARCHIVE and save_history(ARCHIVE_PATH, updated):
                with LOCK:
                    ARCHIVE = updated
            saved = save_history(HISTORY_PATH, persist)
            with LOCK:
                CACHE['history_storage'] = 'ok' if saved else 'unavailable'
        time.sleep(5)


def collect_logs():
    token = os.environ.get('SUPERVISOR_TOKEN', '')
    while True:
        for source in ('core', 'supervisor', 'host'):
            report = fetch_incidents(source, token)
            with LOCK:
                INCIDENTS[source] = {'sampled_at': time.time(), **report}
        time.sleep(LOG_INTERVAL)


def collect_app_stats():
    token = os.environ.get('SUPERVISOR_TOKEN', '')
    app_cache = {}
    while True:
        def publish(report):
            with LOCK:
                APPS.clear()
                APPS.update({'sampled_at': time.time(), **report})
        report = collect_apps(token, progress=publish, cache=app_cache)
        publish(report)
        time.sleep(120)


def collect_storage():
    token = os.environ.get('SUPERVISOR_TOKEN', '')
    attribution = {'status':'collecting','items':[],'apps':[]}
    next_probe = 0
    while True:
        if time.monotonic() >= next_probe:
            next_probe = time.monotonic() + 21600
            attribution = supervisor_disk_usage(token)
        visible = scan_usage('/data')
        daily = record_daily(HISTORY_PATH.with_name('daily-storage.json'), visible)
        report = {'sampled_at': time.time(), 'filesystem': filesystem_usage(), 'backups': backup_inventory(token), 'attribution': attribution, 'hardware': hardware_snapshot(), 'visible_files': visible, 'daily_database': daily, 'disk_health': disk_health(token)}
        with LOCK:
            STORAGE.update(report)
        time.sleep(300)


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
        if self.path in ('/api/health', '/api/history', '/api/incidents', '/api/apps', '/api/storage', '/api/security', '/api/export'):
            with LOCK:
                payload = {'/api/health': lambda: {**CACHE, 'build': BUILD},
                           '/api/history': lambda: sorted([{**r, 'hourly': True} for r in ARCHIVE if not HISTORY or r['sampled_at'] < HISTORY[0]['sampled_at']] + list(HISTORY), key=lambda r:r['sampled_at']),
                           '/api/incidents': lambda: INCIDENTS,
                           '/api/apps': lambda: APPS,
                           '/api/storage': lambda: STORAGE,
                           '/api/security': lambda: check_runtime(HISTORY_PATH.parent),
                           '/api/export': lambda: {'schema_version': 2, 'build': BUILD, 'exported_at': time.time(), 'health': CACHE, 'history': list(HISTORY), 'incidents': INCIDENTS, 'security': check_runtime(HISTORY_PATH.parent), 'apps': APPS, 'storage': {k:v for k,v in STORAGE.items() if k != 'visible_files'}}}[self.path]()
                data = json.dumps(payload, allow_nan=False).encode()
            return self.reply(200, data)
        return self.reply(404, b'{"error":"Not found"}')


if __name__ == "__main__":
    threading.Thread(target=collect, daemon=True).start()
    threading.Thread(target=collect_logs, daemon=True).start()
    threading.Thread(target=collect_app_stats, daemon=True).start()
    threading.Thread(target=collect_storage, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8099), Handler).serve_forever()
