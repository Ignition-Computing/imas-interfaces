"""Lightweight dev server: static files + /api/check_dataset endpoint."""

import json
import os
import sys
from functools import partial
from http import HTTPStatus
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from imas_interfaces.check_dataset import check_dataset
from imas_interfaces.validate import validate_file

INTERFACES_DIR = Path(__file__).resolve().parents[1] / "interfaces"
SITE_DIR = Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/api/check_dataset":
            return self._handle_check_dataset()
        self.send_error(HTTPStatus.NOT_FOUND)

    def _handle_check_dataset(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))

        dataset_path = Path(body.get("dataset_path", ""))
        interface_rel_path = body.get("interface_rel_path", "")

        if not dataset_path.is_file():
            return self._json_response(
                {"error": f"Dataset not found: {dataset_path}"}, 400
            )

        interface_path = INTERFACES_DIR / interface_rel_path
        if not interface_path.is_file():
            return self._json_response(
                {"error": f"Interface not found: {interface_rel_path}"}, 400
            )

        errors = validate_file(interface_path)
        if errors:
            return self._json_response(
                {"error": f"Interface {interface_rel_path} has validation issues"},
                400,
            )

        missing = check_dataset(dataset_path, interface_path)
        return self._json_response({"missing": missing})

    def _json_response(self, data, status=200):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        if "/api/" in (args[0] if args else ""):
            super().log_message(format, *args)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="IMAS interfaces dev server")
    parser.add_argument("-p", "--port", type=int, default=8000)
    args = parser.parse_args()

    handler = partial(Handler, directory=str(SITE_DIR))
    server = HTTPServer(("", args.port), handler)
    print(f"Serving on http://localhost:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
