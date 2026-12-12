undefined
## Beta 3 evidence

The Security page shows Pro runtime checks, the published Trivy evidence for the
running Pro build and up to 30 days of hourly security observations. The matching
fields are the embedded build SHA, version and native architecture. The published
image digest identifies the scanned registry image. This is build matching, not
attestation of the installed container filesystem. The scan expires after 30 days.
No Docker socket or local scanner is used.

For a supported installed app, download its Security Center export as an
administrator and select that app in Pro before importing it. Pro retains only
allowlisted local check IDs, statuses, the report date and app version. A report
with no local checks shows that limitation. Remove the report from the same
form at any time. App reports expire after seven days or a version change.
Imported reports never provide image provenance. Other installed image scans
are shown as unverified when a trusted installed digest is unavailable.

Diagnostics export schema 3 adds installed app versions and bounded storage
aggregates, scan coverage and history. It omits filenames and raw logs.
