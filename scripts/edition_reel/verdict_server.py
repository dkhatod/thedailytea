"""Loopback-only server for the reel index and its verdict taps.

It writes the taste ledger's own input draft, appends the owner's line once, then calls the
unchanged capture script. A failed capture is returned to the card; it is never hidden.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from verdict_draft import append_note, make_draft, run_capture, write_draft

MIME = {
    ".html": "text/html; charset=utf-8",
    ".png": "image/png",
    ".json": "application/json",
    ".txt": "text/plain; charset=utf-8",
}


def make_handler(out_dir: Path, ledger_dir: Path, repo: Path) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            super().log_message("%s %s", self.command, args[1] if len(args) > 1 else "")

        def _json(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _safe(self, name: str) -> Path | None:
            path = (out_dir / unquote(name)).resolve()
            return path if path.is_relative_to(out_dir.resolve()) and path.is_file() else None

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            target = self._safe("index.html" if path in ("/", "") else path.lstrip("/"))
            if target is None:
                self._json(404, {"error": "not found"})
                return
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", MIME.get(target.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length) or b"{}")
                if path == "/first-reaction":
                    text = str(body.get("text", ""))
                    if len(text) > 20000:
                        raise ValueError("first reaction is too long")
                    (out_dir / "first-reaction.txt").write_text(text)
                    self._json(200, {"ok": True})
                    return
                if path != "/verdict":
                    raise ValueError("no such endpoint")
                artifact = (out_dir / f"{body['day']}-a4.png").resolve()
                if not artifact.is_relative_to(out_dir.resolve()) or not artifact.is_file():
                    raise ValueError("the A4 sheet for this day is missing")
                note_date = str(body["review_date"])
                quote = append_note(
                    ledger_dir,
                    day=body["day"],
                    note=body["note"],
                    note_date=note_date,
                    section=f"edition reel {body.get('reel_id', '')}".strip(),
                )
                draft = make_draft(
                    day=body["day"],
                    reel_id=body["reel_id"],
                    review_date=note_date,
                    verdict=body["verdict"],
                    note=body["note"],
                    artifact_path=artifact.relative_to(repo).as_posix(),
                    scope={
                        "study": "edition-reel",
                        "reel": body["reel_id"],
                        "day": body["day"],
                        "department": "Print",
                    },
                    code=body.get("code"),
                    uncertainty_code=body.get("uncertainty_code"),
                    codes_path=ledger_dir / "CODES.json",
                )
                draft["note"]["quote"] = quote
                for entry in draft["codes"]:
                    entry["evidence"]["quote"] = quote
                write_draft(ledger_dir, draft)
                result = run_capture(ledger_dir)
                if result.returncode != 0:
                    raise RuntimeError(result.stderr.strip() or "capture.py failed")
                self._json(200, {"ok": True, "record_id": draft["owner_reaction_id"]})
            except (ValueError, KeyError, TypeError, RuntimeError) as exc:
                self._json(400, {"ok": False, "error": str(exc)})

    return Handler


def serve(out_dir: Path, ledger_dir: Path, repo: Path, port: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(out_dir, ledger_dir, repo))
    print(f"reel on http://127.0.0.1:{port}/ — ledger {ledger_dir}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
