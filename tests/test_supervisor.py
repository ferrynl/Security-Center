import unittest
from unittest.mock import patch, MagicMock
from security_center.supervisor import fetch_incidents


class SupervisorTests(unittest.TestCase):
    def test_missing_token(self):
        self.assertEqual(fetch_incidents("host", "")["reason"], "missing_token")

    def test_invalid_path(self):
        with self.assertRaises(ValueError):
            fetch_incidents("addon", "test", addon="../host")
        with self.assertRaises(ValueError):
            fetch_incidents("host", "test", boot=-99)

    @patch("security_center.supervisor.http.client.HTTPConnection")
    def test_success_and_privacy(self, factory):
        conn = factory.return_value
        response = MagicMock(status=200)
        response.read1.side_effect = [b"2026-12-09 13:52:52+01:00 Out of memory token=SECRET", b""]
        conn.getresponse.return_value = response
        result = fetch_incidents("host", "TOKEN", boot=-1)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["report"]["counts"]["oom"], 1)
        self.assertNotIn("SECRET", str(result))
        self.assertNotIn("TOKEN", str(result))
        self.assertEqual(conn.request.call_args.args[:2], ("GET", "/host/logs/boots/-1?lines=1000&no_colors=1"))
        conn.close.assert_called_once()

    @patch("security_center.supervisor.http.client.HTTPConnection")
    def test_permission_denied(self, factory):
        factory.return_value.getresponse.return_value.status = 403
        self.assertEqual(fetch_incidents("core", "TOKEN")["reason"], "http_403")

    @patch("security_center.supervisor.http.client.HTTPConnection")
    def test_journal_query_for_every_source(self, factory):
        for source in ("core","host","supervisor","addon"):
            conn=factory.return_value
            response=MagicMock(status=200)
            response.read1.side_effect=[b"test",b""]
            conn.getresponse.return_value=response
            self.assertEqual(fetch_incidents(source,"TOKEN",addon="test_app")["status"],"ok")
            args=conn.request.call_args
            self.assertTrue(args.args[1].endswith("?lines=1000&no_colors=1"))
            self.assertNotIn("Range",args.kwargs["headers"])
