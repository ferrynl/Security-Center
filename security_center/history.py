"""Bounded local history with atomic replacement and explicit failure."""
import json
import math
import os
import tempfile
import time
from pathlib import Path

LIMIT = 1440
CORE_LIMIT = 128
MAX_BYTES = 4 * 1024 * 1024
HARDWARE_LIMITS = {"average_mhz": (0, 20000), "cpu_temperature_c": (-20, 150)}


def load_history(path, now=None, retention=86400):
    now = time.time() if now is None else now
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return []
        rows = json.loads(raw)
        if not isinstance(rows, list):
            return []
        result = []
        for row in rows[-LIMIT:]:
            if not isinstance(row, dict):
                continue
            stamp = row.get("sampled_at")
            if type(stamp) not in (int, float) or not now-retention <= stamp <= now:
                continue
            safe = {"sampled_at": stamp}
            for key in ("cpu", "ram", "swap"):
                value = row.get(key)
                safe[key] = value if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100 else None
            for key in ("cpu_pressure", "memory_pressure", "io_pressure"):
                if key in row:
                    value = row[key]
                    safe[key] = value if type(value) in (int,float) and math.isfinite(value) and 0 <= value <= 100 else None
            for key, (low, high) in HARDWARE_LIMITS.items():
                if key in row:
                    value = row[key]
                    safe[key] = value if type(value) in (int, float) and low <= value <= high else None
            if isinstance(row.get("cores"), dict):
                safe["cores"] = {k:v for k,v in list(row["cores"].items())[:CORE_LIMIT] if isinstance(k,str) and k.startswith("cpu") and k[3:].isdigit() and len(k)<10 and type(v) in (int,float) and math.isfinite(v) and 0<=v<=100}
            result.append(safe)
        return sorted(result, key=lambda x: x["sampled_at"])
    except (OSError, ValueError, UnicodeError):
        return []


def save_history(path, rows):
    path = Path(path)
    tmp = None
    try:
        raw = json.dumps(list(rows)[-LIMIT:], allow_nan=False).encode()
        if len(raw) > MAX_BYTES:
            return False
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            tmp = stream.name
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        return True
    except (OSError, ValueError):
        return False
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
