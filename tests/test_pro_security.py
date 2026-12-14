from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from security_center.evidence import collect_pro, MAX_AGE
from security_center.pro_reports import app_coverage, normalize, read_reports, write_reports, product
from security_center.pro_export import export_diagnostics
from security_center.security_history import load, record, safe_row
from tools.publish_scan_evidence import release_evidence

SHA = "a" * 40
DIGEST = "sha256:" + "d" * 64
NOW = int(datetime.now(timezone.utc).timestamp())
BUILD = {"version": "0.2.0-beta.3", "sha": SHA}
SLUG = "12abcd34_twinkly_kerst"
APP = {"slug": SLUG, "version": "2.0.3", "version_latest": "2.0.4", "update_available": True}


class ProSecurityTests(unittest.TestCase):
    def evidence(self):
        return release_evidence({"Results": [{"Class": "os-pkgs", "Target": "private-path", "Type": "alpine",
            "Vulnerabilities": [{"VulnerabilityID": "CVE-fixture", "PkgName": "example",
                                 "InstalledVersion": "1", "FixedVersion": "2", "Severity": "HIGH"}]}]},
            BUILD["version"], SHA, "amd64", DIGEST)

    def test_exact_release_match_and_unavailable_states(self):
        data = self.evidence()
        result = collect_pro(BUILD, reader=lambda url: data, machine="x86_64", now=data["scanned_at"])
        self.assertEqual(result["status"], "matched_build")
        self.assertEqual(result["findings"][0]["fixed"], "2")
        self.assertNotIn("private-path", str(result))
        self.assertEqual(collect_pro(BUILD, reader=lambda url: data, machine="aarch64")["status"], "identity_mismatch")
        self.assertEqual(collect_pro(BUILD, reader=lambda url: data, machine="x86_64",
                                     now=data["scanned_at"] + MAX_AGE + 1)["status"], "stale")
        data["findings"] = []
        self.assertEqual(collect_pro(BUILD, reader=lambda url: data, machine="x86_64")["status"], "unavailable")

    def report(self):
        return {"schema_version": 1, "app": "Christmas Control Center", "app_version": APP["version"],
                "exported_at": datetime.fromtimestamp(NOW, timezone.utc).isoformat(),
                "local_checks": [{"key": "ingress_access", "status": "ok", "secret": "never-export"},
                                 {"key": "unknown_check", "status": "ok"}],
                "cves": {"secret": "never-export"}}

    def test_only_opted_in_reports_for_installed_version_include_local_checks(self):
        report = normalize(SLUG, self.report(), now=NOW)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "reports.json"
            self.assertTrue(write_reports(path, {SLUG: report}))
            rows = read_reports(path)
        view = app_coverage([APP], rows, now=NOW)[0]
        self.assertEqual(view["status"], "reported")
        self.assertTrue(view["update_available"])
        self.assertEqual(view["cve_status"], "installed_digest_unavailable")
        self.assertEqual([item["key"] for item in view["checks"]], ["ingress_access"])
        self.assertNotIn("never-export", str(view))
        self.assertEqual(app_coverage([dict(APP, version="3.0")], rows, now=NOW)[0]["status"], "version_mismatch")
        self.assertEqual(app_coverage([APP], rows, now=NOW + 8 * 86400)[0]["status"], "stale")
        with self.assertRaises(ValueError):
            normalize("random_twinkly_kerst", self.report(), now=NOW)

    def test_new_owned_apps_and_future_reports(self):
        for slug, name in (("ha_seo", "HA SEO"), ("mybanksflow", "MyBanksFlow"),
                           ("ha_control_center_beta", "Home Control Center Beta")):
            self.assertEqual(product("12abcd34_" + slug), name)
            self.assertEqual(normalize(slug, dict(self.report(), app=name), now=NOW)["app"], name)
        report = normalize(SLUG, self.report(), now=NOW)
        self.assertEqual(app_coverage([APP], {SLUG: report}, now=NOW-1)[0]["status"], "stale")

    def test_inconsistent_release_evidence(self):
        data = self.evidence()
        data["severity"] = {"LOW": 1}
        self.assertEqual(collect_pro(BUILD, reader=lambda url: data, machine="x86_64")["status"], "unavailable")

    def test_unverified_history_has_no_totals(self):
        row = safe_row({"sampled_at": NOW, "build": BUILD, "checks": {}, "apps": {},
                        "cve": {"status": "stale", "total": 0, "fixable": 0}}, NOW)
        self.assertIsNone(row["cve"]["total"])

    def test_restart_bounded_history_and_export(self):
        report = {"build": BUILD, "checks": [{"key": "non_root", "status": "ok"}],
                  "cve": {"status": "matched_build", "total": 1, "fixable": 1, "digest": DIGEST},
                  "inventory_status": "available", "apps": app_coverage([APP], {}, now=NOW),
                  "history_storage": "ok"}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "history.json"
            rows, state = record(path, [], report, now=NOW)
            self.assertEqual(state, "ok")
            self.assertEqual(load(path, now=NOW), rows)
            self.assertFalse(load(path, now=NOW + 31 * 86400))
            self.assertEqual(record(path, rows, report, now=NOW)[0], rows)
            report["history"] = rows
        export = export_diagnostics(build=BUILD, now=NOW, health={}, history=[], incidents={},
            security=report, apps={"apps": [dict(APP, name="private-name")]},
            storage={"visible_files": {"status": "ok", "bytes": 42, "largest": [{"path": "private-file"}]}})
        self.assertEqual(export["schema_version"], 3)
        self.assertEqual(export["storage"]["local_aggregate"]["bytes"], 42)
        self.assertEqual(export["apps"]["apps"][0]["version"], APP["version"])
        self.assertEqual(export["coverage"]["app_storage"], "unavailable")
        self.assertNotIn("private-", str(export))
