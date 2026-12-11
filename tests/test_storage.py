import unittest
from security_center.storage import backup_inventory, filesystem_usage


class StorageTests(unittest.TestCase):
    def test_growth(self):
        def read(*_):
            return {"backups": [
                {"date":"2026-12-11T12:00:00+01:00","size":13800,"type":"full","name":"private"},
                {"date":"2026-12-11T11:00:00+01:00","size":5700,"type":"full"}]}
        result = backup_inventory("token", read)
        self.assertEqual(result["growth"]["percent"], 142.1)
        self.assertEqual(result["growth"]["delta_mb"], 8100)
        self.assertTrue(result["growth"]["warning"])
        self.assertNotIn("private", str(result))

    def test_unknown(self):
        self.assertEqual(backup_inventory("", lambda *_:None)["status"], "unavailable")
        self.assertIsNone(backup_inventory("", lambda *_:{"backups":[{"date":"invalid","size":1}]})["growth"])
        self.assertEqual(filesystem_usage("/unlikely-nonexistent-storage-path")["status"], "unavailable")
