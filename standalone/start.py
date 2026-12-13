"""Prepare only the private history directory, then permanently drop privileges."""
import os
import ctypes
import json

def smart_enabled():
    if os.environ.get('SC_SMART_ENABLED') == '1':
        return True
    try:
        with open('/data/options.json', 'rb') as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            return False
        options = json.loads(raw)
        return isinstance(options, dict) and options.get('smart_enabled') is True
    except (OSError, ValueError, RecursionError):
        return False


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
    # Optional collector writes to a root-owned tmpfs path, never app-writable data.
    enabled=smart_enabled()
    os.environ['SC_SMART_ENABLED']='1' if enabled else '0'
    if enabled:
        import subprocess
        subprocess.Popen(["/usr/local/bin/python", "-m", "security_center.smart_worker"],
                         env={"PATH": "/usr/sbin:/usr/bin:/bin", "PYTHONPATH": "/app",
                              "PYTHONDONTWRITEBYTECODE": "1"}, close_fds=True,
                         stdin=subprocess.DEVNULL)
    os.setgroups([])
    os.setgid(GID)
    os.setuid(UID)
if os.getuid() != UID or os.getgid() != GID:
    raise SystemExit("Unexpected runtime identity")
# Irreversible Linux process flag, inherited across exec; requires no extra capabilities.
libc = ctypes.CDLL(None, use_errno=True)
if libc.prctl(38, 1, 0, 0, 0) != 0:
    print("Could not enable no-new-privileges; runtime check will report actual state", flush=True)
os.environ.setdefault("SC_HISTORY_PATH", "/data/security-center/history.json")
os.execv("/usr/local/bin/python", ["python", "/app/standalone/server.py"])
