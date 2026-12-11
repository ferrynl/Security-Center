"""Bounded Supervisor inventory and per-app stats; no external destinations."""
import http.client
import json
import math
import re
import time

SLUG = re.compile(r"[a-zA-Z0-9_]{1,128}")
MAX_APPS = 32


def get_data(path, token):
    if not token:
        return None
    conn = http.client.HTTPConnection("supervisor", timeout=3)
    try:
        conn.request("GET", path, headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            return None
        deadline = time.monotonic() + 5
        raw = bytearray()
        while len(raw) <= 262144:
            if time.monotonic() >= deadline:
                return None
            chunk = response.read1(min(8192, 262145-len(raw)))
            if not chunk:
                break
            raw.extend(chunk)
        if len(raw) > 262144:
            return None
        obj = json.loads(raw)
        return obj.get("data") if isinstance(obj, dict) and obj.get("result") == "ok" else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        conn.close()


def number(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def collect_apps(token, reader=get_data, progress=None):
    inventory = reader("/addons", token)
    if not isinstance(inventory, dict) or not isinstance(inventory.get("addons"), list):
        return {"status": "unavailable", "apps": [], "tunnel": "unknown"}
    rows = []
    tunnel = "not_detected"
    valid = [a for a in inventory["addons"] if isinstance(a, dict) and isinstance(a.get("slug"), str) and SLUG.fullmatch(a["slug"])]
    for app in valid[:MAX_APPS]:
        slug = app["slug"]
        state = app.get("state")
        state = state if state in ("started", "stopped", "error", "unknown") else "unknown"
        stats = None
        stats = stats if isinstance(stats, dict) else {}
        rows.append({"slug": slug, "state": state, "cpu_percent": number(stats.get("cpu_percent")),
                     "memory_bytes": number(stats.get("memory_usage")),
                     "memory_percent": number(stats.get("memory_percent"))})
        if "cloudflare" in slug.lower():
            tunnel = "app_" + state
    def publish(status):
        return {"status":status,"apps":[dict(row) for row in rows],"tunnel":tunnel,"tunnel_scope":"add-on process state only; public tunnel connectivity not verified"}
    if progress:
        progress(publish("collecting_stats"))
    deadline=time.monotonic()+25
    incomplete=False
    for row in rows:
        if row["state"]!="started":
            continue
        if time.monotonic()>=deadline:
            incomplete=True
            break
        stats=reader("/addons/"+row["slug"]+"/stats",token)
        if isinstance(stats,dict):
            row.update(cpu_percent=number(stats.get("cpu_percent")),memory_bytes=number(stats.get("memory_usage")),memory_percent=number(stats.get("memory_percent")))
        else:
            incomplete=True
        if progress:
            progress(publish("collecting_stats"))
    return {"status": "partial" if incomplete or len(valid)>MAX_APPS else "ok", "apps": rows, "tunnel": tunnel,
            "tunnel_scope": "add-on process state only; public tunnel connectivity not verified"}
