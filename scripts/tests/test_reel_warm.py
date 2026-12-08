"""NX2 falsifiers for the warm tier: every printed picture, two attempts, one named cause.

Run from the worktree root:
    python3 -m unittest discover -s scripts/tests -p test_reel_warm.py

The warm is the only network tier in the reel, so this test gives it a network of its own: a
local HTTP server that refuses once and then serves (the retry), and one address that is gone
(the named cause). No test asserts a real host.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

REPO = Path(__file__).resolve().parents[2]
#: A full path, so a test never depends on PATH ordering.
NODE = shutil.which("node") or "node"
WARM = REPO / "scripts" / "edition_reel" / "warm.mjs"


class _Server(BaseHTTPRequestHandler):
    """`/once.jpg` refuses the first request and serves the second; `/gone.jpg` is always 404."""

    seen: ClassVar[dict[str, int]] = {}

    def do_GET(self) -> None:
        count = self.seen.get(self.path, 0) + 1
        self.seen[self.path] = count
        if self.path == "/once.jpg" and count == 1:
            self.send_response(503)
            self.end_headers()
            return
        if self.path == "/gone.jpg":
            self.send_response(404)
            self.end_headers()
            return
        body = b"bytes"
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Silent: a test's server says nothing."""


@unittest.skipUnless(shutil.which("node"), "node is needed for the reel's warm tier")
class WarmTierTest(unittest.TestCase):
    def test_the_warm_tries_twice_walks_the_whole_tree_and_names_each_cause(self) -> None:
        _Server.seen = {}
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Server)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            once, gone = f"{base}/once.jpg", f"{base}/gone.jpg"
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                bundles, cache = root / "bundles", root / "cache"
                bundles.mkdir()
                plan = {
                    "pages": [
                        {
                            "n": 1,
                            "primitives": [
                                {"type": "picture", "src": once},
                                # A picture inside a block's own children: the old top-level
                                # scan never saw it, so it was never fetched (NX2).
                                {
                                    "type": "regions",
                                    "children": [{"type": "picture", "src": gone}],
                                },
                            ],
                        }
                    ]
                }
                (bundles / "day-test-a4.json").write_text(json.dumps(plan))

                done = subprocess.run(  # noqa: S603 - a fixed argv of this repo's own script
                    [
                        NODE,
                        str(WARM),
                        "--bundles",
                        str(bundles),
                        "--cache",
                        str(cache),
                        "--days",
                        "day-test",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                )

                self.assertEqual(done.returncode, 0, done.stderr)
                manifest = json.loads((cache / "warm-manifest.json").read_text())
                self.assertEqual(manifest["urls"], 2, "the nested picture is warmed too")
                self.assertEqual(manifest["fetched"], 1, "the refused one is fetched on retry")
                self.assertEqual(
                    manifest["failures"],
                    [
                        {
                            "id": hashlib.sha256(gone.encode()).hexdigest()[:16],
                            "cause": "http-404",
                        }
                    ],
                )
                self.assertEqual(_Server.seen["/once.jpg"], 2, "two attempts, not one")
                self.assertTrue(
                    list(cache.glob(f"{hashlib.sha256(once.encode()).hexdigest()}.*")),
                    "the bytes that did arrive are in the cache",
                )
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
