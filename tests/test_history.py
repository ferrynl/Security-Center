import tempfile
import unittest
from pathlib import Path
from security_center.archive import hourly_sample, load_archive
from security_center.history import load_history, save_history


class HistoryTests(unittest.TestCase):
    def test_roundtrip_and_privacy(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "history.json"
            self.assertTrue(save_history(p, [{"sampled_at": 100, "cpu": 12, "ram": 30, "swap": None, "secret": "hidden"}]))
            self.assertEqual(load_history(p, now=101), [{"sampled_at": 100, "cpu": 12, "ram": 30, "swap": None}])
            self.assertEqual(load_history(p, now=90000), [])
            p.write_text("broken")
            self.assertEqual(load_history(p), [])

    def test_hardware_and_core_history_survive_reload_and_archive(self):
        rows = [
            {"sampled_at": 3500, "average_mhz": 2800, "cpu_temperature_c": 0,
             "cores": {f"cpu{i}": 25 for i in range(64)}},
            {"sampled_at": 3560, "average_mhz": 3000, "cpu_temperature_c": None},
            {"sampled_at": 3570},
        ]
        with tempfile.TemporaryDirectory() as root:
            recent = Path(root) / "history.json"
            archive = Path(root) / "hourly.json"
            self.assertTrue(save_history(recent, rows))
            loaded = load_history(recent, now=3600)
            self.assertEqual(loaded[0]["cores"]["cpu63"], 25)
            self.assertNotIn("average_mhz", loaded[2])
            self.assertTrue(save_history(archive, [hourly_sample(loaded, now=3600)]))
            hour = load_archive(archive, now=3600)[0]
            self.assertEqual(hour["average_mhz"], 2900)
            self.assertEqual(hour["cpu_temperature_c"], 0)
            self.assertEqual(hour["cores"]["cpu63"], 25)

    def test_unwritable(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(save_history(Path(root)/"missing"/"history.json", []))
