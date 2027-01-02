"""Evening_paper preview: coherent fixture titles, no duplicate blocks, every pool item kept."""

from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.style_packs import PACKS  # noqa: E402

EVENING = PACKS / "evening_paper"


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _title(primitive: dict) -> str:
    return " ".join(str(line.get("text", "")) for line in (primitive.get("lines") or []))


def test_evening_paper_preview_has_no_duplicate_titles_and_keeps_every_item(
    tmp_path: Path,
) -> None:
    report = compose_ext.write_preview_bundle(EVENING, tmp_path)
    assert set(report["frames"]) == {"a4", "phone", "tabloid"}
    bundle = json.loads(Path(report["path"]).read_text(encoding="utf-8"))
    assert bundle["date"] == "2026-12-01"
    assert bundle["kind"] == "fixture"
    assert bundle["edition_id"] == "curated-fixture"
    items = set(bundle["items"])
    assert len(items) == 77
    for entry in bundle["frames"]:
        plan = entry["plan"]
        pages = plan["pages"]
        assert pages
        assert [page["n"] for page in pages] == list(range(1, len(pages) + 1))
        titles: collections.Counter[str] = collections.Counter()
        title_items: dict[str, set[str]] = collections.defaultdict(set)
        seen_items: set[str] = set()
        for page in pages:
            page_titles: list[str] = []
            for primitive in page["primitives"]:
                item_id = primitive.get("item_id")
                if item_id and not str(item_id).startswith("_desk:"):
                    assert item_id in items
                    seen_items.add(item_id)
                if primitive.get("role") == "title":
                    key = _norm(_title(primitive))
                    if key:
                        titles[key] += 1
                        page_titles.append(key)
                        if item_id:
                            title_items[key].add(item_id)
            assert len(page_titles) == len(set(page_titles)), page["n"]
        for key, count in titles.items():
            if count > 1:
                assert len(title_items[key]) == 1, (key, title_items[key])
                pages_with = [
                    page["n"]
                    for page in pages
                    if any(
                        primitive.get("role") == "title" and _norm(_title(primitive)) == key
                        for primitive in page["primitives"]
                    )
                ]
                assert pages_with[0] == 1, (key, pages_with)
        assert seen_items == items
