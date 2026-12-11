import tempfile
import unittest
from pathlib import Path
from security_center.memory import memory_snapshot


class MemoryTests(unittest.TestCase):
    def test_available_not_free(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)
            (p / "meminfo").write_text("MemTotal: 8000 kB\nMemFree: 100 kB\nMemAvailable: 4000 kB\nSwapTotal: 2000 kB\nSwapFree: 1000 kB\n")
            (p / "pressure").mkdir()
            (p / "pressure/memory").write_text("some avg10=0.00 avg60=0.00 avg300=0.00 total=1")
            data = memory_snapshot(root)
            self.assertEqual(data["ram"]["used_percent"], 50)
            self.assertEqual(data["swap"]["used_percent"], 50)
            self.assertEqual(data["pressure_percent"]["memory"]["some"]["avg300"], 0)
            self.assertIsNone(data["pressure_percent"]["io"])

    def test_missing_is_unknown(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(memory_snapshot(root)["ram"]["used_percent"])
