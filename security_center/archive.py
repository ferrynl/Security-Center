"""Bounded hourly averages for thirty-day trends."""
import math
import time
from .history import load_history, save_history

KEYS = ("cpu", "ram", "swap")

def hourly_sample(rows, now=None):
    now = time.time() if now is None else now
    hour = int(now//3600)*3600
    selected = [r for r in rows if hour-3600 <= r["sampled_at"] < hour]
    if not selected:
        return None
    result = {"sampled_at": hour-1800}
    for key in KEYS:
        values = [r[key] for r in selected if type(r.get(key)) in (int,float) and math.isfinite(r[key])]
        result[key] = round(sum(values)/len(values),2) if values else None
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
