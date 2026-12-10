# Security-first release standard

Applies to Home Invest, HA-Bandwidth, Christmas Control Center, MyBanksFlow and Security Center. Security is a release requirement, not an optional feature.

## Required controls
- Scan the exact native runtime image on every supported architecture before publication. Block fixable HIGH and CRITICAL findings. Record all findings, including unfixed and lower severity findings; never interpret missing evidence as zero.
- Audit application dependencies independently for each runtime; review transitive dependencies and lockfiles. Prefer supported operating systems and runtimes.
- Scan source for secrets and insecure patterns; enable CodeQL where applicable. Add authenticated and unauthenticated web security regression tests and isolated OWASP ZAP tests where appropriate.
- Test authentication, authorization, ingress, SSRF, path traversal, injection, credential redaction, database migrations, backup and recovery. No scanning of user production systems without permission.
- Publish SBOMs and image digests; use prebuilt images, least privileges, reviewed dependencies and pinned CI actions. Never ship secrets in images or build logs.
- Run recurring scans against released images as well as development code. Treat scan errors as unknown and investigate. Do not silently suppress findings; exceptions require documented evidence, scope, expiry and review.
- Prioritize exploitable critical issues immediately, high issues next, then medium/low according to exposure and available fixes. Do not knowingly downgrade or break data integrity to obtain a green scan.
- Keep stable release publication gated on successful security and functional checks. Preserve previous stable releases for recovery; no automatic production changes from a scanner.

## Evidence and status
For each application record release, commit, image digest, architecture, scanner/version, timestamp, severity, package, fixed version, remediation state and test result. Security Center must distinguish detected, fix available, fix in progress, validated, released, installed, accepted risk and unknown.

## Rollout
This document defines the target standard, not a claim that every control has already been implemented. Track gaps and report failures explicitly.
