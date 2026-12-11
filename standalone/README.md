# Security Center Pro

Development add-on. Build from repository root with `docker build -f standalone/Dockerfile .`. Admin-only Home Assistant ingress. Supervisor manager role is requested; it is broader than read-only, although the implementation only issues GET requests. Verify actual permissions and non-root storage access on Home Assistant before publishing.

Resource history is capped at 1440 samples and saved atomically to /data/security-center/history.json when writable. Logs are categorized in memory. App statistics are bounded to 32 entries and collected every two minutes. Cloudflare status indicates the detected add-on process state only, not public tunnel reachability. Export includes app slugs and should be reviewed before sharing. No raw log payloads or access tokens are returned. No telemetry or remote shell.

The release workflow stages exact scanned native images for HAOS testing. See HAOS_ACCEPTANCE.md. The store manifest must only be distributed after real HAOS validation and stable image publication.

Startup initializes only the private data subdirectory as root, then permanently drops to UID/GID 10001 before starting the HTTP server. The parent mount is not recursively changed. HAOS bind-mount acceptance remains required.
