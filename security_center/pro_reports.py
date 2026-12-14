"""Administrator-selected reports, matched to the installed app and version."""
from datetime import datetime
import json
import re
import time

from .evidence import VERSION, valid
from .history import save_history
from .report import CHECK_KEYS, STATUS

MAX_AGE = 7 * 86400
MAX_BYTES = 192 * 1024
OWNED = {
    "aandelen_dashboard": "Home Invest",
    "ha_bandwidth": "HA Bandwidth",
    "twinkly_kerst": "Christmas Control Center",
    "twinkly_kerst_beta": "Christmas Control Center",
    "ha_seo": "HA SEO",
    "mybanksflow": "MyBanksFlow",
    "ha_control_center_beta": "Home Control Center Beta",
}
SLUG = re.compile(r"(?:[a-f0-9]{8}|local)_(aandelen_dashboard|ha_bandwidth|twinkly_kerst_beta|twinkly_kerst|ha_seo|mybanksflow|ha_control_center_beta)")
REMEDIATION = {
    "security_admins": "Review the app's administrator accounts.",
    "security_sessions": "Review active sessions in the app.",
    "security_login_failures": "Review recent sign-in attempts.",
    "security_database_permissions": "Review database and backup file permissions.",
    "credentials_permissions": "Review the app's private credentials file permissions.",
}


def product(slug):
    match = SLUG.fullmatch(slug) if isinstance(slug, str) else None
    return OWNED.get(match[1]) if match else OWNED.get(slug) if isinstance(slug, str) else None


def normalize(slug, report, *, now=None):
    now = time.time() if now is None else now
    if not isinstance(report, dict) or not product(slug):
        raise ValueError("Unsupported app report")
    if slug.endswith("aandelen_dashboard") and isinstance(report.get("shared_report"), dict):
        report = report["shared_report"]
    if report.get("schema_version") != 1 or report.get("app") != product(slug):
        raise ValueError("Report does not belong to the selected app")
    version = report.get("app_version")
    if not valid(VERSION, version):
        raise ValueError("Report is missing its app version")
    try:
        stamp = datetime.fromisoformat(report["exported_at"])
        if stamp.tzinfo is None or not 0 <= now - stamp.timestamp() <= MAX_AGE:
            raise ValueError()
    except (ValueError, KeyError, TypeError, OverflowError, OSError):
        raise ValueError("Report must have a valid date within the last seven days") from None
    rows = report.get("local_checks")
    if rows is not None and (not isinstance(rows, list) or len(rows) > 40):
        raise ValueError("Invalid local check list")
    checks = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        key = row.get("key")
        status = row.get("status")
        if isinstance(key, str) and key in CHECK_KEYS:
            if key in checks:
                raise ValueError("Duplicate local check")
            checks[key] = status if isinstance(status, str) and status in STATUS else "unknown"
    return {"slug": slug, "app": product(slug), "version": version, "checked_at": stamp.isoformat(),
            "checks": [{"key": key, "status": status, "remediation": REMEDIATION.get(
                key, "Review this check in the source app's Security Center.")}
                for key, status in sorted(checks.items())],
            "scope": "app_local_checks", "source": "administrator_import"}


def read_reports(path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return {}
        rows = json.loads(raw)
        if not isinstance(rows, list):
            return {}
    except (OSError, ValueError, RecursionError):
        return {}
    result = {}
    for row in rows[:128]:
        if not isinstance(row, dict):
            continue
        try:
            slug = row["slug"]
            report = {"schema_version": 1, "app": row["app"], "app_version": row["version"],
                      "exported_at": row["checked_at"], "local_checks": row["checks"]}
            result[slug] = normalize(slug, report)
        except (ValueError, KeyError):
            continue
    return result


def app_coverage(apps, reports, *, now=None):
    now = time.time() if now is None else now
    rows = []
    for app in apps[:128]:
        slug = app["slug"]
        name = product(slug)
        if not name:
            continue
        report = reports.get(slug)
        row = {"slug": slug, "app": name, "version": app.get("version"),
               "version_latest": app.get("version_latest"), "update_available": app.get("update_available"),
               "checks": [], "cve_status": "installed_digest_unavailable"}
        if not report:
            row["status"] = "not_imported"
        elif not row["version"] or report["version"] != row["version"]:
            row["status"] = "version_mismatch"
        elif not 0 <= now - datetime.fromisoformat(report["checked_at"]).timestamp() <= MAX_AGE:
            row["status"] = "stale"
        else:
            row.update(status="reported" if report["checks"] else "no_checks_reported",
                       source=report["source"], scope=report["scope"],
                       checked_at=report["checked_at"], checks=report["checks"])
        rows.append(row)
    return rows


def write_reports(path, reports):
    rows = list(reports.values())
    return len(rows) <= 128 and len(json.dumps(rows).encode()) <= MAX_BYTES and save_history(path, rows)
