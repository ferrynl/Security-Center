"""Bounded release evidence from the project publisher. Never use app imports as image proof."""
import json
import platform
import re
import time
from urllib.request import HTTPRedirectHandler, build_opener

SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
VERSION = re.compile(r"[0-9A-Za-z][0-9A-Za-z._+-]{0,127}")
ARCH = {"x86_64": "amd64", "aarch64": "aarch64", "arm64": "aarch64"}
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN")
LIMIT = 350
MAX_BYTES = 512 * 1024
MAX_AGE = 30 * 86400
BASE = "https://raw.githubusercontent.com/ferrynl/Security-Center/main/release-evidence/"
IMAGE = "ghcr.io/ferrynl/security-center-pro-"


def valid(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def text(value, limit=180):
    return value[:limit] if isinstance(value, str) and value.isprintable() else ""


def integer(value, maximum=2**63 - 1):
    return value if type(value) is int and 0 <= value <= maximum else None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_document(url):
    deadline = time.monotonic() + 8
    with build_opener(NoRedirect()).open(url, timeout=4) as response:
        chunks = bytearray()
        while len(chunks) <= MAX_BYTES and time.monotonic() < deadline:
            chunk = response.read1(min(8192, MAX_BYTES + 1 - len(chunks)))
            if not chunk:
                return json.loads(chunks)
            chunks.extend(chunk)
    raise ValueError("Evidence exceeded request budget")


def finding(row):
    if not isinstance(row, dict):
        return None
    ident = text(row.get("id"), 80)
    if not ident:
        return None
    safe = {key: text(row.get(key)) for key in ("package", "installed", "fixed")}
    severity = row.get("severity")
    return {"id": ident, **safe, "severity": severity if severity in SEVERITIES else "UNKNOWN"}


def match_pro(document, build, architecture, now, *, expected_image=None):
    if not isinstance(document, dict) or type(document.get("schema_version")) is not int or document["schema_version"] != 1:
        return {"status": "unavailable"}
    if (document.get("sha") != build["sha"] or document.get("version") != build["version"]
            or document.get("architecture") != architecture
            or document.get("image") != (expected_image or IMAGE + architecture)
            or not valid(DIGEST, document.get("digest"))):
        return {"status": "identity_mismatch"}
    stamp = integer(document.get("scanned_at"))
    if stamp is None or stamp > now:
        return {"status": "unavailable"}
    summary = {k: document[k] for k in ("sha", "version", "architecture", "image", "digest", "scanned_at")}
    if now - stamp > MAX_AGE:
        return {"status": "stale", **summary}
    rows = document.get("findings")
    total = integer(document.get("total"))
    fixed = integer(document.get("fixable"))
    severity = document.get("severity")
    coverage = document.get("coverage")
    if (not isinstance(rows, list) or not isinstance(severity, dict) or set(severity) - set(SEVERITIES)
            or any(integer(value) is None for value in severity.values())
            or not isinstance(coverage, list) or not coverage or len(coverage) > 16
            or "os-pkgs" not in coverage or not all(item in ("os-pkgs", "lang-pkgs") for item in coverage)
            or total is None or fixed is None or fixed > total or sum(severity.values()) != total
            or len(rows) != min(total, LIMIT)):
        return {"status": "unavailable"}
    rows = [finding(row) for row in rows]
    if any(row is None for row in rows):
        return {"status": "unavailable"}
    observed = {key: sum(row["severity"] == key for row in rows) for key in SEVERITIES}
    if (any(count > severity.get(key, 0) for key, count in observed.items())
            or sum(bool(row["fixed"]) for row in rows) > fixed
            or fixed - sum(bool(row["fixed"]) for row in rows) > total - len(rows)):
        return {"status": "unavailable"}
    return {"status": "matched_build", "identity": "running_pro_build", **summary,
            "total": total, "fixable": fixed, "findings": rows, "severity": severity,
            "coverage": coverage, "truncated": total > len(rows)}


def collect_pro(build, *, reader=fetch_document, machine=None, now=None):
    architecture = ARCH.get(platform.machine() if machine is None else machine)
    if not architecture or not valid(SHA, build.get("sha")) or not valid(VERSION, build.get("version")):
        return {"status": "identity_unavailable"}
    try:
        document = reader(BASE + build["sha"] + "/" + architecture + ".json")
    except (OSError, ValueError, RecursionError):
        return {"status": "unavailable"}
    return match_pro(document, build, architecture, time.time() if now is None else now)
