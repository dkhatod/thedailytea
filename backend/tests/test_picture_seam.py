"""The seam that gets measurements into the facts the paper composes from.

Two builds compose a paper, and both must read a measured picture:

- the **ingest** run, whose payload becomes the row the compose service reads (already
  tested in `test_picture_sizes.py`: `store_batch` measures the versions it inserts);
- the **dev review** build, which composes the captured private days for the station. Those
  captures predate ingest's desk — the brief's finding, 17 November: the corpus days' facts
  carried no `contrast` at all, so nothing could tell a plate that paints from a void.

The captured files under `harness-local/corpus/real/` are pinned and stay untouched (the
standing trap): a measured copy is read instead, from `harness-local/corpus/measured/` or
wherever `TDT_MEASURED_CORPUS` points.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.curated.probes.review import measured_day


def _day(name: str, *, contrast: float | None) -> dict[str, object]:
    """One captured day, as the corpus file states it, with or without a measurement."""
    image: dict[str, object] = {"url": "https://example.test/lead.jpg", "width": 1200}
    if contrast is not None:
        image["contrast"] = contrast
    return {
        "name": name,
        "window": {"start": "2026-11-16"},
        "items": [
            {
                "item_id": "one",
                "version_id": "one@1",
                "plugin": "rss",
                "source": "Example",
                "kind": "article",
                "title": "One",
                "url": "https://example.test/one",
                "payload": {"body": [{"kind": "paragraph", "text": "Body."}], "image": image},
            }
        ],
    }


def test_a_measured_copy_of_a_day_is_the_one_the_build_composes(tmp_path: Path) -> None:
    """A capture that was never decoded yields to its measured copy: the page reads facts."""
    captured = tmp_path / "real" / "live-2026-11-16.json"
    captured.parent.mkdir()
    captured.write_text(json.dumps(_day("live-2026-11-16", contrast=None)))
    measured = tmp_path / "measured"
    measured.mkdir()
    (measured / captured.name).write_text(json.dumps(_day("live-2026-11-16", contrast=0.12)))

    chosen = json.loads(measured_day(captured, measured).read_text())
    assert chosen["items"][0]["payload"]["image"]["contrast"] == 0.12


def test_a_day_with_no_measured_copy_is_read_as_captured(tmp_path: Path) -> None:
    """No measurement is not a reason to lose the day: the capture itself is composed."""
    captured = tmp_path / "real" / "live-2026-11-16.json"
    captured.parent.mkdir()
    captured.write_text(json.dumps(_day("live-2026-11-16", contrast=None)))
    missing = tmp_path / "measured"

    assert measured_day(captured, missing) == captured
