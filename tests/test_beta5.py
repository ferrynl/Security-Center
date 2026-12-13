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


class DiskHealthTests(unittest.TestCase):
    def test_missing_lifetime_never_claims_healthy(self):
        from security_center.storage import disk_health
        for data in (None, {}, {"disk_life_time": None},
                     {"disk_life_time": True}, {"disk_life_time": -1},
                     {"disk_life_time": float("inf")}, {"disk_life_time": 101}):
            with self.subTest(data=data):
                report = disk_health("token", lambda *_: data)
                self.assertEqual(report["status"], "unavailable")
                self.assertIsNone(report["warning"])
                self.assertIsNone(report["lifetime_used_percent"])
                self.assertEqual(report["smart_status"], "unavailable")

    def test_estimate_does_not_claim_smart_pass(self):
        from security_center.storage import disk_health
        for value, warning in ((0, False), (79.9, False), (80, True), (100, True)):
            report = disk_health("token", lambda *_: {"disk_life_time": value})
            self.assertEqual(report["lifetime_used_percent"], value)
            self.assertEqual(report["warning"], warning)
            self.assertEqual(report["smart_status"], "unavailable")
