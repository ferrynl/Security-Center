"""Loopback mutual TLS integration with temporary, test-only certificates."""
from http.client import HTTPSConnection
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from security_center.exchange import read_feed
from tools.serve_security_feed import FeedServer, handler_for


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL CLI required")
class TransportTests(unittest.TestCase):
    def test_authenticated_read_and_rejections(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            def openssl(*args):
                subprocess.run(["openssl", *args], cwd=root, check=True, capture_output=True)

            key = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes"]
            openssl("req", "-x509", *key, "-days", "1", "-subj", "/CN=TestCA",
                    "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign",
                    "-keyout", "ca.key", "-out", "ca.pem")
            (directory / "extensions").write_text("basicConstraints=critical,CA:FALSE\n"
                                                  "subjectAltName=DNS:localhost\n"
                                                  "authorityKeyIdentifier=keyid,issuer\n")
            for role in ("server", "client"):
                openssl("req", "-new", *key, "-subj", "/CN=" + role, "-keyout", role + ".key",
                        "-out", role + ".csr")
                openssl("x509", "-req", "-days", "1", "-in", role + ".csr", "-CA", "ca.pem",
                        "-CAkey", "ca.key", "-CAcreateserial", "-extfile", "extensions", "-out", role + ".pem")
            openssl("req", "-x509", *key, "-days", "1", "-subj", "/CN=untrusted",
                    "-keyout", "untrusted.key", "-out", "untrusted.pem")
            openssl("verify", "-CAfile", "ca.pem", "server.pem")
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(directory / "server.pem", directory / "server.key")
            ctx.load_verify_locations(cafile=str(directory / "ca.pem"))
            ctx.verify_mode = ssl.CERT_REQUIRED
            (directory / "local_ha_seo.json").write_text('{"authenticated":true}', encoding="ascii")
            path = "/v1/local_ha_seo/report"

            class Endpoint(handler_for(directory, "report")):
                def do_GET(self):
                    if self.path == "/redirect":
                        self.send_response(302)
                        self.send_header("Location", path)
                        self.end_headers()
                        return
                    super().do_GET()

            with FeedServer(("127.0.0.1", 0), Endpoint, ctx) as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    def local(host, **kwargs):
                        return HTTPSConnection(host, port=server.server_port, **kwargs)

                    with patch("security_center.exchange.HTTPSConnection", local):
                        self.assertTrue(read_feed(directory, "localhost", path)["authenticated"])
                        with self.assertRaises(ValueError):
                            read_feed(directory, "localhost", "/v1/local_ha_seo/scan")
                        with self.assertRaises(ValueError):
                            read_feed(directory, "localhost", "/redirect")
                        with self.assertRaises(ssl.SSLCertVerificationError):
                            read_feed(directory, "127.0.0.1", path)
                        for ext in (".key", ".pem"):
                            shutil.copy(directory / ("untrusted" + ext), directory / ("client" + ext))
                        with self.assertRaises(OSError):
                            read_feed(directory, "localhost", path)
                finally:
                    server.shutdown()
                    worker.join()
