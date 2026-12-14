"""Convert a Trivy JSON image scan to a bounded public release record."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from security_center.cves import summarize
from security_center.evidence import ARCH, DIGEST, IMAGE, LIMIT, SHA, VERSION, finding, valid


def release_evidence(report, version, sha, architecture, digest, *, image=None):
    if not valid(SHA, sha) or not valid(DIGEST, digest) or not valid(VERSION, version) or architecture not in ARCH.values():
        raise ValueError("Invalid release identity")
    results = report.get("Results")
    if not isinstance(results, list) or not results:
        raise ValueError("Trivy did not report package coverage")
    coverage = sorted({row["Class"] for row in results if row.get("Class") in ("os-pkgs", "lang-pkgs")})
    if "os-pkgs" not in coverage:
        raise ValueError("Trivy did not report operating system package coverage")
    image = image or IMAGE + architecture
    summary = summarize({image: report}, sha)
    findings = [finding(row) for row in summary["items"][:LIMIT]]
    if any(row is None for row in findings):
        raise ValueError("Trivy reported an invalid vulnerability identifier")
    return {"schema_version": 1, "sha": sha, "version": version, "architecture": architecture,
            "image": image, "digest": digest, "scanned_at": int(time.time()), "coverage": coverage,
            "total": summary["count"], "fixable": summary["fixable"],
            "severity": summary["severity"], "findings": findings}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", help="Owned app image repository without tag")
    parser.add_argument("--gate", action="store_true")
    parser.add_argument("report")
    for field in ("version", "sha", "architecture", "digest", "output"):
        parser.add_argument(field, nargs="?")
    args = parser.parse_args()
    report = json.loads(Path(args.report).read_text())
    if args.gate:
        results = report.get("Results")
        if not isinstance(results, list) or not any(row.get("Class") == "os-pkgs" for row in results):
            parser.exit(1, "Missing operating system scan coverage\n")
        blocked = [row for result in results for row in result.get("Vulnerabilities") or []
                   if row.get("Severity") in ("HIGH", "CRITICAL") and row.get("FixedVersion")]
        for row in blocked:
            print(row["VulnerabilityID"], row["Severity"], row["PkgName"], row["FixedVersion"])
        sys.exit(1 if blocked else 0)
    if not all((args.version, args.sha, args.architecture, args.digest, args.output)):
        parser.error("Incomplete release identity")
    evidence = release_evidence(report, args.version, args.sha, args.architecture, args.digest, image=args.image)
    Path(args.output).write_text(json.dumps(evidence, separators=(",", ":"), allow_nan=False) + "\n")
