"""Read-only inventory checks; no claims about unobserved internals."""
import time

def application_security(inventory, now=None):
    now = time.time() if now is None else now
    sampled = inventory.get("sampled_at")
    if type(sampled) not in (int,float) or not 0 <= now-sampled <= 300:
        return {"status":"unavailable","apps":[],"scope":"Supervisor inventory unavailable or stale"}
    rows=[]
    for app in inventory.get("apps",[])[:128]:
        update=app.get("update_available")
        protection=app.get("protection")
        rows.append({"slug":app["slug"],"name":app["name"],"version":app.get("version"),
                     "version_latest":app.get("version_latest"),
                     "update_status":"warning" if update is True else "ok" if update is False else "unknown",
                     "protection_status":"ok" if protection is True else "warning" if protection is False else "unknown",
                     "internal_checks":"unknown","cve_status":"unknown"})
    return {"status":"partial","sampled_at":sampled,"apps":rows,
            "scope":"Supervisor-reported update and protection settings; not a runtime or vulnerability scan"}
