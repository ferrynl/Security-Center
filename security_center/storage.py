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
