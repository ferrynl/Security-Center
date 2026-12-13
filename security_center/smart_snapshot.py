"""Unprivileged consumer of the optional hardware collector."""
import json
import math
import os
import re
import tempfile
import time
from pathlib import Path
from .smart import DEVICE, integer

SNAPSHOT = Path("/run/security-center-smart/snapshot.json")
FIELDS = ("temperature_c", "power_on_hours", "wear_percent", "media_errors",
          "critical_warning", "unsafe_shutdowns", "reallocated_sectors",
          "pending_sectors", "uncorrectable_sectors", "interface_crc_errors")
LIMITS = {"temperature_c": 150, "wear_percent": 255, "critical_warning": 255}

def timestamp(value):
    return value if type(value) in (int, float) and math.isfinite(value) and 0 < value < 2**53 else None

def read_snapshot(path=SNAPSHOT, now=None):
    now = time.time() if now is None else now
    result = {"status": "unavailable", "devices": [], "sampled_at": None}
    try:
        with open(path, "rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            return result
        data = json.loads(raw)
        if not isinstance(data, dict):
            return result
        stamp = timestamp(data.get("sampled_at"))
        if stamp is None or not 0 <= now-stamp <= 900:
            return {**result, "status": "stale"}
        if not isinstance(data.get("devices"), list):
            return result
        rows = []
        for row in data["devices"][:8]:
            if not isinstance(row, dict):
                continue
            device = row.get("device")
            if not isinstance(device, str) or not DEVICE.fullmatch(device):
                continue
            passed = row.get("passed")
            values = {key: integer(row.get(key), LIMITS.get(key, 2**63-1)) for key in FIELDS}
            rows.append({"device": device, "passed": passed if type(passed) is bool else None, **values})
        return {"status": "partial" if rows else "unavailable", "devices": rows, "sampled_at": stamp}
    except (OSError, ValueError, RecursionError):
        return result

def record_history(path, snapshot, now=None):
    now = time.time() if now is None else now
    cutoff = now - 30*86400
    rows = []
    try:
        with open(path, "rb") as stream:
            raw = stream.read(1048577)
        data = json.loads(raw) if len(raw) <= 1048576 else []
        if isinstance(data, list):
            for row in data[-5760:]:
                if not isinstance(row, dict):
                    continue
                stamp = timestamp(row.get("sampled_at"))
                device = row.get("device")
                if stamp is None or not cutoff <= stamp <= now or not isinstance(device, str) or not DEVICE.fullmatch(device):
                    continue
                rows.append({"device": device, "sampled_at": stamp,
                    "temperature_c": integer(row.get("temperature_c"),150),
                    "wear_percent": integer(row.get("wear_percent"),255)})
    except (OSError, ValueError, RecursionError):
        pass
    stamp = timestamp(snapshot.get("sampled_at"))
    changed = False
    if stamp is not None and cutoff <= stamp <= now and snapshot.get("status") == "partial":
        existing = {(row["device"], int(row["sampled_at"])//3600) for row in rows}
        for item in snapshot["devices"]:
            key = (item["device"], int(stamp)//3600)
            if key not in existing and any(item.get(k) is not None for k in ("temperature_c","wear_percent")):
                rows.append({"device": item["device"], "sampled_at": stamp,
                    "temperature_c": item.get("temperature_c"), "wear_percent": item.get("wear_percent")})
                existing.add(key)
                changed = True
    rows = sorted(rows, key=lambda row: row["sampled_at"])[-5760:]
    if changed:
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=Path(path).parent, delete=False) as stream:
                tmp = stream.name
                stream.write(json.dumps(rows, allow_nan=False).encode())
            os.replace(tmp, path)
        except OSError:
            return {"status": "unavailable", "rows": rows}
        finally:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
    return {"status": "reported" if rows else "collecting", "rows": rows}
