# Security Center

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
