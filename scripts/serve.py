#!/usr/bin/env python3
"""Serve Binjamin locally, like `python -m http.server`, plus two headers that unlock multi-threading.

The trash model (ONNX Runtime in the browser) can only use more than one CPU core when the page
is "cross-origin isolated". That needs these response headers:
    Cross-Origin-Opener-Policy: same-origin
    Cross-Origin-Embedder-Policy: credentialless
On a Raspberry Pi that's roughly the difference between 1 and 3 cores for the slowest step.

Usage (from anywhere):  python3 scripts/serve.py [port]      (default 8000)
Then open http://localhost:8000 (must be "localhost" for the camera + offline cache to work).
"""
import functools
import http.server
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
        self.send_header('Cross-Origin-Embedder-Policy', 'credentialless')
        self.send_header('Cache-Control', 'no-cache')  # edits show up on refresh
        super().end_headers()

    def log_request(self, code='-', size='-'):  # quiet: only log failed requests
        try:
            failed = int(code) >= 400
        except (TypeError, ValueError):
            failed = False
        if failed:
            super().log_request(code, size)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    handler = functools.partial(Handler, directory=ROOT)
    with http.server.ThreadingHTTPServer(('127.0.0.1', port), handler) as httpd:
        print(f'binjamin: http://localhost:{port}  (serving {ROOT}, multi-threading headers on)')
        httpd.serve_forever()


if __name__ == '__main__':
    main()
