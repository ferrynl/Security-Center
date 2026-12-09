# Roadmap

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
