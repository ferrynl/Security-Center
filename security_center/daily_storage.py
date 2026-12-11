"""Bounded daily observations; only complete scans can establish database growth."""
import json
import os
import tempfile
from datetime import datetime, timezone

LIMIT=31
MAX_BYTES=16384

def load_daily(path):
    try:
        with open(path,"rb") as stream:
            raw=stream.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:
            return []
        rows=json.loads(raw)
        if not isinstance(rows,list):
            return []
        result=[]
        for row in rows[-LIMIT:]:
            if not isinstance(row,dict):
                continue
            day=row.get("day")
            value=row.get("database_bytes")
            try:
                if datetime.strptime(day,"%Y-%m-%d").strftime("%Y-%m-%d")!=day:
                    continue
            except (TypeError,ValueError):
                continue
            if type(value) is int and 0<=value<=2**63-1:
                result.append({"day":day,"database_bytes":value})
        return sorted(result,key=lambda r:r["day"])
    except (OSError,ValueError):
        return []

def record_daily(path,scan,now=None):
    rows=load_daily(path)
    value=scan.get("database_candidate_bytes")
    if scan.get("status")!="ok" or type(value) is not int or not 0<=value<=2**63-1:
        return {"status":"partial","rows":rows,"delta_bytes":None}
    now=now or datetime.now(timezone.utc)
    day=now.astimezone(timezone.utc).date().isoformat()
    # First complete measurement per UTC day. Avoid recurring disk writes.
    if not any(r["day"]==day for r in rows):
        rows=sorted([r for r in rows if r["day"]<day]+[{"day":day,"database_bytes":value}],key=lambda r:r["day"])[-LIMIT:]
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=os.path.dirname(path),delete=False) as stream:
                tmp=stream.name
                stream.write(json.dumps(rows).encode())
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp,path)
        except OSError:
            return {"status":"unavailable","rows":load_daily(path),"delta_bytes":None}
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
    delta=None
    if len(rows)>=2:
        a,b=rows[-2:]
        if (datetime.fromisoformat(b["day"])-datetime.fromisoformat(a["day"])).days==1:
            delta=b["database_bytes"]-a["database_bytes"]
    return {"status":"ok","rows":rows,"delta_bytes":delta,
            "scope":"first complete scan per UTC day; extension-based database candidates in this app only"}
