"""Bounded, opt-in read-only Supervisor log adapter. Never returns raw logs."""
import http.client
import re
import time
from .logs import analyze_logs

MAX_BYTES = 512 * 1024
SOURCES = {"core": "/core/logs", "supervisor": "/supervisor/logs", "host": "/host/logs"}


def fetch_incidents(source, token, *, boot=0, addon=None):
    if source == "addon":
        if not isinstance(addon, str) or not re.fullmatch(r"[a-zA-Z0-9_]{1,128}", addon):
            raise ValueError("Invalid add-on slug")
        path = "/addons/" + addon + "/logs"
    elif source in SOURCES:
        path = SOURCES[source]
    else:
        raise ValueError("Unsupported source")
    if type(boot) is not int or not -3 <= boot <= 0:
        raise ValueError("Invalid boot offset")
    if boot:
        path += "/boots/" + str(boot)
    if not token:
        return {"status": "unavailable", "reason": "missing_token", "report": None}
    connection = http.client.HTTPConnection("supervisor", timeout=5)
    try:
        deadline = time.monotonic() + 10
        connection.request("GET", path + "?lines=1000&no_colors=1", headers={"Authorization": "Bearer " + token,
                           "Accept": "text/x-log"})
        response = connection.getresponse()
        if response.status not in (200, 206):
            return {"status": "unavailable", "reason": "http_" + str(response.status), "report": None}
        chunks = bytearray()
        while len(chunks) <= MAX_BYTES:
            if time.monotonic() >= deadline:
                return {"status": "unavailable", "reason": "deadline", "report": None}
            chunk = response.read1(min(8192, MAX_BYTES + 1 - len(chunks)))
            if not chunk:
                break
            chunks.extend(chunk)
        truncated = len(chunks) > MAX_BYTES
        report = analyze_logs(chunks[:MAX_BYTES].decode("utf-8", errors="replace").splitlines(), source)
        return {"status": "partial" if truncated or report["input_truncated"] else "ok",
                "reason": "byte_limit" if truncated else None, "report": report}
    except (OSError, http.client.HTTPException, ValueError):
        return {"status": "unavailable", "reason": "request_failed", "report": None}
    finally:
        connection.close()
