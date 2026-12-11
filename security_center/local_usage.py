"""Budgeted, read-only scan of explicitly exposed application data. No symlink traversal."""
import os
import stat
import time
import heapq
from pathlib import Path

def scan_usage(root, max_entries=10000, seconds=0.5):
    root=Path(root)
    deadline=time.monotonic()+seconds
    total=0
    count=0
    databases=0
    backups=0
    largest=[]
    groups={}
    seen=set()
    status="ok"
    def walk(fd, prefix="", depth=0):
        nonlocal total,count,databases,backups,status
        if depth>=12:
            status="partial"
            return
        try:
            with os.scandir(fd) as entries:
                for entry in entries:
                    if count>=max_entries or time.monotonic()>=deadline:
                        status="partial"
                        return
                    count+=1
                    try:
                        info=entry.stat(follow_symlinks=False)
                        relative=prefix+entry.name
                        if info.st_dev!=device:
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            child=os.open(entry.name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                            try:
                                if os.fstat(child).st_dev==device:
                                    walk(child,relative+"/",depth+1)
                            finally:
                                os.close(child)
                        elif stat.S_ISREG(info.st_mode):
                            identity=(info.st_dev,info.st_ino)
                            if identity in seen:
                                continue
                            seen.add(identity)
                            size=info.st_size
                            total+=size
                            group=relative.split("/",1)[0] if "/" in relative else "(root files)"
                            groups[group]=groups.get(group,0)+size
                            lower=entry.name.lower()
                            if lower.endswith((".db",".sqlite",".sqlite3",".db-wal",".db-shm",".sqlite-wal",".sqlite3-wal")):
                                databases+=size
                            if lower.endswith((".tar",".tar.gz",".tgz",".zip",".bak",".backup")):
                                backups+=size
                            heapq.heappush(largest,(size,relative[:240]))
                            if len(largest)>20:
                                heapq.heappop(largest)
                    except OSError:
                        status="partial"
        except OSError:
            status="partial"
    try:
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    except OSError:
        return {"status":"unavailable"}
    try:
        device=os.fstat(fd).st_dev
        walk(fd)
    finally:
        os.close(fd)
    return {"status":status,"scope":"visible root only; logical file sizes; extension-based candidates",
            "bytes":total,"database_candidate_bytes":databases,"archive_candidate_bytes":backups,
            "entries":count,"largest":[{"path":p,"bytes":s} for s,p in sorted(largest,reverse=True)],
            "folders":[{"name":k,"bytes":v} for k,v in sorted(groups.items(),key=lambda x:x[1],reverse=True)[:30]]}
