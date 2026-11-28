"""Refresh the minimal AllEvents fixture from one live London render.

Dev-only, one network read (~15 s). It writes the fixture and its provenance beside this
file. No item text is printed: only the selected ids, shapes and digests. Usage, from the
repository root:

    env PYTHONPATH=backend uv run python backend/tests/fixtures/all_events/recapture.py
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import UTC, datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

from app.composition.itemtime import ITEM_TIME_GRACE
from app.fetch.render import RenderService
from app.plugins.host import PluginHost

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
FALLBACK_ZONE = "UTC"

URL = "https://allevents.in/london/all"
FIXTURE = HERE / "london-live-minimal.html"
PROVENANCE = HERE / "PROVENANCE.json"
SHAPES = (
    "banner data-src",
    "banner CSS url",
    "stated price",
    "address suffix",
    "past beyond grace",
)


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class _Cards(HTMLParser):
    """Whole `<li class=event-card data-eid=...>` substrings, verbatim."""

    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=False)
        self.html = html
        self.starts = [0]
        for index, char in enumerate(html):
            if char == "\n":
                self.starts.append(index + 1)
        self.depth = 0
        self.start = 0
        self.cards: list[str] = []

    def _offset(self) -> int:
        line, column = self.getpos()
        return self.starts[line - 1] + column

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "li":
            return
        a = {key: (value or "") for key, value in attrs}
        classes = a.get("class", "").split()
        if self.depth == 0:
            if "event-card" in classes and a.get("data-eid"):
                self.start = self._offset()
                self.depth = 1
            return
        self.depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag != "li" or self.depth == 0:
            return
        self.depth -= 1
        if self.depth == 0:
            self.cards.append(self.html[self.start : self._offset() + len("</li>")])


def _location_text(card: str) -> str | None:
    """The location line, read structurally before the plugin knows how to."""
    match = re.search(
        r'<div[^>]*class="(?:[^"]*\s)?location[^"]*"[^>]*>(.*?)</div>',
        card,
        re.DOTALL | re.IGNORECASE,
    )
    if match is None:
        return None
    text = re.sub(r"<[^>]+>", " ", match.group(1))
    return " ".join(unescape(text).split()) or None


def _shape(card: str, location: str | None, past: bool) -> set[str]:
    """Which documented shape this real card covers; no text value is needed."""
    found: set[str] = set()
    if re.search(r'class="[^"]*banner-cont[^"]*"[^>]*\sdata-src=', card):
        found.add("banner data-src")
    if re.search(r'class="[^"]*banner-cont[^"]*"[^>]*\sstyle="[^"]*url\(', card):
        found.add("banner CSS url")
    if re.search(r'class="price"[^>]*>[^<]+', card):
        found.add("stated price")
    if location is not None and re.search(r"\s[-,]|\s\|\s|\s·\s", location):
        found.add("address suffix")
    if past:
        found.add("past beyond grace")
    return found


def _eid(card: str) -> str:
    match = re.search(r'data-eid="([^"]+)"', card)
    assert match is not None, "a selected card must carry data-eid"
    return match.group(1)


async def main() -> int:
    loaded, _ = PluginHost(REPO / "plugins").discover()
    plugin = next(item for item in loaded if item.manifest.id == "all_events")
    page = await RenderService().render(URL)
    raw = page.html
    scanner = _Cards(raw)
    scanner.feed(raw)
    now = datetime.now(UTC)
    described: list[tuple[str, set[str], str | None, bool]] = []
    for card in scanner.cards:
        items = plugin.module.extract_events(
            "<ul>" + card + "</ul>", now, FALLBACK_ZONE
        )
        started = items[0]["payload"].get("starts_at") if items else None
        past = bool(started and datetime.fromisoformat(str(started)) < now - ITEM_TIME_GRACE)
        location = _location_text(card)
        described.append((card, _shape(card, location, past), location, past))

    chosen: dict[str, tuple[str, set[str], str | None, bool]] = {}
    for shape in SHAPES:
        match = next((entry for entry in described if shape in entry[1]), None)
        if match is None:
            print(f"NO_CARD_FOR_SHAPE shape={shape!r} cards={len(scanner.cards)}")
            return 1
        chosen.setdefault(shape, match)

    unique = {id(entry[0]): entry for entry in chosen.values()}
    ordered = sorted(unique.values(), key=lambda entry: described.index(entry))
    body = "\n".join(entry[0] for entry in ordered)
    fixture = f"<html><body><ul>\n{body}\n</ul></body></html>\n"
    raw_fixture = fixture.encode()
    FIXTURE.write_bytes(raw_fixture)

    provenance = {
        "schema": 1,
        "lane": "events-plugin",
        "source_url": URL,
        "rendered_at": now.isoformat(),
        "render_status": page.status,
        "render_sha256": _digest(raw.encode()),
        "render_bytes": len(raw.encode()),
        "selection_rule": (
            "One whole, unedited <li class=event-card data-eid=...> per documented shape, "
            "in live order: " + "; ".join(SHAPES) + ". A missing shape fails the refresh."
        ),
        "fixture_path": str(FIXTURE.relative_to(REPO)),
        "fixture_sha256": _digest(raw_fixture),
        "fixture_bytes": len(raw_fixture),
        "cards": [
            {
                "eid": _eid(entry[0]),
                "shapes": sorted(entry[1]),
            }
            for entry in ordered
        ],
        "recapture_command": (
            "env PYTHONPATH=backend uv run python backend/tests/fixtures/all_events/recapture.py"
        ),
        "note": "Card bytes are verbatim; no title, body or image value is logged.",
    }
    PROVENANCE.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
    print(
        f"FIXTURE cards={len(ordered)} bytes={len(raw_fixture)}"
        f" sha256={provenance['fixture_sha256'][:12]}"
        f" render_sha256={provenance['render_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
