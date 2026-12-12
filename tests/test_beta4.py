import unittest
from security_center.storage import backup_coverage
from security_center.logs import analyze_logs

class Beta4Tests(unittest.TestCase):
    def test_explicit_backup_membership(self):
        def read(path, token):
            if path == "/backups":
                return {"backups":[{"slug":"abc","date":"2026-12-12T10:00:00+01:00"},{"slug":"../bad","date":"2026-12-12T11:00:00+01:00"}]}
            self.assertEqual(path,"/backups/abc/info")
            return {"addons":[{"slug":"app_a","name":"SECRET"}]}
        rows=backup_coverage("token",[{"slug":"app_a"},{"slug":"app_b"}],read)
        self.assertEqual(rows["apps"][0]["status"],"membership_reported")
        self.assertEqual(rows["apps"][1]["status"],"not_verified")
        self.assertFalse(rows["apps"][0]["restore_verified"])
        self.assertNotIn("SECRET",str(rows))
    def test_context_is_bounded_and_private(self):
        report=analyze_logs(["I/O error, dev sda8, sector 123 token=SECRET"],"host")
        self.assertEqual(report["events"][0]["context"],{"device":"sda8","sector":123})
        self.assertNotIn("SECRET",str(report))
