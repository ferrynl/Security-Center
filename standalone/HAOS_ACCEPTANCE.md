# Stable release acceptance

Native container tests verify non-root execution, denied direct access, writable named-volume storage and persistence across container restart. They do not prove Home Assistant OS bind-mount ownership, ingress admin enforcement or Supervisor role access.

Before stable release, install the exact prebuilt candidate digest on a test HAOS system and record:
- Admin ingress loads; non-admin access and direct access denied.
- /data history storage reports ok, and samples survive stop/start and backup restore.
- Core, host and Supervisor log source status and installed app statistics; record permission-denied results, do not escalate blindly.
- No raw tokens or log payloads in export; no privileged Docker socket or host mounts.
- Startup, steady resource usage and restart behavior.
- Candidate image digest, HAOS and Supervisor versions, test date and results.

Do not publish stable store manifest until this evidence is available. If /data is not writable by UID 10001, resolve narrowly; do not make the entire host data tree world-writable.
