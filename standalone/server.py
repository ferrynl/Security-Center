"""Standalone diagnostics UI. Only the Supervisor ingress proxy may connect."""
import ipaddress
import json
import logging
from security_center.migration_http import empty_request
import os
from collections import deque
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from security_center import cpu_snapshot, memory_snapshot
from security_center.runtime_checks import check_runtime
from security_center.evidence import collect_pro
from security_center.pro_reports import MAX_BYTES as REPORT_BYTES, app_coverage, normalize, read_reports, write_reports
from security_center.pro_export import export_diagnostics
from security_center import migration_handoff
from security_center import security_history, exchange
from security_center.supervisor import fetch_incidents
from security_center.history import CORE_LIMIT, HARDWARE_LIMITS, load_history, save_history
from security_center.apps import collect_apps
from security_center.hardware import hardware_snapshot
from security_center.local_usage import scan_usage
from security_center.daily_storage import record_daily
from security_center.smart_snapshot import read_snapshot, record_history
from security_center.archive import load_archive, merge_archive
from security_center.storage import filesystem_usage, backup_inventory, supervisor_disk_usage, disk_health, backup_coverage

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
BUILD = {"version": os.environ.get("SC_VERSION", "0.2.0-beta.5"), "sha": os.environ.get("SC_BUILD_SHA", "unknown")}
PAGE = Path(__file__).with_name("index.html").read_bytes()
SECURITY_PATH = HISTORY_PATH.with_name("security-history.json")
REPORT_PATH = HISTORY_PATH.with_name("app-security-reports.json")
SECURITY_ROWS = security_history.load(SECURITY_PATH)
REPORTS = read_reports(REPORT_PATH)
SECURITY_STORAGE = "collecting"
FEEDS = {}
CVE = {"status": "unavailable"}


def security_report():
    """Called under LOCK; returned observations contain only scoped fields."""
    runtime = check_runtime(HISTORY_PATH.parent)
    security_checks = [row for row in runtime["checks"] if row["key"] in security_history.LOCAL_KEYS]
    reports = dict(REPORTS)
    for slug, feed in FEEDS.items():
        if "report" in feed:
            reports[slug] = feed["report"]
    now = time.time()
    apps = exchange.apply_scans(app_coverage(APPS.get("apps", []), reports, now=now), FEEDS, now)
    for app in apps:
        if FEEDS.get(app["slug"], {}).get("report", False) is None:
            app["status"] = "feed_unavailable"
    scan = CVE
    if scan["status"] == "matched_build" and not 0 <= now - scan["scanned_at"] <= exchange.MAX_AGE:
        scan = {"status": "stale"}
    cve_status = "unknown"
    if scan["status"] == "matched_build":
        cve_status = "warning" if scan["total"] else "ok"
        # A matching release scan is not an attestation of the installed image digest.
    security_checks.append({"key": "installed_image_cves", "status": cve_status})
    coverage_status = "unknown"
    statuses = [check["status"] for app in apps for check in app["checks"]]
    if any(status in ("warning", "error") for status in statuses):
        coverage_status = "warning"
    security_checks.append({"key": "other_app_security_checks", "status": coverage_status})
    return {"build": BUILD, "sampled_at": time.time(), "checks": security_checks,
            "scope": "Pro runtime, Pro release scan and opt-in app reports and independently matched image scans",
            "inventory_status": "available" if APPS.get("status") not in (None, "unavailable") else "unavailable",
            "cve": scan, "apps": apps, "history": SECURITY_ROWS, "history_storage": SECURITY_STORAGE}


def collect_feeds():
    global FEEDS
    while True:
        with LOCK:
            apps = list(APPS.get("apps", []))
        updated = exchange.collect(HISTORY_PATH.parent, apps)
        with LOCK:
            FEEDS = updated
        time.sleep(60)


def collect_security():
    global CVE, SECURITY_ROWS, SECURITY_STORAGE
    next_scan = 0
    while True:
        evidence = None
        if time.monotonic() >= next_scan:
            evidence = collect_pro(BUILD)
            next_scan = time.monotonic() + (900 if evidence["status"] == "matched_build" else 60)
        with LOCK:
            if evidence is not None:
                CVE = evidence
            SECURITY_ROWS, SECURITY_STORAGE = security_history.record(SECURITY_PATH, SECURITY_ROWS, security_report())
        time.sleep(60)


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
        with LOCK:
            app_snapshot = list(APPS.get('apps', []))
        coverage = backup_coverage(token, app_snapshot)
        visible = scan_usage('/data')
        daily = record_daily(HISTORY_PATH.with_name('daily-storage.json'), visible)
        report = {'sampled_at': time.time(), 'filesystem': filesystem_usage(), 'backups': {**backup_inventory(token), 'coverage': coverage}, 'attribution': attribution, 'hardware': hardware_snapshot(), 'visible_files': visible, 'daily_database': daily, 'disk_health': disk_health(token)}
        smart = read_snapshot()
        report['smart'] = smart
        report['smart_history'] = record_history(HISTORY_PATH.with_name('smart-history.json'), smart)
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

    def do_POST(self):
        if ipaddress.ip_address(self.client_address[0]) != INGRESS:
            return self.reply(403, b'{"error":"Ingress required"}')
        if self.path in ("/api/migration/prepare","/api/migration/remove"):
            if self.headers.get("X-Security-Center-Migration")!="1" or not empty_request(self):
                self.close_connection = True
                logging.warning("Migration request rejected: invalid header or HTTP body framing")
                return self.reply(400,b'{"error":"Invalid migration request"}')
            try:
                if self.path.endswith("/prepare"):
                    with LOCK:
                        rows=sorted([row for row in ARCHIVE if not HISTORY or row["sampled_at"]<HISTORY[0]["sampled_at"]]+list(HISTORY),key=lambda row:row["sampled_at"])
                        security_rows=list(SECURITY_ROWS)
                    result=migration_handoff.publish(rows,os.environ.get("SC_SMART_ENABLED")=="1" if "SC_SMART_ENABLED" in os.environ else None,security_history=security_rows)
                else:
                    result=migration_handoff.remove()
                return self.reply(200,json.dumps(result).encode())
            except (OSError,ValueError,TypeError) as error:
                logging.warning("Local migration handoff failed (%s)", type(error).__name__)
                return self.reply(400,b'{"error":"Local migration handoff unavailable"}')
        if self.path != "/api/security/reports":
            return self.reply(404, b'{"error":"Not found"}')
        if (self.headers.get("X-Security-Center-Import") != "1"
                or self.headers.get_content_type() != "application/json"):
            return self.reply(415, b'{"error":"Security Center JSON request required"}')
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if not 0 < size <= REPORT_BYTES:
            return self.reply(413, b'{"error":"Report is too large or empty"}')
        deadline = time.monotonic() + 8
        data = bytearray()
        try:
            while len(data) < size and time.monotonic() < deadline:
                chunk = self.rfile.read1(min(8192, size - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
            if len(data) != size:
                raise ValueError()
            request = json.loads(data)
            if not isinstance(request, dict) or not isinstance(request.get("slug"), str):
                raise ValueError()
        except (OSError, ValueError, RecursionError):
            return self.reply(400, b'{"error":"Invalid report request"}')
        with LOCK:
            return_status, response = self.change_report(request)
        return self.reply(return_status, json.dumps(response).encode())

    def change_report(self, request):
        global REPORTS, SECURITY_ROWS, SECURITY_STORAGE
        slug = request["slug"]
        next_reports = dict(REPORTS)
        if request.get("remove") is True:
            next_reports.pop(slug, None)
        else:
            app = next((row for row in APPS.get("apps", []) if row["slug"] == slug), None)
            if not app:
                return 409, {"error": "Select an installed app with a known version"}
            try:
                report = normalize(slug, request.get("report"))
            except ValueError as exc:
                return 400, {"error": str(exc)}
            if report["version"] != app.get("version"):
                return 409, {"error": "The report version does not match the installed app"}
            next_reports[slug] = report
        if not write_reports(REPORT_PATH, next_reports):
            return 503, {"error": "Report storage unavailable"}
        REPORTS = next_reports
        SECURITY_ROWS, SECURITY_STORAGE = security_history.record(SECURITY_PATH, SECURITY_ROWS, security_report())
        return 200, {"status": "saved"}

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
                           '/api/security': security_report,
                           '/api/export': lambda: export_diagnostics(build=BUILD, now=time.time(), health=CACHE,
                                history=HISTORY, incidents=INCIDENTS, security=security_report(), apps=APPS, storage=STORAGE)}[self.path]()
                data = json.dumps(payload, allow_nan=False).encode()
            return self.reply(200, data)
        return self.reply(404, b'{"error":"Not found"}')


if __name__ == "__main__":
    threading.Thread(target=collect, daemon=True).start()
    threading.Thread(target=collect_logs, daemon=True).start()
    threading.Thread(target=collect_app_stats, daemon=True).start()
    threading.Thread(target=collect_storage, daemon=True).start()
    threading.Thread(target=collect_feeds, daemon=True).start()
    threading.Thread(target=collect_security, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8099), Handler).serve_forever()
