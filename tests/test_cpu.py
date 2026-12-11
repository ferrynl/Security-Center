import tempfile
import unittest
from pathlib import Path
from security_center.cpu import cpu_snapshot, cpu_usage


class CPUTests(unittest.TestCase):
    def test_usage_and_missing(self):
        self.assertEqual(cpu_usage({"cpu": (100, 80)}, {"cpu": (200, 150)}), {"cpu": 30.0})
        self.assertIsNone(cpu_usage({"cpu": (200, 150)}, {"cpu": (100, 80)})["cpu"])
        with tempfile.TemporaryDirectory() as root:
            data, _ = cpu_snapshot(root=root)
            self.assertIsNone(data["utilization_percent"])
            self.assertIsNone(data["pressure_percent"])

    def test_proc_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)
            (p / "pressure").mkdir()
            (p / "pressure/cpu").write_text("some avg10=1.41 avg60=1.55 avg300=1.75 total=100")
            (p / "loadavg").write_text("0.54 0.76 0.80 1/100 10")
            (p / "stat").write_text("cpu 10 0 10 80 0 0 0 0\ncpu0 10 0 10 80 0 0 0 0")
            data, previous = cpu_snapshot(root=root)
            self.assertIsNone(data["utilization_percent"])
            (p / "stat").write_text("cpu 30 0 20 150 0 0 0 0\ncpu0 30 0 20 150 0 0 0 0")
            data, _ = cpu_snapshot(previous, root)
            self.assertEqual(data["utilization_percent"], 30.0)
            self.assertEqual(data["cores"]["cpu0"], 30.0)
            self.assertEqual(data["pressure_percent"]["some"]["avg300"], 1.75)
            self.assertEqual(data["load_average"]["5m"], 0.76)
