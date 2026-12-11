import tempfile
import unittest
from pathlib import Path
from security_center.hardware import hardware_snapshot
from security_center.archive import merge_archive, load_archive
from security_center.history import save_history

class Phase2Tests(unittest.TestCase):
    def test_hardware(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            (p/"cpuinfo").write_text("model name : Test CPU\ncpu MHz : 2400\n")
            zone=p/"class/thermal/thermal_zone0"
            zone.mkdir(parents=True)
            (zone/"type").write_text("x86_pkg_temp")
            (zone/"temp").write_text("45000")
            data=hardware_snapshot(p,p)
            self.assertEqual(data["cpu_temperature_c"],45)
            self.assertEqual(data["average_mhz"],2400)
    def test_archive(self):
        rows=[{"sampled_at":100,"cpu":20,"ram":40,"swap":None},{"sampled_at":200,"cpu":40,"ram":60,"swap":None}]
        result=merge_archive([],rows,now=3600)
        self.assertEqual(result[0]["cpu"],30)
        self.assertEqual(merge_archive(result,rows,now=3600),result)
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"archive.json"
            self.assertTrue(save_history(path,result))
            self.assertEqual(load_archive(path,now=172800),result)
