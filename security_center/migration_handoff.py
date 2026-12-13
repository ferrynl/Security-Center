"""Explicit local migration handoff of supported performance data only."""
import json
import os
from pathlib import Path
import tempfile

ROOT=Path("/share/control-center-security")

def publish(history,smart_enabled,root=ROOT,security_history=()):
    root=Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Shared migration directory unavailable")
    rows=[{key:row.get(key) for key in ("sampled_at","cpu","ram","swap")} for row in list(history)[-2160:]]
    payloads={"security.json":{"schema_version":3,"history":rows,"security_history":list(security_history)[-720:]},
              "security-settings.json":{"smart_enabled":smart_enabled} if type(smart_enabled) is bool else {}}
    for name,payload in payloads.items():
        raw=json.dumps(payload,allow_nan=False).encode()
        if len(raw)>16*1024*1024:
            raise ValueError("Migration snapshot exceeds limit")
        fd,temp=tempfile.mkstemp(prefix=".security-",dir=root)
        try:
            with os.fdopen(fd,"wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
                os.fchmod(stream.fileno(),0o644)
            os.replace(temp,root/name)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
    return {"status":"prepared","rows":len(rows)}

def remove(root=ROOT):
    root=Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Shared migration directory unavailable")
    for name in ("security.json","security-settings.json"):
        (root/name).unlink(missing_ok=True)
    return {"status":"removed"}
