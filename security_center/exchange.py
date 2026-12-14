"""Opt-in mTLS feeds. Only local configuration selects endpoints and trust roots."""
from http.client import HTTPSConnection, HTTPException
import json
import re
import ssl
import time

from .evidence import ARCH, DIGEST, MAX_AGE, MAX_BYTES, SHA, integer, match_pro, valid
from .pro_reports import normalize, product

HOST = re.compile(r"[a-z0-9][a-z0-9.-]{0,251}[a-z0-9]")
IMAGE = re.compile(r"ghcr\.io/ferrynl/[a-z0-9][a-z0-9._-]{0,126}")
TTL = 300
ERRORS = (OSError, ValueError, TypeError, HTTPException, RecursionError, KeyError, OverflowError)


def read_feed(directory, host, path):
    if not valid(HOST, host):
        raise ValueError("Invalid host")
    context = ssl.create_default_context(cafile=str(directory / "ca.pem"))
    context.load_cert_chain(directory / "client.pem", directory / "client.key")
    connection = HTTPSConnection(host, timeout=3, context=context)
    try:
        deadline = time.monotonic() + 8
        connection.request("GET", path, headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise ValueError("Invalid feed response")
        raw = bytearray()
        while len(raw) <= MAX_BYTES and time.monotonic() < deadline:
            chunk = response.read1(min(8192, MAX_BYTES + 1 - len(raw)))
            if not chunk:
                data = json.loads(raw)
                if isinstance(data, dict):
                    return data
                break
            raw.extend(chunk)
        raise ValueError("Invalid feed document")
    finally:
        connection.close()


def installed(identity, scan, app, image, now):
    stamp = integer(identity.get("observed_at"))
    arch = identity.get("architecture")
    if stamp is None or not 0 <= now - stamp <= TTL:
        return {"status": "identity_unavailable"}
    if (identity.get("slug") != app["slug"] or not app.get("version")
            or identity.get("version") != app["version"] or identity.get("image") != image
            or not valid(IMAGE, image) or arch not in ARCH.values()
            or not valid(DIGEST, identity.get("digest")) or identity["digest"] != scan.get("digest")
            or not valid(SHA, scan.get("sha"))):
        return {"status": "identity_mismatch"}
    result = match_pro(scan, {"version": app["version"], "sha": scan["sha"]}, arch, now,
                       expected_image=image)
    if result["status"] != "matched_build":
        return {"status": result["status"]}
    return dict(result, status="matched_installed", identity="installed_digest", observed_at=stamp)


def collect(directory, apps, reader=read_feed):
    try:
        with (directory / "feeds.json").open("rb") as stream:
            raw = stream.read(16385)
        config = json.loads(raw) if len(raw) <= 16384 else None
        if not isinstance(config, dict) or len(config) > 16:
            return {}
    except ERRORS:
        return {}
    feeds = {}
    for app in apps[:128]:
        slug = app["slug"]
        entry = config.get(slug)
        if not product(slug) or not isinstance(entry, dict) or not app.get("version"):
            continue
        row = feeds[slug] = {"version": app["version"]}
        prefix = "/v1/" + slug
        if "report" in entry:
            row["report"] = None
            try:
                document = reader(directory, entry["report"], prefix + "/report")
                if document.get("slug") == slug:
                    row["report"] = dict(normalize(slug, document), source="authenticated_feed")
            except ERRORS:
                pass
        if "observer" in entry and "publisher" in entry:
            row["scan"] = {"status": "unavailable"}
            try:
                hosts = [entry[key] for key in ("observer", "publisher")]
                if hosts[0] == hosts[1] or entry.get("report") == hosts[0]:
                    continue
                identity = reader(directory, hosts[0], prefix + "/installed")
                scan = reader(directory, hosts[1], prefix + "/scan")
                row["scan"] = installed(identity, scan, app, entry["image"], time.time())
            except ERRORS:
                pass
    return feeds


def apply_scans(rows, feeds, now):
    for row in rows:
        feed = feeds.get(row["slug"], {})
        if feed.get("version") != row["version"] or "scan" not in feed:
            continue
        scan = feed["scan"]
        row["cve_status"] = scan["status"]
        if scan["status"] == "matched_installed":
            if (0 <= now - scan["observed_at"] <= TTL
                    and 0 <= now - scan["scanned_at"] <= MAX_AGE):
                row["scan"] = scan
            else:
                row["cve_status"] = "stale"
    return rows
