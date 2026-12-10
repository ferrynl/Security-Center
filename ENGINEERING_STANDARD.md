# Engineering Standard

Applies to all current and future applications. Security remains the highest priority.

## Ten principles

1. **Security First:** remediate vulnerabilities, enforce security gates and never hide findings.
2. **Ticket First:** track defects, improvements and remediation with GitHub issues; link changes and evidence.
3. **English First:** use English for GitHub issues, comments, commits, pull requests, documentation, release notes and technical logs.
4. **Privacy First:** prefer local processing, minimize data collection, protect credentials and assess GDPR obligations.
5. **Quality First:** test critical flows, regressions, migrations and supported architectures before release.
6. **Performance First:** measure CPU, memory, storage, network usage, startup time and image size against documented budgets.
7. **Recovery First:** validate backups, restoration and rollback; avoid irreversible migrations without a recovery plan.
8. **User First:** support mobile layouts, accessibility, localization and clear error messages.
9. **Transparency First:** publish accurate changelogs, known limitations, dependency inventories and security evidence; protect confidential findings.
10. **Automation First:** automate builds, tests, scans, evidence collection and reporting; keep production changes controlled.

## Release quality gate

- [ ] Functional and regression tests pass.
- [ ] No known fixable Critical or High findings in required scans; Medium, Low and Unknown findings triaged, with feasible fixes prioritized.
- [ ] Secret and source security checks pass.
- [ ] Database migration and data integrity checks pass where applicable.
- [ ] Backup, restoration and rollback validated where applicable.
- [ ] Resource consumption and image size checked against baselines.
- [ ] Exact prebuilt runtime images tested on every supported architecture.
- [ ] Mobile, accessibility and localization regressions checked where applicable.
- [ ] Related GitHub issues updated with evidence.
- [ ] English release notes and changelog updated.
- [ ] Appstore synchronization and published image references verified.

Missing evidence is not a pass. Non-applicable controls require a documented reason. Do not silently waive required controls. Publication must be blocked by failed mandatory gates; post-publication store synchronization is a separate verification step.

## Daily reporting

Report open, new, updated and resolved issues by priority; security findings and CVE identifiers; test coverage where measured; dependency age; image size and resource trends where measured; release and appstore status; progress against documented 1.0 milestones. Include links and distinguish unknown values from zero.

## Rollout

This policy defines the target standard. Each repository must implement and validate applicable controls before claiming compliance. Existing stable releases are not automatically republished. See [SECURITY_STANDARD.md](SECURITY_STANDARD.md).
