import tempfile
import unittest
from pathlib import Path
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

    def test_unwritable(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(save_history(Path(root)/"missing"/"history.json", []))
