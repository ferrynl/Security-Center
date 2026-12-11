# Deployment profiles

## Embedded Core (default)
App-local CVE evidence, security checks, and diagnostics. No new Supervisor permissions, host mounts, Docker socket, or privileged execution. Host application owns authorization.

## Standalone Security Center Pro
Optional administrator add-on for system-wide diagnostics. Explicitly enabled capabilities, read-only collection where supported, bounded polling and retention. Supervisor permissions must be verified on a real installation. Never hide Home Assistant security ratings or warnings. Do not mount the unrestricted Docker socket or expose a remote shell. Raw logs remain local; exports use allowlisted fields. No external telemetry or automatic privileged remediation.

## Integration boundary
Both profiles consume a pinned reviewed core release. Embedded apps do not inherit standalone privileges and must work without the standalone add-on. Any future cross-app summary API requires authentication, narrow scopes and separate threat review. A developer has no automatic access to the user's installation; diagnostics are shared only through explicitly authorized exports or connections.

## Release gate
Test authorization, denial of unavailable capabilities, data minimization, native prebuilt images, performance and recovery. No stable publication until required checks pass.
