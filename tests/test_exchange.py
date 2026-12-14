import json
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from security_center import exchange, security_history
from tools.publish_scan_evidence import release_evidence


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = int(time.time())
        self.app = {"slug": "local_ha_seo", "version": "1.2"}
        self.config = {"image": "ghcr.io/ferrynl/seo", "observer": "observer.test",
                       "publisher": "publisher.test", "report": "report.test"}
        self.identity = dict(self.app, architecture="amd64", observed_at=self.now,
                             digest="sha256:" + "d" * 64, image=self.config["image"])
        self.scan = release_evidence({"Results": [{"Class": "os-pkgs"}]},
                                     "1.2", "a" * 40, "amd64", self.identity["digest"],
                                     image=self.config["image"])
        self.scan["scanned_at"] = self.now
        self.report = dict(schema_version=1, app="HA SEO", app_version="1.2", slug=self.app["slug"],
                           exported_at=datetime.fromtimestamp(self.now, timezone.utc).isoformat(),
                           local_checks=[{"key": "security_sessions", "status": "warning"}],
                           secret="never export")

    def test_opt_in_and_expiry(self):
        def read(root, host, path):
            return {"/v1/local_ha_seo/report": self.report, "/v1/local_ha_seo/installed": self.identity,
                    "/v1/local_ha_seo/scan": self.scan}[path]

        self.assertEqual(exchange.collect(self.root, [self.app], read), {})
        path = self.root / "feeds.json"
        path.write_text(json.dumps({"local_ha_seo": self.config}))
        feeds = exchange.collect(self.root, [self.app], read)
        feed = feeds["local_ha_seo"]
        self.assertEqual(feed["report"]["source"], "authenticated_feed")
        self.assertNotIn("never export", str(feed))
        self.assertEqual(feed["scan"]["status"], "matched_installed")
        self.assertIn("scan", exchange.apply_scans([self.app.copy()], feeds, self.now)[0])
        self.assertNotIn("scan", exchange.apply_scans([self.app.copy()], feeds, self.now + 301)[0])
        self.report["slug"] = "local_mybanksflow"
        self.assertIsNone(exchange.collect(self.root, [self.app], read)["local_ha_seo"]["report"])
        self.config["observer"] = self.config["publisher"]
        path.write_text(json.dumps({"local_ha_seo": self.config}))
        self.assertEqual(exchange.collect(self.root, [self.app], read)["local_ha_seo"]["scan"]["status"], "unavailable")

    def test_mismatch_and_staleness(self):
        for change in (dict(version="2"), dict(architecture="aarch64"), dict(slug="another"),
                       dict(image="other"), dict(observed_at=self.now+1), dict(digest="sha256:"+"e"*64)):
            result = exchange.installed(dict(self.identity, **change), self.scan, self.app,
                                        self.config["image"], self.now)
            self.assertNotIn("total", result)
        self.scan["scanned_at"] -= exchange.MAX_AGE + 1
        self.assertEqual(exchange.installed(self.identity, self.scan, self.app,
                                            self.config["image"], self.now), {"status": "stale"})

    def test_atomic_restart_and_limit(self):
        path = self.root / "history.json"
        report = {"build": {"version": "1", "sha": "a"*40}, "checks": [], "apps": [],
                  "inventory_status": "available", "cve": dict(self.scan, status="matched_build")}
        rows, _ = security_history.record(path, [], report, self.now)
        self.assertEqual(security_history.load(path, self.now), rows)
        with patch("security_center.history.os.replace", side_effect=OSError):
            self.assertEqual(security_history.record(path, rows, report, self.now+3600), (rows, "unavailable"))
        self.assertEqual(security_history.load(path, self.now), rows)
        path.write_text(json.dumps(rows * 721))
        self.assertEqual(len(security_history.load(path, self.now)), 720)
