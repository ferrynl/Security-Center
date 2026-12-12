import unittest
from security_center.logs import analyze_logs


class LogTests(unittest.TestCase):
    def test_oom_and_privacy(self):
        data = analyze_logs(["2026-12-09 13:52:52.123+01:00 kernel: Out of memory: Killed process 123 cloudflared total-vm:123 token=SECRET"], "host")
        self.assertEqual(data["counts"]["oom"], 1)
        self.assertEqual(data["events"][0]["timestamp"], "2026-12-09T13:52:52.123000+01:00")
        self.assertNotIn("SECRET", str(data))
        self.assertNotIn("total-vm", str(data))

    def test_bounds_and_unknown_timestamp(self):
        data = analyze_logs(["Reached 4096 pending messages"] * 8, "core", max_lines=4, max_events=2)
        self.assertEqual(data["lines_scanned"], 4)
        self.assertEqual(data["counts"]["websocket_backlog"], 4)
        self.assertTrue(data["input_truncated"])
        self.assertTrue(data["events_truncated"])
        self.assertEqual(len(data["events"]), 2)
        self.assertIsNone(data["events"][0]["timestamp"])

    def test_reject_unknown_source(self):
        with self.assertRaises(ValueError):
            analyze_logs([], "secret")

    def test_grouped_counts_and_timestamp_order(self):
        data = analyze_logs(["2026-12-11T09:27:43+01:00 I/O error token=SECRET",
                             "2026-12-11T09:26:43+01:00 I/O error /private/path",
                             "I/O error", "No space left on device"], "host", max_events=1)
        groups = {g["category"]:g for g in data["groups"]}
        self.assertEqual(groups["storage_error"]["count"], 3)
        self.assertEqual(groups["storage_error"]["undated"], 1)
        self.assertEqual(groups["storage_error"]["first_seen"], "2026-12-11T09:26:43+01:00")
        self.assertEqual(groups["disk_full"]["count"], 1)
        self.assertNotIn("SECRET", str(data))
        self.assertNotIn("/private/path", str(data))

    def test_clean_shutdown_not_warning(self):
        self.assertEqual(analyze_logs(["Database did shutdown cleanly"], "core")["groups"], [])
