import unittest
from security_center.storage import backup_coverage


class BackupEvidenceTests(unittest.TestCase):
    def test_unavailable_inventory_has_explicit_status(self):
        result = backup_coverage("token", [None, {"slug": "app_a"}], lambda *_: None)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["apps"][0]["status"], "not_verified")
        self.assertIsNone(result["apps"][0]["backup_size_mb"])
        self.assertFalse(result["apps"][0]["restore_verified"])

    def test_reported_size_is_whole_backup_not_app_size(self):
        def read(path, token):
            if path == "/backups":
                return {"backups": [{"slug": "abc", "date": "2026-12-12T10:00:00+01:00"}]}
            return {"addons": ["app_a"], "size": 123.5}
        result = backup_coverage("token", [{"slug": "app_a"}, {"slug": "app_b"}], read)
        self.assertEqual(result["apps"][0]["backup_size_mb"], 123.5)
        self.assertIsNone(result["apps"][1]["backup_size_mb"])
        self.assertFalse(result["apps"][0]["restore_verified"])

    def test_invalid_backup_size(self):
        def read(path, token):
            if path == "/backups":
                return {"backups": [{"slug": "abc", "date": "2026-12-12T10:00:00+01:00"}]}
            return {"addons": ["app_a"], "size": float("nan")}
        result = backup_coverage("token", [{"slug": "app_a"}], read)
        self.assertIsNone(result["apps"][0]["backup_size_mb"])
        self.assertEqual(result["apps"][0]["status"], "membership_reported")
