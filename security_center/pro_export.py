"""Schema 3 export of bounded aggregates and source coverage."""
from .evidence import integer


def fields(row, keys):
    return {key: row.get(key) for key in keys}


def storage_evidence(storage):
    attribution = storage.get("attribution", {})
    visible = storage.get("visible_files", {})
    return {
        "sampled_at": storage.get("sampled_at"),
        "filesystem": storage.get("filesystem"),
        "attribution": {
            "status": attribution.get("status", "unavailable"),
            "scope": "Supervisor reported allocated app data and config",
            "items": [fields(row, ("category", "used_bytes")) for row in attribution.get("items", [])[:16]],
            "apps": [fields(row, ("slug", "data_bytes", "config_bytes", "reported_bytes"))
                     for row in attribution.get("apps", [])[:128]],
        },
        "local_aggregate": {
            "status": visible.get("status", "unavailable"),
            "scope": "Pro app data only; logical file size and extension-based candidates",
            **{key: integer(visible.get(key)) for key in
               ("bytes", "database_candidate_bytes", "archive_candidate_bytes", "entries")},
        },
        "backups": storage.get("backups"),
        "daily_database": storage.get("daily_database"),
        "disk_health": storage.get("disk_health"),
        "smart": storage.get("smart"),
        "smart_history": storage.get("smart_history"),
        "hardware": storage.get("hardware"),
    }


def export_diagnostics(*, build, now, health, history, incidents, security, apps, storage):
    return {
        "schema_version": 3,
        "build": build,
        "exported_at": now,
        "health": health,
        "history": list(history),
        "incidents": incidents,
        "security": security,
        "apps": {
            "status": apps.get("status", "unavailable"), "sampled_at": apps.get("sampled_at"),
            "tunnel": apps.get("tunnel", "unknown"), "tunnel_scope": apps.get("tunnel_scope"),
            "apps": [fields(row, ("slug", "state", "version", "version_latest", "update_available",
                                  "cpu_percent", "memory_bytes", "memory_percent", "sampled_at", "measurement_status"))
                     for row in apps.get("apps", [])[:128]],
        },
        "storage": storage_evidence(storage),
        "coverage": {
            "incidents": {source: incidents.get(source, {}).get("status", "unavailable")
                          for source in ("core", "supervisor", "host")},
            "app_inventory": apps.get("status", "unavailable"),
            "install_scan": security["cve"]["status"],
            "app_storage": storage.get("attribution", {}).get("status", "unavailable"),
            "history_storage": health.get("history_storage", "unavailable"),
            "security_history_storage": security["history_storage"],
        },
    }
