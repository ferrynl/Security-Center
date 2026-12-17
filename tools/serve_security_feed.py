"""Serve one role's pre-generated evidence over mutually authenticated HTTPS."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import ssl
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from security_center.evidence import MAX_BYTES
from security_center.pro_reports import product


def handler_for(directory, role):
    class EvidenceHandler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(4)
            super().setup()

        def do_GET(self):
            match = re.fullmatch(r"/v1/([a-z0-9_]{1,128})/(report|installed|scan)", self.path)
            if not match or match[2] != role or not product(match[1]):
                self.send_error(404)
                return
            try:
                with (directory / (match[1] + ".json")).open("rb") as source:
                    payload = source.read(MAX_BYTES + 1)
            except OSError:
                self.send_error(404)
                return
            if len(payload) > MAX_BYTES:
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    return EvidenceHandler


class FeedServer(HTTPServer):
    def __init__(self, address, handler, context):
        self.context = context
        super().__init__(address, handler)

    def get_request(self):
        connection, address = super().get_request()
        try:
            connection.settimeout(4)
            return self.context.wrap_socket(connection, server_side=True), address
        except OSError:
            connection.close()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("report", "installed", "scan"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--certificate", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--client-ca", required=True)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=443)
    args = parser.parse_args()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(args.certificate, args.key)
    context.load_verify_locations(cafile=args.client_ca)
    context.verify_mode = ssl.CERT_REQUIRED
    with FeedServer((args.bind, args.port), handler_for(args.directory, args.role), context) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
