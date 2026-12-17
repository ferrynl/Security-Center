"""Export an installed manifest observation from a trusted Docker host."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from security_center.evidence import DIGEST, VERSION, valid
from security_center.exchange import IMAGE
from security_center.pro_reports import product


def inspect(kind, identity):
    output = subprocess.check_output(
        ["docker", kind, "inspect", "--", identity], timeout=10,
    )
    return json.loads(output)[0]


def observe(container, slug, version, repository):
    if not product(slug) or not valid(VERSION, version) or not valid(IMAGE, repository):
        raise ValueError("Invalid app identity")
    deployment = inspect("container", container)
    if deployment["State"]["Running"] is not True:
        raise ValueError("Container is not running")
    deployed_image = inspect("image", deployment["Image"])
    architecture = {"amd64": "amd64", "arm64": "aarch64"}.get(deployed_image["Architecture"])
    if deployed_image["Os"] != "linux" or deployed_image.get("Variant") not in (None, "", "v8") or not architecture:
        raise ValueError("Unsupported platform")
    prefix = repository + "@"
    candidates = {entry[len(prefix):] for entry in deployed_image.get("RepoDigests") or []
                  if entry.startswith(prefix) and valid(DIGEST, entry[len(prefix):])}
    # Refuse to guess between multiple references or claim a digest for a
    # locally built image. The publisher must scan the same digest.
    if len(candidates) != 1:
        raise ValueError("No unambiguous digest for the deployed image and repository")
    if inspect("container", deployment["Id"])["State"]["Running"] is not True:
        raise ValueError("Container stopped during observation")
    return {"slug": slug, "version": version, "architecture": architecture,
            "image": repository, "digest": candidates.pop(), "observed_at": int(time.time())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("container", "slug", "version", "repository"):
        parser.add_argument(field)
    args = parser.parse_args()
    try:
        print(json.dumps(observe(**vars(args))))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Observation failed: {error}\n")
