import unittest
from security_center.storage import supervisor_disk_usage, disk_health

class AttributionTests(unittest.TestCase):
    def test_tree(self):
        def read(path,token):
            self.assertEqual(path,"/host/disks/default/usage?max_depth=2")
            return {"children":[{"id":"system","used_bytes":100},
                {"id":"addons_data","used_bytes":300,"children":[{"id":"test_app","used_bytes":300}]},
                {"id":"apps_config","used_bytes":50,"children":[{"id":"test_app","used_bytes":50}]},
                {"id":"secret","used_bytes":99}]}
        result=supervisor_disk_usage("token",read)
        self.assertEqual(result["apps"][0]["reported_bytes"],350)
        self.assertEqual(len(result["items"]),3)
        self.assertEqual(result["unit"],"bytes")
    def test_missing(self):
        self.assertEqual(supervisor_disk_usage("",lambda *_:None)["status"],"unavailable")
        self.assertIsNone(disk_health("",lambda *_:None)["lifetime_used_percent"])
        self.assertTrue(disk_health("",lambda *_:{"disk_life_time":85})["warning"])
