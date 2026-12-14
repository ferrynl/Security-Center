"""Hourly observations of local checks, app coverage and release scan totals."""
import json
import time

from .evidence import MAX_AGE, DIGEST, SHA, VERSION, integer, valid
from .history import save_history
from .report import STATUS

RETENTION = 30 * 86400
LIMIT = 720
MAX_BYTES = 2 * 1024 * 1024
LOCAL_KEYS = ("non_root", "effective_capabilities", "no_new_privileges", "private_data_directory")
CVE_STATES = ("matched_build", "identity_mismatch", "identity_unavailable", "unavailable", "stale")


def snapshot(report, now):
    cve = report["cve"]
    apps = report["apps"]
    counts = {key: sum(row["status"] == key for row in apps)
              for key in ("reported", "no_checks_reported", "version_mismatch", "not_imported", "feed_unavailable", "stale")}
    counts["attention"] = sum(any(check["status"] in ("error", "warning") for check in row["checks"]) for row in apps)
    return {
        "sampled_at": now, "build": report["build"],
        "checks": {row["key"]: row["status"] for row in report["checks"] if row["key"] in LOCAL_KEYS},
        "cve": {key: cve.get(key) for key in ("status", "digest", "scanned_at", "total", "fixable")},
        "verified_images": sum(row.get("cve_status") == "matched_installed" for row in apps),
        "apps": counts, "inventory_status": report["inventory_status"],
    }


def safe_row(row, now):
    if not isinstance(row, dict):
        return None
    stamp = integer(row.get("sampled_at"))
    if stamp is None or not now - RETENTION <= stamp <= now:
        return None
    build = row.get("build")
    if not isinstance(build, dict):
        return None
    raw_checks = row.get("checks")
    raw_apps = row.get("apps")
    cve = row.get("cve")
    if not all(isinstance(obj, dict) for obj in (raw_checks, raw_apps, cve)):
        return None
    checks = {key: raw_checks[key] for key in LOCAL_KEYS if isinstance(raw_checks.get(key), str) and raw_checks[key] in STATUS}
    scan = {key: integer(cve.get(key)) for key in ("scanned_at", "total", "fixable")}
    scan["status"] = cve["status"] if cve.get("status") in CVE_STATES else "unavailable"
    scan["digest"] = cve["digest"] if valid(DIGEST, cve.get("digest")) else None
    if (scan["status"] != "matched_build" or scan["digest"] is None
            or scan["scanned_at"] is None or not 0 <= stamp - scan["scanned_at"] <= MAX_AGE
            or not valid(SHA, build.get("sha")) or not valid(VERSION, build.get("version"))
            or scan["total"] is None or scan["fixable"] is None or scan["fixable"] > scan["total"]):
        if scan["status"] == "matched_build":
            scan["status"] = "unavailable"
        scan["total"] = scan["fixable"] = None
    return {"sampled_at": stamp, "build": {
                "version": build["version"] if valid(VERSION, build.get("version")) else None,
                "sha": build["sha"] if valid(SHA, build.get("sha")) else None},
            "checks": checks, "cve": scan, "verified_images": integer(row.get("verified_images"), 128),
            "apps": {key: integer(raw_apps.get(key), 128) for key in
                     ("reported", "no_checks_reported", "version_mismatch", "not_imported", "feed_unavailable", "stale", "attention")},
            "inventory_status": "available" if row.get("inventory_status") == "available" else "unavailable"}


def load(path, now=None):
    now = time.time() if now is None else now
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        rows = json.loads(raw) if len(raw) <= MAX_BYTES else None
        if not isinstance(rows, list):
            return []
        rows = [safe_row(row, now) for row in rows[-LIMIT:]]
    except (OSError, ValueError, RecursionError):
        return []
    return sorted((row for row in rows if row), key=lambda row: row["sampled_at"])


def record(path, rows, report, now=None):
    now = int(time.time()) if now is None else int(now)
    recent = [row for row in rows if now - RETENTION <= row["sampled_at"] <= now]
    item = safe_row(snapshot(report, now), now)
    # Keep one observation per hour. Replace it when the observed state changes.
    if recent and recent[-1]["sampled_at"] // 3600 == now // 3600:
        if all(recent[-1].get(key) == value for key, value in item.items() if key != "sampled_at"):
            return recent, "ok"
        recent.pop()
    updated = (recent + [item])[-LIMIT:]
    return (updated, "ok") if save_history(path, updated) else (rows, "unavailable")
