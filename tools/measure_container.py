"""Measure a disposable, already running container without accessing user data."""
import argparse
import json
import subprocess
import time
from pathlib import Path


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=30).strip()


def measure(container, output, samples=5):
    state = json.loads(docker("inspect", container))[0]
    if not state["State"]["Running"]:
        raise RuntimeError("Container is not running")
    image = json.loads(docker("image", "inspect", state["Image"]))[0]
    measurements = []
    for _ in range(samples):
        row = json.loads(docker("stats", "--no-stream", "--format", "{{json .}}", container))
        measurements.append({k: row[k] for k in ("CPUPerc", "MemUsage", "MemPerc", "NetIO", "BlockIO", "PIDs")})
        time.sleep(1)
    result = {"schema": 1, "image_id": image["Id"], "architecture": image["Architecture"],
              "image_bytes": image["Size"], "sample_count": samples,
              "samples": measurements, "scope": "disposable CI container"}
    Path(output).write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("container")
    p.add_argument("--output", default="performance.json")
    p.add_argument("--samples", type=int, default=5, choices=range(1, 21))
    a = p.parse_args()
    measure(a.container, a.output, a.samples)
