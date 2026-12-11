# Security Center

![Security Center 2027 vision](docs/images/security-center-2027.svg)

**Future vision:** a local-first network, hardware and application security platform. See the [illustrated 2027 roadmap](ROADMAP_2027.md) for planned capabilities, and the [core roadmap](ROADMAP.md) for the initial development work. Roadmap illustrations are concepts, not live security results.

Shared local security module for Home Invest, HA Bandwidth and Christmas Control Center.

## Architecture
- Python core: normalize Trivy scans and privacy-safe diagnostics.
- App adapters: host application owns authentication, authorization, local checks and configuration.
- UI and reusable CI workflows: subsequent integration stages.
- No telemetry, no central collection of user data, no runtime remote code loading.
- Pin a reviewed release or commit in each application, never a moving branch.

## Initial API
```python
from security_center import summarize, export_report
cves = summarize({"app": trivy_report}, release_commit)
report = export_report(app="Home Invest", version="0.70.61", cves=cves)
```
The host must restrict report generation and download to authorized administrators. A missing scan is represented by null, not zero findings. Patch availability reflects supplied scanner evidence.

## Status
0.1.0 development scaffold. Not yet integrated into consuming applications.

## System health development (target 0.2.0)

- `cpu_snapshot(previous)`: nonblocking CPU counters, utilization, load and pressure. First sample has unknown utilization.
- `memory_snapshot()`: RAM availability, swap and memory/I/O pressure; unavailable metrics are null.
- `analyze_logs(lines, source)`: bounded classification of caller-supplied log lines, returning only categories, severity and timestamps. Counts are pattern matches, not unique incidents.

These APIs do not fetch Supervisor logs, provide a dashboard, store history or change system state. App adapters must enforce administrator authorization, bounded fetches, retention and polling; no Docker socket or extra privileges are required for these helpers. Procfs scope may differ from container limits. This is development code, not a published 0.2.0 release.
