import unittest
from security_center.apps import collect_apps


class AppsTests(unittest.TestCase):
    def test_stats_and_tunnel(self):
        def read(path, token):
            if path == "/addons":
                return {"addons": [{"slug":"abc_cloudflared","state":"started"},{"slug":"../bad","state":"started"}]}
            return {"cpu_percent":2.5,"memory_usage":1024,"secret":"hidden"}
        result=collect_apps("token",read)
        self.assertEqual(len(result["apps"]),1)
        self.assertEqual(result["apps"][0]["cpu_percent"],2.5)
        self.assertEqual(result["tunnel"],"app_started")
        self.assertNotIn("hidden",str(result))

    def test_unavailable(self):
        self.assertEqual(collect_apps("",lambda *_:None)["status"],"unavailable")
