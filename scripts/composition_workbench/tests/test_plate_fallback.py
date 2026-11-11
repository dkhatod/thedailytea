"""The plate fallback: give up the picture's promotion, never the story's head.

When a story's opening carries a promoted plate and that makes the placement taller
than a page, the composer retries the opening **without the plate**. The picture then
prints at its own block, in source order, once. The headline, deck and byline stay,
because they are charged as furniture by the same measurer and nothing removes them.

If the opening still does not fit, the edition refuses and says which unit and why.
"""

from __future__ import annotations

import json
from pathlib import Path

from composition_workbench import emit
from composition_workbench.experiments import editorial_candidates as editorial
from composition_workbench.experiments.shapes import _paginate as shapes_paginate
from composition_workbench.model import load_scenario

WORD = "word"


def _para(words: int) -> dict:
    return {"kind": "paragraph", "text": " ".join([WORD] * words)}


def _cover(url: str, *, width: int = 1600, height: int = 1100) -> dict:
    return {
        "kind": "image",
        "url": url,
        "width": width,
        "height": height,
        "alt": "The cover picture",
    }


def _scenario(tmp_path: Path, *, first_words: int, with_cover: bool = True) -> Path:
    body = [_para(first_words)]
    if with_cover:
        body.append(_cover("art://cover"))
    body.append(_para(60))
    data = {
        "schema": 1,
        "name": "plate-fallback",
        "blurb": "An opening whose plate may not fit.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [{"key": "stories", "style": "story", "items": ["a"]}],
            }
        ],
        "items": [
            {
                "id": "a",
                "title": "A story with a promoted cover picture",
                "source": "X",
                "deck": "A deck that must survive the fallback.",
                "byline": "R. Writer",
                "kind": "article",
                "image": (
                    {"url": "art://cover", "width": 1600, "height": 1100}
                    if with_cover
                    else None
                ),
                "body": body,
            }
        ],
    }
    path = tmp_path / "plate-fallback.json"
    path.write_text(json.dumps(data))
    return path


def _compose(path: Path, profile_name: str = "editorial-calm"):
    scenario = load_scenario(path)
    profile = next(p for p in editorial.PROFILES if p.name == profile_name)
    return scenario, editorial.compose(scenario, profile)


def test_the_opening_drops_the_plate_and_keeps_the_story(tmp_path: Path) -> None:
    """With the plate the opening is too tall; without it the edition prints."""
    _scenario_obj, result = _compose(_scenario(tmp_path, first_words=320))
    assert result.status != "refused", result.warnings
    assert result.pages, "the edition must print"
    assert any("without a plate" in decision for decision in result.decisions), (
        result.decisions[:4]
    )
    # The head prints with the first placement: the story starts at block 0.
    first = next(
        segment
        for page in result.pages
        for segment in page.segments
        if segment.item_id == "a"
    )
    assert first.block_start == 0, "the headline, deck and byline print with block 0"


def test_the_picture_prints_once_and_in_source_order(tmp_path: Path) -> None:
    _scenario_obj, result = _compose(_scenario(tmp_path, first_words=320))
    assert result.status != "refused", result.warnings
    printed: list[int] = []
    for page in result.pages:
        for segment in page.segments:
            if segment.item_id == "a":
                printed.extend(range(segment.block_start, segment.block_end + 1))
    scenario = load_scenario(_scenario(tmp_path, first_words=320))
    image_index = next(
        index
        for index, block in enumerate(scenario.item("a").body)
        if block.get("kind") == "image"
    )
    assert printed.count(image_index) == 1, (
        f"the cover picture prints exactly once: index {image_index}, printed {printed}"
    )
    assert printed == sorted(printed), "blocks print in source order"
    assert printed == list(range(len(scenario.item("a").body))), "every block prints"


def test_the_fallback_is_not_a_licence_to_lose_the_head(tmp_path: Path) -> None:
    """The head is charged by the measurer either way: the fallback never strips it."""
    path = _scenario(tmp_path, first_words=320)
    scenario = load_scenario(path)
    with_plate = editorial.HeadingSafePages(scenario)
    without = editorial.HeadingSafePages(scenario, plate=False)
    item = scenario.item("a")
    role = "story"
    span = 12
    assert with_plate.height(item, span, role, 0, 0) > without.height(item, span, role, 0, 0), (
        "the plate must account for the difference, not the furniture"
    )
    # The cover block itself is measured differently (it *is* the plate in one model),
    # so the invariant is about prose: a text block costs the same either way.
    text_block = next(
        index
        for index, block in enumerate(item.body)
        if block.get("kind") == "paragraph" and index > 0
    )
    assert with_plate.height(item, span, role, text_block, text_block) == without.height(
        item, span, role, text_block, text_block
    ), "prose is measured identically with or without a plate"


def test_an_opening_that_cannot_fit_even_without_the_plate_refuses(tmp_path: Path) -> None:
    """No paragraph splitting, no silent loss: refuse and say which unit."""
    _scenario_obj, result = _compose(
        _scenario(tmp_path, first_words=4000, with_cover=False)
    )
    assert result.status == "refused", "an indivisible opening must refuse"
    warning = " ".join(result.warnings)
    assert "No measured candidate can safely place the next source unit" in warning
    assert "a from block 0" in warning
    assert result.pages == ()


# --- The seam that let a dropped plate come back -----------------------------
#
# The emitter used to *recompute* the plate from the item, so a page the plan
# measured without one was emitted with `plate: true` and a plate-ful row span.
# The reader then drew a plate the plan had not charged: 33 planned rows became
# 45 drawn. These tests compare the two layers entry by entry, which is the only
# check that can fail when both are individually plausible.


def _plan_of(result) -> dict[tuple[int, str, int], tuple[bool | None, int | None]]:
    return {
        (page.number, segment.item_id, segment.block_start): (
            segment.plate,
            segment.rect.rows if segment.rect else None,
        )
        for page in result.pages
        for segment in page.segments
    }


def _page_number(reference: object) -> int:
    digits = "".join(character for character in str(reference) if character.isdigit())
    return int(digits) if digits else 0


def test_the_emitted_edition_agrees_with_the_plan_on_every_page(tmp_path: Path) -> None:
    scenario, result = _compose(_scenario(tmp_path, first_words=320))
    assert result.status != "refused", result.warnings
    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    plan = _plan_of(result)
    disagreements = []
    for entry in document["items"]:
        key = (_page_number(entry["page"]), entry["item_id"], entry.get("block_start", 0))
        assert key in plan, f"{key} was emitted but the plan has no such placement"
        plate, rows = plan[key]
        emitted = entry["display"].get("plate")
        if plate is not None and emitted is not plate:
            disagreements.append(f"{key}: plan plate={plate}, emitted plate={emitted}")
        if rows is not None and entry["row_span"] != rows:
            disagreements.append(
                f"{key}: plan reserved {rows} rows, emission claims {entry['row_span']}"
            )
    assert not disagreements, disagreements


def test_a_page_that_dropped_its_plate_emits_no_plate(tmp_path: Path) -> None:
    scenario, result = _compose(_scenario(tmp_path, first_words=320))
    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    opening = next(
        entry
        for entry in document["items"]
        if entry["item_id"] == "a" and entry.get("block_start", 0) == 0
    )
    assert opening["display"].get("plate") is False, (
        "the reader suppresses the plate only when the document says false: "
        f"{opening['display'].get('plate')}"
    )


def test_the_picture_is_drawn_at_its_own_block_after_the_fallback(tmp_path: Path) -> None:
    """Not the plate, not nothing: the drawing plan names the picture once."""
    scenario, result = _compose(_scenario(tmp_path, first_words=320))
    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    image_index = next(
        index
        for index, block in enumerate(scenario.item("a").body)
        if block.get("kind") == "image"
    )
    figures = [
        (run.get("block"), entry["page"])
        for entry in document["items"]
        if entry["item_id"] == "a"
        for run in (entry["display"].get("runs") or [])
        if run.get("kind") == "figure"
    ]
    assert figures == [(image_index, figures[0][1])], (
        f"the picture prints once, at block {image_index}: {figures}"
    )
    assert any(entry["display"].get("plate") is False for entry in document["items"]), (
        "and it is not also printed as a plate"
    )


# --- The trial/commit seam ---------------------------------------------------
#
# The fallback scores a page under a "no plate" model, then commits a page. If
# those are two different models, the score belongs to a page nobody prints.


def _two_stories(tmp_path: Path) -> Path:
    """Two image-bearing stories and a brief: a page that can hold more than one."""
    long_body = [
        _para(320),
        _cover("art://a-cover"),
        _para(60),
        _cover("art://a-second"),
        _para(90),
    ]
    other_body = [_cover("art://b-cover"), _para(40)]
    brief_body = [_para(25)]
    data = {
        "schema": 1,
        "name": "trial-commit",
        "blurb": "A page that can carry a continuation and a brief.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [
                    {
                        "key": "stories",
                        "style": "story",
                        "items": ["a", "b"],
                    },
                    {"key": "briefs", "style": "brief", "items": ["c"]},
                ],
            }
        ],
        "items": [
            {
                "id": "a",
                "title": "A long story whose plate does not fit",
                "source": "X",
                "deck": "A deck.",
                "byline": "R. Writer",
                "kind": "article",
                "image": {"url": "art://a-cover", "width": 1600, "height": 1100},
                "body": long_body,
            },
            {
                "id": "b",
                "title": "A second story with its own picture",
                "source": "Y",
                "deck": "Another deck.",
                "byline": "S. Writer",
                "kind": "article",
                "image": {"url": "art://b-cover", "width": 1400, "height": 900},
                "body": other_body,
            },
            {
                "id": "c",
                "title": "A short brief",
                "source": "Z",
                "kind": "article",
                "body": brief_body,
            },
        ],
    }
    path = tmp_path / "trial-commit.json"
    path.write_text(json.dumps(data))
    return path


def _segments(page) -> list[tuple[str, int, int, int, int, bool | None]]:
    return [
        (
            segment.item_id,
            segment.block_start,
            segment.block_end,
            segment.span,
            segment.rect.rows if segment.rect else -1,
            segment.plate,
        )
        for segment in page.segments
    ]


def test_the_trial_model_is_the_commit_model(tmp_path: Path) -> None:
    """One story gives up its plate; the page must measure the same either way."""
    scenario = load_scenario(_two_stories(tmp_path))
    committed = editorial.HeadingSafePages(scenario)
    trial = committed.with_unplated("a")
    committed.unplated.add("a")
    roles = {
        "a": "story",
        "b": "story",
        "c": "brief",
    }
    section_of = {"a": "s1", "b": "s1", "c": "s1"}
    for shape in (editorial.OPENING, *editorial.CANDIDATES):
        stories = [[scenario.item("a"), 0], [scenario.item("b"), 0]]
        briefs = [scenario.item("c")]
        first = shape is editorial.OPENING
        trialled, _ = shapes_paginate(
            trial, shape, list(stories), list(briefs), roles, section_of, first=first
        )
        got, _ = shapes_paginate(
            committed, shape, list(stories), list(briefs), roles, section_of, first=first
        )
        assert _segments(trialled) == _segments(got), shape.name


def test_a_fallback_reason_is_recorded_once_for_the_committed_page(tmp_path: Path) -> None:
    _scenario_obj, result = _compose(_scenario(tmp_path, first_words=320))
    assert result.status != "refused", result.warnings
    reasons = [
        decision
        for decision in result.decisions
        if decision.startswith("opening without a plate")
    ]
    pages = {decision.split("on page ")[1].split(":")[0] for decision in reasons}
    assert len(reasons) == len(pages), (
        f"one reason per page, for the selected treatment: {reasons}"
    )


def test_a_fallback_page_carries_more_than_one_unit(tmp_path: Path) -> None:
    """The seam only bites where a page holds two units; this fixture must."""
    _scenario_obj, result = _compose(_two_stories(tmp_path))
    assert result.status != "refused", result.warnings
    widest = max(len(page.segments) for page in result.pages)
    assert widest > 1, "the fixture must produce a page with more than one placement"


def _mixed_page(tmp_path: Path) -> Path:
    """One page that carries an unplated continuation and a plated opening.

    The unplated story opens with a fallback (its cover is block 1), then its tail
    shares a page with a second story that still has its plate. Measuring both with
    one page model moved a row: 27 planned, 26 emitted.
    """
    body_a = [
        _para(260),
        _cover("art://a-cover"),
        _para(60),
    ]
    body_b = [_cover("art://b-cover"), _para(40)]
    data = {
        "schema": 1,
        "name": "mixed-model",
        "blurb": "Two stories, two measurement models, one page.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [{"key": "stories", "style": "story", "items": ["a", "b"]}],
            }
        ],
        "items": [
            {
                "id": "a",
                "title": "A story that gives its plate up",
                "source": "X",
                "deck": "A deck.",
                "byline": "R. Writer",
                "kind": "article",
                "image": {"url": "art://a-cover", "width": 1600, "height": 1100},
                "body": body_a,
            },
            {
                "id": "b",
                "title": "A story that keeps its plate",
                "source": "Y",
                "deck": "A deck.",
                "byline": "S. Writer",
                "kind": "article",
                "image": {"url": "art://b-cover", "width": 1400, "height": 900},
                "body": body_b,
            },
        ],
    }
    path = tmp_path / "mixed-model.json"
    path.write_text(json.dumps(data))
    return path


def test_a_page_may_hold_two_measurement_models(tmp_path: Path) -> None:
    scenario = load_scenario(_mixed_page(tmp_path))
    profile = next(p for p in editorial.PROFILES if p.name == "editorial-calm")
    result = editorial.compose(scenario, profile)
    assert result.status != "refused", result.warnings
    mixed = [
        page
        for page in result.pages
        if len({segment.item_id for segment in page.segments}) > 1
    ]
    assert mixed, "the fixture must put two stories on one page"
    for page in mixed:
        opening = [segment for segment in page.segments if segment.block_start == 0]
        continuing = [segment for segment in page.segments if segment.block_start > 0]
        if not (opening and continuing):
            continue
        assert {segment.plate_model for segment in opening} != {
            segment.plate_model for segment in continuing
        }, "one story keeps its plate, the other gave it up: the models must differ"
    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    models = {entry["display"]["plate_model"] for entry in document["items"]}
    assert models == {True, False}, f"emission must keep both models, got {models}"


def test_the_mixed_page_emits_the_rows_the_plan_measured(tmp_path: Path) -> None:
    """The mismatch: one page model applied to both placements moved a row."""
    scenario = load_scenario(_mixed_page(tmp_path))
    profile = next(p for p in editorial.PROFILES if p.name == "editorial-calm")
    result = editorial.compose(scenario, profile)
    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    plan = _plan_of(result)
    for entry in document["items"]:
        key = (_page_number(entry["page"]), entry["item_id"], entry.get("block_start", 0))
        plate, rows = plan[key]
        assert entry["row_span"] == rows, (
            f"{key}: plan reserved {rows} rows, emission claims {entry['row_span']}"
        )
        emitted = entry["display"].get("plate")
        if plate is not None:
            assert emitted is plate, f"{key}: plan plate={plate}, emitted={emitted}"


def test_a_story_that_prints_a_plate_suppresses_its_body_copy_on_every_part(
    tmp_path: Path,
) -> None:
    """The cover prints once, above part 1; later parts must not reprint it."""
    scenario = load_scenario(_mixed_page(tmp_path))
    profile = next(p for p in editorial.PROFILES if p.name == "editorial-calm")
    result = editorial.compose(scenario, profile)
    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    entries = [entry for entry in document["items"] if entry["item_id"] == "b"]
    assert len(entries) >= 2, "the fixture's second story spans more than one page"
    assert all(entry["display"].get("plate") is True for entry in entries), (
        "the story prints a plate; every part says so, and only part 1 draws it"
    )
    covers = [
        (entry["page"], run)
        for entry in entries
        for run in (entry["display"].get("runs") or [])
        if run.get("kind") in ("figure", "inline") and run.get("block") == 0
    ]
    assert covers == [], "the cover is the plate, not a picture in the flow"


def _banner_story(tmp_path: Path) -> Path:
    """A cover that is a rule, not a photograph: no plate, and no charge for one."""
    data = {
        "schema": 1,
        "name": "banner-cover",
        "blurb": "A cover the page contract refuses to promote.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [{"key": "stories", "style": "story", "items": ["banner"]}],
            }
        ],
        "items": [
            {
                "id": "banner",
                "title": "A story with a divider for a cover",
                "source": "X",
                "deck": "A deck.",
                "byline": "R. Writer",
                "kind": "article",
                "image": {"url": "art://rule", "width": 1600, "height": 120},
                "body": [
                    _cover("art://rule", width=1600, height=120),
                    _para(120),
                    _para(120),
                ],
            }
        ],
    }
    path = tmp_path / "banner-cover.json"
    path.write_text(json.dumps(data))
    return path


def test_a_cover_the_contract_refuses_is_never_charged_as_a_plate(
    tmp_path: Path,
) -> None:
    """Charging for a plate the reader will not draw leaves the page short.

    A banner cover measured as a plate reserved the plate's rows, drew nothing,
    and the sheet came out with blank rows the composer could have filled.
    """
    scenario = load_scenario(_banner_story(tmp_path))
    profile = next(p for p in editorial.PROFILES if p.name == "editorial-calm")
    result = editorial.compose(scenario, profile)
    assert result.status != "refused", result.warnings
    measured = [segment for page in result.pages for segment in page.segments]
    assert measured, "the fixture must print something"
    for segment in measured:
        assert segment.plate_model is segment.plate, (
            f"{segment.item_id}@{segment.block_start}: measured with "
            f"plate={segment.plate_model}, draws plate={segment.plate}"
        )
    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    opening = next(
        entry
        for entry in document["items"]
        if entry["item_id"] == "banner" and entry.get("block_start", 0) == 0
    )
    assert opening["display"]["plate"] is False
    assert opening["display"]["plate_model"] is False
