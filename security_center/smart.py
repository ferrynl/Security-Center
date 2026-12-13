"""SMART telemetry collector; fixed read-only commands, no user-controlled arguments."""
import json
import re
import subprocess
from pathlib import Path

DEVICE = re.compile(r"(?:sd[a-z]{1,3}|nvme[0-9]{1,3}n[0-9]{1,3})")
MAX_DEVICES = 8

def integer(value, maximum=2**63-1):
    return value if type(value) is int and 0 <= value <= maximum else None

def normalize(data):
    if not isinstance(data, dict):
        return {}
    def section(key):
        value = data.get(key)
        return value if isinstance(value, dict) else {}
    nvme = section("nvme_smart_health_information_log")
    passed = section("smart_status").get("passed")
    temperature = integer(section("temperature").get("current"), 150)
    if temperature is None:
        temperature = integer(nvme.get("temperature"), 150)
    hours = integer(section("power_on_time").get("hours"))
    if hours is None:
        hours = integer(nvme.get("power_on_hours"))
    ata = {}
    attributes = section("ata_smart_attributes").get("table")
    if isinstance(attributes, list):
        for row in attributes[:256]:
            if isinstance(row, dict) and type(row.get("id")) is int:
                raw = row.get("raw")
                if isinstance(raw, dict):
                    ata[row["id"]] = integer(raw.get("value"))
    return {"reallocated_sectors": ata.get(5),
            "pending_sectors": ata.get(197),
            "uncorrectable_sectors": ata.get(198),
            "interface_crc_errors": ata.get(199),
            "passed": passed if type(passed) is bool else None,
            "temperature_c": temperature, "power_on_hours": hours,
            "wear_percent": integer(nvme.get("percentage_used"), 255),
            "media_errors": integer(nvme.get("media_errors")),
            "critical_warning": integer(nvme.get("critical_warning"), 255),
            "unsafe_shutdowns": integer(nvme.get("unsafe_shutdowns"))}

def collect(sys_block=Path("/sys/block"), run=subprocess.run):
    rows = []
    try:
        names = sorted(p.name for p in sys_block.iterdir() if DEVICE.fullmatch(p.name))
    except OSError:
        return {"status": "unavailable", "devices": []}
    for name in names[:MAX_DEVICES]:
        try:
            result = run(["/usr/sbin/smartctl", "-a", "-j", "/dev/" + name],
                         capture_output=True, timeout=5, check=False)
            if len(result.stdout) > 262144:
                continue
            data = json.loads(result.stdout)
            if result.returncode & 3:
                continue
            values = normalize(data)
            if not any(v is not None for v in values.values()):
                continue
            rows.append({"device": name, **values})
        except (OSError, ValueError, subprocess.TimeoutExpired):
            continue
    return {"status": "partial" if rows else "unavailable", "devices": rows,
            "scope": "Read-only SMART observations; unsupported fields remain unknown"}
