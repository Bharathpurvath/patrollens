"""Serve the synthetic demo sites used by the sample dataset.

These pages are fictional. They exist so that the evidence-capture pipeline can
be demonstrated end to end without visiting a real suspect website and without
needing internet access.

    python tools/serve_mock_sites.py            # ports 8091, 8092, 8093
"""
from __future__ import annotations

import io
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "sample_data" / "mock_sites"

SITES = {
    8091: {
        "name": "kavipay-secure-login.in (demo replica)",
        "routes": {
            "/": ("site_a/index.html", 200, None),
            "/verify": ("site_a/index.html", 200, None),
            "/pay": ("site_a/pay.html", 200, None),
        },
    },
    8092: {
        "name": "quickcash-loan-apply.in (demo replica)",
        "routes": {
            "/": ("site_b/index.html", 200, None),
            "/apply": (None, 302, "/fee"),
            "/fee": ("site_b/fee.html", 200, None),
        },
    },
    8093: {
        "name": "chennaimart-offer.in (demo replica)",
        "routes": {
            "/": ("site_c/index.html", 200, None),
            "/checkout": (None, 302, "http://127.0.0.1:8092/fee"),
            "/contact": ("site_c/index.html", 200, None),
        },
    },
}


def qr_png() -> bytes:
    from PIL import Image, ImageDraw

    size = 220
    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)
    # Deterministic pseudo-QR pattern: decorative only, encodes nothing.
    seed = 12345
    cell = 10
    for y in range(0, size, cell):
        for x in range(0, size, cell):
            seed = (1103515245 * seed + 12345) % (2 ** 31)
            if seed % 3 == 0:
                draw.rectangle([x, y, x + cell - 1, y + cell - 1], fill="black")
    for corner in ((0, 0), (size - 70, 0), (0, size - 70)):
        x, y = corner
        draw.rectangle([x, y, x + 60, y + 60], outline="black", width=8)
        draw.rectangle([x + 18, y + 18, x + 42, y + 42], fill="black")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def make_handler(port: int):
    site = SITES[port]

    class Handler(BaseHTTPRequestHandler):
        server_version = "DemoReplica/1.0"

        def log_message(self, fmt, *args):  # keep the console quiet
            return

        def _resolve(self):
            path = self.path.split("?")[0]
            if path == "/qr.png":
                return "qr", None
            if path in site["routes"]:
                return site["routes"][path]
            return site["routes"]["/"]

        def _respond(self):
            target = self._resolve()
            if target == "qr":
                body = qr_png()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            filename, status, location = target
            if status in (301, 302):
                self.send_response(status)
                self.send_header("Location", location)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            body = (ROOT / filename).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = _respond
        do_POST = _respond

    return Handler


def main() -> int:
    servers = []
    for port in SITES:
        httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(port))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        servers.append(httpd)
        print(f"serving {SITES[port]['name']} on http://127.0.0.1:{port}")
    print("Press Ctrl+C to stop.")
    try:
        while True:
            threading.Event().wait(1)
    except KeyboardInterrupt:
        for httpd in servers:
            httpd.shutdown()
        print("\nstopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
