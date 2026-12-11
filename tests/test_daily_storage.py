import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone
from security_center.daily_storage import record_daily

class DailyTests(unittest.TestCase):
    def test_daily_growth(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"daily.json"
            d=lambda day:datetime(2026,12,day,tzinfo=timezone.utc)
            scan={"status":"ok","database_candidate_bytes":100}
            self.assertIsNone(record_daily(p,scan,d(10))["delta_bytes"])
            scan["database_candidate_bytes"]=200
            self.assertEqual(record_daily(p,scan,d(11))["delta_bytes"],100)
            scan["status"]="partial"
            self.assertIsNone(record_daily(p,scan,d(12))["delta_bytes"])
