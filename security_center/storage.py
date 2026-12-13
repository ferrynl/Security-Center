"""Read-only bounded storage and backup inventory. No filesystem traversal."""
import math
import shutil
from datetime import datetime
from .apps import get_data


def filesystem_usage(path="/data"):
    try:
        total, used, free = shutil.disk_usage(path)
        return {"status": "ok", "scope": "filesystem containing app data",
                "total_bytes": total, "used_bytes": used, "free_bytes": free,
                "used_percent": round(100 * used / total, 2) if total else None}
    except OSError:
        return {"status": "unavailable", "scope": "filesystem containing app data"}


def backup_inventory(token, reader=get_data):
    data = reader("/backups", token)
    if not isinstance(data, dict) or not isinstance(data.get("backups"), list):
        return {"status": "unavailable", "backups": [], "growth": None}
    rows = []
    for item in data["backups"][:1000]:
        if not isinstance(item, dict):
            continue
        try:
            stamp = datetime.fromisoformat(item["date"])
            if stamp.tzinfo is None:
                continue
            date = stamp.isoformat()
        except (KeyError, ValueError, TypeError):
            continue
        size = item.get("size")
        if type(size) not in (int, float) or not math.isfinite(size) or size <= 0:
            size = None
        kind = item.get("type")
        kind = kind if kind in ("full", "partial") else "unknown"
        rows.append({"date": date, "size_mb": size, "type": kind})
    rows.sort(key=lambda row: datetime.fromisoformat(row["date"]), reverse=True)
    rows = rows[:100]
    growth = None
    if len(rows) >= 2:
        latest, previous = rows[:2]
        if latest["size_mb"] is not None and previous["size_mb"] is not None:
            change = 100 * (latest["size_mb"] / previous["size_mb"] - 1)
            if math.isfinite(change):
                growth = {"percent": round(change, 1),
                          "delta_mb": round(latest["size_mb"] - previous["size_mb"], 2),
                          "warning": change >= 50,
                          "scope": "reported adjacent backup sizes; contents not verified comparable"}
    return {"status": "partial" if len(data["backups"]) > 1000 else "ok",
            "backups": rows, "growth": growth,
            "size_scope": "Supervisor reported size in MB; not sum of physical storage copies"}

def byte_value(value):
    return value if type(value) is int and 0 <= value <= 2**63-1 else None


def supervisor_disk_usage(token, reader=get_data):
    """Read Supervisor disk tree. Caller schedules this expensive host calculation sparingly."""
    from .apps import SLUG
    data = reader("/host/disks/default/usage?max_depth=2", token)
    result = {"status": "unavailable", "items": [], "apps": [],
              "scope": "Supervisor reported allocated disk categories; app data and config only"}
    if not isinstance(data, dict) or not isinstance(data.get("children"), list):
        return result
    aliases = {"addons_data":"apps_data", "addons_config":"apps_config"}
    categories = ("system", "apps_data", "apps_config", "homeassistant", "backup", "media", "share", "ssl")
    apps = {}
    seen = set()
    for node in data["children"][:64]:
        if not isinstance(node, dict) or not isinstance(node.get("id"), str):
            continue
        key = aliases.get(node["id"], node["id"])
        value = byte_value(node.get("used_bytes"))
        if key not in categories or key in seen or value is None:
            continue
        seen.add(key)
        result["items"].append({"category":key,"used_bytes":value})
        if key not in ("apps_data","apps_config") or not isinstance(node.get("children"),list):
            continue
        for child in node["children"][:128]:
            if not isinstance(child,dict):
                continue
            slug = child.get("id")
            size = byte_value(child.get("used_bytes"))
            if isinstance(slug,str) and SLUG.fullmatch(slug) and size is not None:
                apps.setdefault(slug,{})[key]=size
    result["apps"] = [{"slug":slug,"data_bytes":parts.get("apps_data"),"config_bytes":parts.get("apps_config"),
                       "reported_bytes":sum(parts.values())}
                      for slug,parts in sorted(apps.items(),key=lambda x:sum(x[1].values()),reverse=True)[:128]]
    if result["items"]:
        result["status"]="reported"
        result["unit"]="bytes"
    return result


def disk_health(token, reader=get_data):
    """Supervisor estimate only; never infer SMART health from missing telemetry."""
    data = reader("/host/info", token)
    value = data.get("disk_life_time") if isinstance(data, dict) else None
    valid = type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100
    return {"status": "reported" if valid else "unavailable",
            "lifetime_used_percent": value if valid else None,
            "warning": value >= 80 if valid else None,
            "smart_status": "unavailable",
            "smart_reason": "not_exposed_by_supervisor",
            "scope": "Supervisor data-disk lifetime estimate; not full SMART"}

def backup_coverage(token, apps, reader=get_data):
    """Report only explicit app membership from bounded backup metadata."""
    from .apps import SLUG
    import re
    import time
    data = reader("/backups", token)
    rows = {a["slug"]: {"slug": a["slug"], "last_backup": None, "backup_size_mb": None, "restore_verified": False, "status": "not_verified"}
            for a in apps[:128] if isinstance(a, dict) and isinstance(a.get("slug"), str) and SLUG.fullmatch(a["slug"])}
    result = {"status": "unavailable", "apps": list(rows.values()), "inspected": 0,
              "scope": "Explicit membership in up to 12 recent backups; restore not tested"}
    if not isinstance(data, dict) or not isinstance(data.get("backups"), list):
        return result
    candidates = []
    for item in data["backups"][:1000]:
        if not isinstance(item, dict):
            continue
        slug = item.get("slug")
        try:
            stamp = datetime.fromisoformat(item["date"])
            if stamp.tzinfo is None or not isinstance(slug, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", slug):
                continue
        except (ValueError, KeyError, TypeError):
            continue
        candidates.append((stamp, slug))
    deadline = time.monotonic() + 20
    for stamp, slug in sorted(candidates, reverse=True)[:12]:
        if time.monotonic() >= deadline:
            break
        detail = reader("/backups/" + slug + "/info", token)
        if not isinstance(detail, dict):
            continue
        members = detail.get("addons")
        if not isinstance(members, list):
            continue
        result["inspected"] += 1
        for member in members[:256]:
            key = member.get("slug") if isinstance(member, dict) else member
            if isinstance(key, str) and key in rows and rows[key]["last_backup"] is None:
                rows[key]["last_backup"] = stamp.isoformat()
                size = detail.get("size")
                if type(size) in (int, float) and math.isfinite(size) and size > 0:
                    rows[key]["backup_size_mb"] = size
    result["status"] = "partial" if result["inspected"] else "unavailable"
    for row in rows.values():
        row["status"] = "membership_reported" if row["last_backup"] else "not_verified"
    return result
