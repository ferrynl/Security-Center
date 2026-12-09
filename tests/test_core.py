import unittest
from security_center import summarize, export_report


class CoreTests(unittest.TestCase):
    def test_duplicates_and_fix(self):
        row = dict(VulnerabilityID="CVE-test", PkgName="pkg", Severity="HIGH", InstalledVersion="1", FixedVersion="2")
        scan = summarize({"app": {"Results": [{"Type": "os", "Vulnerabilities": [row, row]}]}}, "test")
        self.assertEqual(scan["raw_count"], 2)
        self.assertEqual(scan["count"], 1)
        self.assertEqual(scan["fixable"], 1)

    def test_private_fields_excluded(self):
        report = export_report(app="Test", version="1", local_checks=[
            {"key": "security_admins", "status": "ok", "detail": "secret", "token": "secret"},
            {"key": "portfolio", "status": "ok", "detail": "secret"}])
        self.assertNotIn("secret", str(report))
        self.assertIsNone(report["cves"])
        self.assertFalse(report["completeness"]["cves"])
        self.assertEqual(len(report["local_checks"]), 1)


if __name__ == "__main__":
    unittest.main()
