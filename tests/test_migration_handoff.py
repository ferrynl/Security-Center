import json
import tempfile
import unittest
from pathlib import Path
from security_center.migration_handoff import publish,remove

class HandoffTests(unittest.TestCase):
    def test_only_supported_fields(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            publish([{"sampled_at":1,"cpu":5,"ram":10,"swap":0,"secret":"x"}],True,root,security_history=[{"sampled_at":1,"checks":{"non_root":"ok"}}])
            data=json.loads((root/"security.json").read_text())
            self.assertEqual(data["security_history"],[{"sampled_at":1,"checks":{"non_root":"ok"}}])
            self.assertEqual(data["history"],[{"sampled_at":1,"cpu":5,"ram":10,"swap":0}])
            self.assertEqual(json.loads((root/"security-settings.json").read_text()),{"smart_enabled":True})
            remove(root)
            self.assertFalse((root/"security.json").exists())
