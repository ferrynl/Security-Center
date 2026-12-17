# Changelog

## Unreleased security coverage
- Pull opt-in app checks over mutual TLS and verify image scans against a separate installation observer.
- Expire cached scan totals and retain hourly verified image counts. See docs/security-feeds.md.
- Recognize HA SEO, MyBanksFlow and Home Control Center Beta for opt-in local reports.
- Reject inconsistent scan evidence and future-dated app reports; distinguish build matching from installed digest verification.
- Suppress unverified historical CVE totals and expose partial app-check coverage.
- Add regression cases for the new coverage and validation rules.

## 0.2.0-beta.6

- Require patched Alpine SQLite, BusyBox and musl packages on AMD64 and ARM64, including CVE-2026-119586, CVE-2026-38753 and CVE-2026-107891. [#30](https://github.com/ferrynl/Security-Center/issues/30)

- Native AMD64 and ARM64 images passed automated acceptance. Independent scans of both published images each detected 32 packages and reported zero known CVEs at scan time. [Published image evidence](https://github.com/ferrynl/Security-Center/tree/main/release-evidence/41ba0d5f6228f7a688a56ccbd60f7f4d9eaeaf5e)
- Published to the Home Assistant test catalog as `candidate-41ba0d5f6228f7a688a56ccbd60f7f4d9eaeaf5e`. The catalog offer was observed on physical HAOS. On-device upgrade and rescan are pending. [Catalog publication](https://github.com/ferrynl/ha-apps/pull/144)

## 0.2.0-beta.5
- Responsive storage and backup tables, adaptive units and explicit missing values.
- Report whole backup sizes without implying per-app size or verified restore.
- Distinguish Supervisor lifetime estimate from unavailable full SMART telemetry; no additional host permissions.
- Add regression coverage for mobile tables, backup evidence and invalid disk telemetry.

## 0.2.0-beta.4
- Read explicit backup membership per installed app with bounded Supervisor requests. Restore remains unverified.
- Include allowlisted disk device, sector and configuration context in grouped incidents without raw log disclosure.

## 0.2.0 (unreleased)
- Standalone administrator ingress dashboard with CPU, memory, swap and pressure.
- Bounded categorized Supervisor log collection and sanitized export.
- Atomic local resource history with a 24-hour retention window.
- Native AMD64 and ARM64 acceptance and vulnerability checks.
- No changes to permissions of embedded applications.
- Real Home Assistant storage and Supervisor permission acceptance pending.

- Phase 2: backup growth detection, storage capacity, backup size chart and optional Supervisor storage breakdown.

- Add bounded hourly 30-day CPU/RAM/swap archive, chart inspection, app sorting and visible CPU hardware sensors.

- Add bounded core and pressure history and local app data inventory with explicit scope. File paths excluded from diagnostic exports.

- Parse Supervisor storage tree for per-app data/config usage, at most every six hours. Add bounded daily local database observations and Supervisor SSD lifetime estimate; full SMART remains unavailable without a separate privileged collector.

- Fix journal query syntax, publish app inventory before stats, improve mobile menu and backup chart peak highlighting (#8).
