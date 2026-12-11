import unittest
from security_center.apps import collect_apps
class ProgressiveTests(unittest.TestCase):
    def test_inventory_first_and_cloudflare(self):
        snapshots=[]
        def read(path,token):
            if path=="/addons":
                return {"addons":[{"slug":"cloudflare_tunnel","state":"started"},{"slug":"other","state":"started"}]}
            self.assertTrue(snapshots)
            return {"cpu_percent":1,"memory_usage":1024}
        result=collect_apps("token",read,snapshots.append)
        self.assertEqual(snapshots[0]["tunnel"],"app_started")
        self.assertEqual(len(snapshots[0]["apps"]),2)
        self.assertIsNone(snapshots[0]["apps"][0]["cpu_percent"])
        self.assertEqual(result["apps"][0]["memory_bytes"],1024)
    def test_failed_stats_not_zero(self):
        def read(path,token):
            return {"addons":[{"slug":"test","state":"started"}]} if path=="/addons" else None
        result=collect_apps("token",read)
        self.assertEqual(result["status"],"partial")
        self.assertIsNone(result["apps"][0]["cpu_percent"])
