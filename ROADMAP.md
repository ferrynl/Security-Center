# Roadmap

## Security Center Pro beta 6

- [x] Patch and verify the native AMD64 and ARM64 images for the SQLite, BusyBox and musl advisories. [#30](https://github.com/ferrynl/Security-Center/issues/30)
- [x] Publish the exact candidate to the test catalog and confirm that Home Assistant offers the update. [Catalog publication](https://github.com/ferrynl/ha-apps/pull/144)
- [ ] Verify the upgrade, startup and a new scan of the running image on physical HAOS. [#32](https://github.com/ferrynl/Security-Center/issues/32)
- [ ] Show the numbered Pro beta alongside the immutable candidate identifier in the app and diagnostics. [#15](https://github.com/ferrynl/Security-Center/issues/15)

- [x] Independent Python package, version and scan normalization.
- [x] Allowlisted local diagnostic export and initial tests.
- [ ] Verified GitHub release evidence with per-app trusted configuration.
- [ ] Shared UI, filters, full export and translations.
- [ ] Reusable CI templates for Trivy, pip-audit, CodeQL, Gitleaks and ZAP.
- [ ] Home Invest integration with pinned module version.
- [ ] HA Bandwidth and Christmas Control Center adapters.
- [ ] Compatibility and release gates, documentation, migration and rollback tests.

## Future platform

See the [illustrated Security Center roadmap 2027](ROADMAP_2027.md) for the network, hardware, application and server security platform.

## Safe application delivery and emergency recovery

- [ ] Use prebuilt native GHCR images for every supported Home Assistant architecture; no local compilation in stable installations.
- [ ] Gate store publication on successful startup, migration, security checks and anonymous registry pulls.
- [ ] Document immutable version tags, image digests, rollback and registry visibility requirements.
- [ ] Add independent OpenWrt reachability monitoring and a separate emergency VPN.
- [ ] Add pre-update capacity checks (memory, CPU, disk), backup guidance and update recovery documentation.
- [ ] Provide optional authorized router-side watchdog and Wake-on-LAN, with manual approval and no automatic hard power cycling by default.

## December 2026: Pro dashboard redesign

Target dates are planning goals, not release guarantees.

### Phase 1 — December 11–14
- [ ] Fix HAOS private history directory permissions (#5); confirm on real HAOS.
- [ ] Responsive sidebar, compact health cards, clear light palette and accessible status indicators.
- [ ] Native image, browser layout and storage regression tests.

### Phase 2 — December 15–19 (started early)
- [ ] Backup & Storage Health Center (#7): inventory, growth alerts, filesystem usage, then per-app storage attribution.
- [ ] Interactive CPU/core, RAM, swap and pressure charts; 24h/7d/30d retention.
- [ ] Hardware details, temperature and disk capacity where available; sortable app statistics.

### Phase 3 — December 20–24
- [ ] Log filters, incident timeline and persistent incident history.
- [ ] Installed app CVE evidence, external tunnel reachability, reviewed diagnostics export.

### Phase 4 — December 25–31
- [ ] Mobile polish, Dutch/English, light/dark themes, accessibility and performance checks.
- [ ] Stable release only after HAOS acceptance; pinned prebuilt images and rollback guidance.

### Phase 2 validation notes
- Per-app storage uses Supervisor disk accounting (six-hour interval); real HAOS validation required.
- Daily database growth is currently limited to the Pro app's visible data; other app databases need independently scoped measurements.
- Disk lifetime uses the Supervisor estimate; full SMART attributes require a separately reviewed collector and are not implemented.
