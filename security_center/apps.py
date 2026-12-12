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


def version_field(value):
    return value if isinstance(value,str) and re.fullmatch(r"[a-zA-Z0-9._+-]{1,128}",value) else None

def boolean_field(value):
    return value if type(value) is bool else None

def number(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def collect_apps(token, reader=get_data, progress=None, cache=None, budget=25):
    """Rotate oldest attempted apps first; keep bounded, timestamped successful samples."""
    cache = {} if cache is None else cache
    inventory = reader("/addons", token)
    if not isinstance(inventory, dict) or not isinstance(inventory.get("addons"), list):
        return {"status": "unavailable", "apps": [], "tunnel": "unknown"}
    valid = [a for a in inventory["addons"] if isinstance(a, dict) and isinstance(a.get("slug"), str) and SLUG.fullmatch(a["slug"])]
    rows = []
    tunnel = "not_detected"
    seen = set()
    for app in valid[:128]:
        slug = app["slug"]
        if slug in seen:
            continue
        seen.add(slug)
        state = app.get("state")
        state = state if state in ("started", "stopped", "error", "unknown") else "unknown"
        name = app.get("name")
        name = name[:120] if isinstance(name,str) and name.strip() else slug
        if state != "started":
            cache.pop(slug,None)
        previous = cache.get(slug,{})
        sample = previous.get("sample",{})
        if time.time()-sample.get("sampled_at",0)>900:
            sample = {}
        rows.append({"slug":slug,"name":name,"state":state,
                     "version": version_field(app.get("version")), "version_latest": version_field(app.get("version_latest")),
                     "update_available": boolean_field(app.get("update_available")),
                     "protection": boolean_field(app.get("protected")),
                     "cpu_percent":sample.get("cpu_percent"),"memory_bytes":sample.get("memory_bytes"),
                     "memory_percent":sample.get("memory_percent"),"sampled_at":sample.get("sampled_at"),
                     "measurement_status":"cached" if sample else ("pending" if state=="started" else "not_running")})
        if "cloudflare" in slug.lower():
            tunnel = "app_"+state
    for slug in list(cache):
        if slug not in seen:
            cache.pop(slug,None)
    running = [row for row in rows if row["state"]=="started"]
    def publish(status):
        measured=sum(row["cpu_percent"] is not None and row["memory_bytes"] is not None for row in running)
        return {"status":status,"apps":[dict(row) for row in rows],"tunnel":tunnel,
                "measured":measured,"running":len(running),
                "tunnel_scope":"add-on process state only; public tunnel connectivity not verified"}
    if progress:
        progress(publish("collecting_stats"))
    deadline=time.monotonic()+budget
    order=sorted(running,key=lambda row:cache.get(row["slug"],{}).get("attempted",-1))
    for row in order[:MAX_APPS]:
        if time.monotonic()>=deadline:
            break
        entry=cache.setdefault(row["slug"],{})
        entry["attempted"]=time.monotonic()
        stats=reader("/addons/"+row["slug"]+"/stats",token)
        if isinstance(stats,dict):
            sample={"cpu_percent":number(stats.get("cpu_percent")),"memory_bytes":number(stats.get("memory_usage")),
                    "memory_percent":number(stats.get("memory_percent")),"sampled_at":time.time()}
            if sample["cpu_percent"] is not None and sample["memory_bytes"] is not None:
                entry["sample"]=sample
                row.update(sample,measurement_status="fresh")
            else:
                row["measurement_status"]="cached" if row["sampled_at"] else "unavailable"
        else:
            row["measurement_status"]="cached" if row["sampled_at"] else "unavailable"
        if progress:
            progress(publish("collecting_stats"))
    complete=all(row["cpu_percent"] is not None and row["memory_bytes"] is not None for row in running)
    return publish("ok" if complete and len(valid)<=128 else "partial")
