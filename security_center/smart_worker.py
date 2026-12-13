"""Optional hardware worker; no listener, no input from the web process."""
import json
import os
import tempfile
import time
from pathlib import Path
from .smart import collect

DIRECTORY = Path("/run/security-center-smart")
SNAPSHOT = DIRECTORY / "snapshot.json"

def main():
    if os.getuid() != 0:
        raise SystemExit("Hardware collector requires root")
    DIRECTORY.mkdir(mode=0o755, exist_ok=True)
    st = DIRECTORY.lstat()
    if not DIRECTORY.is_dir() or DIRECTORY.is_symlink() or st.st_uid != 0 or st.st_mode & 0o022:
        raise SystemExit("Unsafe SMART snapshot directory")
    while True:
        report = collect()
        report["sampled_at"] = time.time()
        fd, name = tempfile.mkstemp(dir=DIRECTORY)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(report, stream, allow_nan=False)
                stream.flush()
                os.fchmod(stream.fileno(), 0o644)
            os.replace(name, SNAPSHOT)
        finally:
            if os.path.exists(name):
                os.unlink(name)
        time.sleep(300)

if __name__ == "__main__":
    main()
