import tempfile
import unittest
from pathlib import Path
from security_center.local_usage import scan_usage

class UsageTests(unittest.TestCase):
    def test_bounded_and_no_symlink(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            (p/"app").mkdir()
            (p/"app"/"test.db").write_bytes(b"x"*100)
            (p/"app"/"backup.tar").write_bytes(b"x"*200)
            (p/"outside").symlink_to("/etc",target_is_directory=True)
            data=scan_usage(p)
            self.assertEqual(data["bytes"],300)
            self.assertEqual(data["database_candidate_bytes"],100)
            self.assertEqual(data["archive_candidate_bytes"],200)
            self.assertEqual(scan_usage(p,max_entries=1)["status"],"partial")
