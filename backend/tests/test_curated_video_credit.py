"""A video's credit carries no length where its still shows it (plan §8.0).

A list row (cover, contents, rundown) has no still, so it keeps the length:
the only place it prints. The same holds for any credit whose page prints no still
for that item, such as a quiet day's type-only cover lead.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, Length
from app.curated.flow import compose
from app.curated.flow.column_items import length_label
from app.curated.probes.review import CORPUS, _real_days
from app.curated.styles import load_style
from tests.curated_fixture import load_editions, load_facts
from tests.test_curated_critic_fixture import page as probe_page
from tests.test_curated_critic_fixture import picture, plan_of, text

STYLE = load_style()


def _credits_with_length(plan: EditorialPlan, facts: dict[str, ItemFacts]) -> list[str]:
    composed = compose(style=STYLE, plan=plan, facts=facts)
    found = []
    for page in composed.pages:
        stills = {
            p.picture_item_id or p.item_id
            for p in page.primitives
            if p.type == "picture" and (p.picture_item_id or p.item_id)
        }
        for primitive in page.primitives:
            item = facts.get(primitive.item_id or "")
            listed = (primitive.group_id or "").startswith(("cover:list", "rundown:"))
            if primitive.role != "credit" or listed or item is None or item.kind != "video":
                continue
            if item.item_id not in stills:  # no still on this page: the length prints here only
                continue
            words = str(length_label(STYLE, item))
            if not words:  # a short entry states no length: an empty needle matches every line
                continue
            found += [
                f"{page.role} {item.item_id}: {line.text}"
                for line in primitive.lines
                if words in line.text
            ]
    return found


def test_no_fixture_video_credit_prints_a_length() -> None:
    facts = load_facts()
    printed = [found for plan in load_editions() for found in _credits_with_length(plan, facts)]
    assert not printed


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_no_real_day_video_credit_prints_a_length() -> None:
    printed = [
        found
        for _name, plan, pool in _real_days()
        for found in _credits_with_length(plan, {item.item_id: item for item in pool})
    ]
    assert not printed


def _draws_a_picture(block: object) -> bool:
    """Whether a block draws a picture anywhere: the still the running time belongs beside."""
    primitives: list[object] = list(block.primitives)  # type: ignore[arg-type]
    while primitives:
        primitive = primitives.pop()
        if getattr(primitive, "type", None) == "picture":
            return True
        primitives.extend(getattr(primitive, "children", []) or [])
    return False


def test_the_credit_probe_catches_a_length_that_is_printed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative control: the probe is not passing because it never looks at a credit."""
    facts = load_facts()
    video = facts["m-v1"].model_copy(
        update={"length": Length(value=3, unit="watch", source="stated"), "unrecoverable": None}
    )
    still = picture(0, 0, 100, 56).model_copy(update={"item_id": "m-v1"})
    printed = plan_of(
        [
            probe_page(
                1,
                [
                    still,
                    text(0, 100, role="credit", words="Vox 3 min to watch", item_id="m-v1"),
                ],
            )
        ]
    )
    monkeypatch.setattr(__name__ + ".compose", lambda **_kwargs: printed)
    assert _credits_with_length(load_editions()[0], {"m-v1": video})


def test_no_video_block_names_a_length_in_its_credit() -> None:
    """By data: a video block states `{item.length}` only where the still itself is drawn.

    A credit has no still, so a length there would print twice on one page. The screening still
    (OakNova's 03:15 UTC pixel-guard ruling) is the one form that shows the still AND its running
    time: the length is the caption of the picture, not the credit's repetition of it.
    """
    video = [name for name in STYLE.blocks if "-video" in name]
    assert {"notice-video", "notice-video-cell", "cover-lead-video"} <= set(video)
    stated = [name for name in video if "{item.length}" in STYLE.blocks[name].model_dump_json()]
    assert stated == ["cover-lead-video-still"], (
        f"only the screening still prints its own running time, not {stated}"
    )
    assert _draws_a_picture(STYLE.blocks["cover-lead-video-still"]), (
        "the block that prints a video's length must draw the still it belongs to"
    )
