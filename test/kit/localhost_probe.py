"""Runs inside the fence: a Python test that starts a server and connects to it."""

import http.client
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_: object) -> None:
        pass


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("GET", "/")
        answer = f"HTTP {connection.getresponse().status}"
    except OSError as error:
        answer = str(error)
    print(f"{'PASS' if answer == 'HTTP 200' else 'FAIL'}  L5  울타리 안에서 띄운 서버에 접속(Python): {answer}")


main()
