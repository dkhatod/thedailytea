"""One-command local review: serve a morning, accept marks, unseal predictions.

Stdlib http.server on one loopback port. The built HTML has no prediction values;
the engine's own prediction is computed here only after marks are submitted.
"""
# ruff: noqa: E501 - the response template keeps each CSS declaration on one line.

from __future__ import annotations

import argparse
import html
import json
import webbrowser
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import marks as marks_module  # pyrefly: ignore[missing-import]
from build import DURABLE  # pyrefly: ignore[missing-import]

MAX_BODY = 65_536


def _facts(root: Path, morning: str) -> dict[str, Any]:
    path = root / "data" / f"{morning}.json"
    if not path.is_file():
        raise FileNotFoundError(f"no built morning at {path}")
    return json.loads(path.read_text())


def _score(root: Path, payload: dict[str, Any], facts: dict[str, Any]) -> str:
    """The sealed lines, shown only in the POST response."""
    morning = str(facts["morning"])
    spread_facts = {int(row["index"]): row for row in facts["spreads"]}
    submitted = {int(row["index"]): row for row in payload["spreads"]}
    lines: list[str] = []
    for index, row in spread_facts.items():
        mark = submitted.get(index)
        if mark is None:
            lines.append(f"Spread {index}: still to mark.")
            continue
        predicted = "not" if row.get("critic_flagged") else "print"
        agreement = "agree" if mark["mark"] == predicted else "disagree"
        lines.append(
            f"Spread {index}: you marked {mark['mark']}; the engine predicted {predicted}. {agreement}."
        )
    note = root / "predictions" / f"{morning}.md"
    manager = note.read_text().strip() if note.is_file() else "none written"
    day = date.fromisoformat(morning)
    days = [day - timedelta(days=2), day - timedelta(days=1), day]
    counts = {d.isoformat(): len(facts["spreads"]) for d in days}
    run, statuses = marks_module.counter(root, days, counts)
    history = " · ".join(f"{d:%d %b}: {status}" for d, status in zip(days, statuses, strict=True))
    body = "\n".join(f"<li>{html.escape(line)}</li>" for line in lines)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Marks received — {morning}</title><style>
body{{background:#f2eee4;color:#1b221f;font:18px/1.5 Georgia,serif;max-width:900px;margin:0 auto;padding:56px}}
h1{{font:600 38px/1.1 Georgia,serif}}li{{margin:8px 0}} .small{{font-size:15px}}
</style></head><body><h1>Marks received</h1><ol>{body}</ol>
<p class="small">Manager's prediction: {html.escape(manager)}</p>
<p class="small">Printable mornings in a row: {run} / 3 · {html.escape(history)}</p>
<p><a href="/{morning}">Back to the morning</a></p></body></html>"""


def handler_for(root: Path):
    class ReviewHandler(BaseHTTPRequestHandler):
        server_version = "MorningReview/1"

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/":
                files = sorted((root / "data").glob("*.json"))
                if not files:
                    self._send(404, b"no built morning", "text/plain; charset=utf-8")
                    return
                path = "/" + files[-1].stem
            if not path.startswith("/"):
                self._send(400, b"bad path", "text/plain; charset=utf-8")
                return
            relative = Path(path.lstrip("/"))
            candidate = (
                root / (relative.with_suffix(".html") if relative.suffix == "" else relative)
            ).resolve()
            if not candidate.is_relative_to(root.resolve()) or candidate.suffix not in {
                ".html",
                ".png",
                ".woff2",
            }:
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            if not candidate.is_file():
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            content_type = {
                ".png": "image/png",
                ".woff2": "font/woff2",
            }.get(candidate.suffix, "text/html; charset=utf-8")
            self._send(200, candidate.read_bytes(), content_type)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_BODY:
                self._send(400, b"body too large", "text/plain; charset=utf-8")
                return
            raw = self.rfile.read(length)
            try:
                if "application/json" in self.headers.get("Content-Type", ""):
                    payload = json.loads(raw)
                else:
                    form = {key: values[0] for key, values in parse_qs(raw.decode()).items()}
                    morning = form.get("morning", "")
                    facts = _facts(root, morning)
                    index = int(form.get("index", "0"))
                    row: dict[str, Any] = {"index": index, "mark": form.get("mark", "")}
                    if form.get("word"):
                        row["word"] = form["word"]
                    previous = marks_module.latest(root, morning)
                    prior = [dict(entry) for entry in previous.spreads] if previous else []
                    prior = [entry for entry in prior if entry["index"] != index]
                    prior.append(row)
                    payload = {
                        "morning": morning,
                        "engine_sha": facts["engine_sha"],
                        "spreads": sorted(prior, key=lambda entry: int(entry["index"])),
                    }
                facts = _facts(root, str(payload.get("morning", "")))
                submitted = marks_module.validate(payload, len(facts["spreads"]))
                document = {
                    "morning": submitted.morning,
                    "engine_sha": facts["engine_sha"],
                    "spreads": list(submitted.spreads),
                    "marked_at": submitted.marked_at,
                }
                path = marks_module.append(
                    root,
                    marks_module.Marks(
                        submitted.morning,
                        document["engine_sha"],
                        submitted.spreads,
                        submitted.marked_at,
                    ),
                )
            except (KeyError, TypeError, ValueError, FileNotFoundError) as error:
                self._send(400, str(error).encode(), "text/plain; charset=utf-8")
                return
            print(
                f"POST /marks morning={submitted.morning} spreads={len(submitted.spreads)} -> {path.name}"
            )
            self._send(200, _score(root, document, facts).encode(), "text/html; charset=utf-8")

        def log_message(self, format: str, *args: object) -> None:
            """No item content and no request bodies in the log."""

    return ReviewHandler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--morning", type=date.fromisoformat, required=True)
    parser.add_argument("--port", type=int, default=4181)
    parser.add_argument("--root", type=Path, default=DURABLE)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    _facts(root, args.morning.isoformat())
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(root))
    url = f"http://127.0.0.1:{args.port}/{args.morning.isoformat()}"
    print(f"serving {url} from {root}")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
