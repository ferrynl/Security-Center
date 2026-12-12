"""Read-only local runtime checks; no cross-app credential access."""
import os
import stat
from pathlib import Path

def check_runtime(data_dir, *, uid=None, proc_status=None):
    uid = os.geteuid() if uid is None else uid
    if proc_status is None:
        try:
            proc_status = Path("/proc/self/status").read_text()
        except OSError:
            proc_status = ""
    fields = dict(line.split(":", 1) for line in proc_status.splitlines() if ":" in line)
    try:
        info = Path(data_dir).lstat()
        private = stat.S_ISDIR(info.st_mode) and info.st_uid == uid and not info.st_mode & 0o077
        directory = "ok" if private else "warning"
    except OSError:
        directory = "unknown"
    try:
        caps = "ok" if int(fields.get("CapEff"), 16) == 0 else "warning"
    except (ValueError, TypeError):
        caps = "unknown"
    flag = fields.get("NoNewPrivs")
    return {"scope":"Security Center Pro runtime only", "checks":[
        {"key":"non_root","status":"ok" if uid != 0 else "warning"},
        {"key":"effective_capabilities","status":caps},
        {"key":"no_new_privileges","status":"unknown" if flag is None else ("ok" if flag.strip()=="1" else "warning")},
        {"key":"private_data_directory","status":directory},
        {"key":"installed_image_cves","status":"unknown"},
        {"key":"other_app_security_checks","status":"unknown"}]}
