import os
import tempfile
import unittest
from security_center.runtime_checks import check_runtime

class RuntimeChecksTests(unittest.TestCase):
    def test_pass_and_unknown_coverage(self):
        with tempfile.TemporaryDirectory() as path:
            checks = {c["key"]:c["status"] for c in check_runtime(path, uid=os.geteuid(), proc_status="CapEff: 0000\nNoNewPrivs: 1")["checks"]}
            self.assertEqual(checks["effective_capabilities"], "ok")
            self.assertEqual(checks["private_data_directory"], "ok")
            self.assertEqual(checks["installed_image_cves"], "unknown")
            os.chmod(path, 0o755)
            self.assertEqual(check_runtime(path, proc_status="")["checks"][3]["status"], "warning")
    def test_root_and_unknown(self):
        checks = check_runtime("/nonexistent-sc-test", uid=0, proc_status="CapEff: invalid")["checks"]
        self.assertEqual(checks[0]["status"], "warning")
        self.assertEqual(checks[1]["status"], "unknown")
        self.assertEqual(checks[2]["status"], "unknown")
