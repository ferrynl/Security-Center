"""Prepare only the private history directory, then permanently drop privileges."""
import os

UID = GID = 10001
if os.getuid() == 0:
    try:
        fd = os.open("/data", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            try:
                os.mkdir("security-center", mode=0o700, dir_fd=fd)
            except FileExistsError:
                pass
            child = os.open("security-center", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            try:
                os.fchown(child, UID, GID)
                os.fchmod(child, 0o700)
            finally:
                os.close(child)
        finally:
            os.close(fd)
    except OSError:
        print("Private history directory initialization failed", flush=True)
    os.setgroups([])
    os.setgid(GID)
    os.setuid(UID)
if os.getuid() != UID or os.getgid() != GID:
    raise SystemExit("Unexpected runtime identity")
os.environ.setdefault("SC_HISTORY_PATH", "/data/security-center/history.json")
os.execv("/usr/local/bin/python", ["python", "/app/standalone/server.py"])
