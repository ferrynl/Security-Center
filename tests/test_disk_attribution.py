import unittest
from security_center.storage import supervisor_disk_usage

class AttributionTests(unittest.TestCase):
    def test_explicit_bytes_only(self):
        def read(path, token):
            self.assertEqual(path, "/host/disks/usage")
            return {"system": {"used_bytes": 100}, "addons": 123, "secret": {"used_bytes": 99}}
        result = supervisor_disk_usage("token", read)
        self.assertEqual(result["items"], [{"category": "system", "used_bytes": 100}])
        self.assertEqual(result["unit"], "bytes")
    def test_missing(self):
        self.assertEqual(supervisor_disk_usage("", lambda *_:None)["status"], "unavailable")
