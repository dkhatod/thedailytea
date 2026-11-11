"""The plate opening is a content-dependent candidate, not a rule.

The harbour front page reads better with a plate opening (ticket #30). Three cases
decide whether that may become a rule, and the answer must be "no rule, a candidate":

* **no image** — nothing to plate. The edition must still print, in one page, complete.
* **small image** — a 240 px picture does not earn a plate (rule 5: a small picture
  prints at its own size, never upscaled). The story prints whole, without a plate.
* **later in source** — the picture sits at block 2, after two paragraphs. A plate
  would print the picture before the text that introduces it, which breaks source
  order; the story prints whole, in order.

Each case asserts the plan's own checks (exactly-once, source order, coverage) and
that no plate region was needed. If a candidate rule cannot survive these three
cases, it is not a rule.
"""

from __future__ import annotations

import json
from html import unescape
from pathlib import Path

from composition_workbench.experimental import verify, voice
from composition_workbench.experimental.proof import _one_page
from composition_workbench.model import load_scenario


def _para(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def _image(url: str, width: int, height: int, alt: str, caption: str) -> dict:
    return {
        "kind": "image",
        "url": url,
        "alt": alt,
        "caption": caption,
        "width": width,
        "height": height,
    }


def _item(body: list[dict], title: str) -> dict:
    return {
        "id": "lead",
        "title": title,
        "source": "The Ledger",
        "deck": "A deck for the fixture.",
        "byline": "R. Writer",
        "kind": "article",
        "body": body,
    }


CASES = {
    "no-image": [
        _item(
            [_para("The first paragraph of a story with no picture at all."),
             _para("A second paragraph, and no picture anywhere.")],
            "A story with no picture",
        )
    ],
    "small-image": [
        _item(
            [
                _image("art://small", 240, 160, "A small map", "A small map, at its own size."),
                _para("The first paragraph under a small picture."),
            ],
            "A story with a small picture",
        )
    ],
    "later-image": [
        _item(
            [
                _para("The opening paragraph, before any picture."),
                _para("A second paragraph before the picture."),
                _image(
                    "art://later",
                    1600,
                    1100,
                    "A picture later in the story",
                    "The picture, three blocks in.",
                ),
                _para("The paragraph after the picture."),
            ],
            "A story whose picture comes later",
        )
    ],
}


def _compose(tmp_path: Path, name: str):
    data = {
        "schema": 1,
        "name": name,
        "blurb": "An opening case.",
        "sections": [
            {
                "key": "f",
                "title": "Front",
                "blocks": [{"key": "s", "style": "story", "items": ["lead"]}],
            }
        ],
        "items": CASES[name],
    }
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(data))
    scenario = load_scenario(path)
    return scenario, voice.compose(scenario)


def _text(html: str) -> str:
    import re

    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def test_no_image_still_prints_in_one_complete_page(tmp_path: Path) -> None:
    scenario, plan = _compose(tmp_path, "no-image")
    assert verify.check(scenario, plan) == []
    assert len(plan.pages) == 1, "a short story with no picture fits one page"
    first = plan.pages[0]
    assert not any(region.role == "plate" for region in first.regions), (
        "there is nothing to plate"
    )
    lead = next(region for region in first.regions if region.role in {"lead", "story"})
    assert lead.part.end >= 1, "the reader gets body text on page 1"


def test_a_small_picture_does_not_earn_a_plate(tmp_path: Path) -> None:
    scenario, plan = _compose(tmp_path, "small-image")
    assert verify.check(scenario, plan) == []
    assert len(plan.pages) == 1
    first = plan.pages[0]
    assert not any(region.role == "plate" for region in first.regions), (
        "a 240 px picture prints at its own size, not as a plate"
    )
    # The fixture does have a picture for a plate to find; the *size* is why the
    # composer does not spend a plate on it.
    assert any(
        block.get("kind") == "image"
        for block in scenario.item("lead").body
    )
    html = _one_page(scenario, plan, first)
    assert html.count("<img") == 1, "the small picture prints once"


def test_a_later_picture_keeps_source_order_without_a_plate(tmp_path: Path) -> None:
    scenario, plan = _compose(tmp_path, "later-image")
    assert verify.check(scenario, plan) == []
    first = plan.pages[0]
    assert not any(region.role == "plate" for region in first.regions), (
        "a plate would print the picture before the text that introduces it"
    )
    html = _one_page(scenario, plan, first)
    lead = _text(html)
    opening = lead.index("The opening paragraph, before any picture")
    picture = lead.index("The picture, three blocks in")
    after = lead.index("The paragraph after the picture")
    assert opening < picture < after, "blocks print in source order"
    assert html.count("<img") == 1


def test_the_plate_candidate_is_never_the_only_device(tmp_path: Path) -> None:
    """Every case keeps a working non-plate opening, which is what makes the plate
    a candidate rather than a rule."""
    for name in CASES:
        scenario, plan = _compose(tmp_path, name)
        assert plan.pages, f"{name} must compose"
        assert verify.check(scenario, plan) == [], name
        assert plan.pages[0].device != "plate", name
