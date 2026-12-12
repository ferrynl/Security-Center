"""Bounded hourly averages for thirty-day trends."""
import math
import time
from .history import CORE_LIMIT, HARDWARE_LIMITS, load_history

KEYS = ("cpu", "ram", "swap", "cpu_pressure", "memory_pressure", "io_pressure", *HARDWARE_LIMITS)

def hourly_sample(rows, now=None):
    now = time.time() if now is None else now
    hour = int(now//3600)*3600
    selected = [r for r in rows if hour-3600 <= r["sampled_at"] < hour]
    if not selected:
        return None
    result = {"sampled_at": hour-1800}
    for key in KEYS:
        values = [r[key] for r in selected if type(r.get(key)) in (int,float) and math.isfinite(r[key])]
        if values or key in ("cpu", "ram", "swap"):
            result[key] = round(sum(values)/len(values),2) if values else None
    cores = {}
    for row in selected:
        for key, value in row.get("cores", {}).items():
            if type(value) in (int,float) and math.isfinite(value):
                cores.setdefault(key, []).append(value)
    if cores:
        result["cores"] = {k:round(sum(v)/len(v),2) for k,v in list(cores.items())[:CORE_LIMIT]}
    return result

def load_archive(path, now=None):
    return load_history(path, now=now, retention=30*86400)

def merge_archive(archive, recent, now=None):
    now = time.time() if now is None else now
    sample = hourly_sample(recent, now)
    rows = {r["sampled_at"]:r for r in archive if now-30*86400 <= r["sampled_at"] <= now}
    if sample and sample["sampled_at"] not in rows:
        rows[sample["sampled_at"]] = sample
    return sorted(rows.values(),key=lambda r:r["sampled_at"])[-720:]
