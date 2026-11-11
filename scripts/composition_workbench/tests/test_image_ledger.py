"""The picture ledger: every picture, its page, and where the reader painted it."""

from __future__ import annotations

import json
from pathlib import Path

from composition_workbench import emit, images
from composition_workbench.experiments import editorial_candidates as editorial
from composition_workbench.model import load_scenario


def _para(words: int) -> dict:
    return {"kind": "paragraph", "text": " ".join(["word"] * words)}


def _scenario(tmp_path: Path, *, items: int = 1, cover: bool = True) -> Path:
    body = [_para(90)]
    if cover:
        body.append(
            {"kind": "image", "url": "art://cover.jpg", "width": 1600, "height": 1100}
        )
    body += [
        {"kind": "image", "url": "art://wide.jpg", "width": 1600, "height": 1000},
        _para(30),
        {"kind": "image", "url": "art://small.jpg", "width": 200, "height": 160},
        _para(30),
    ]
    data = {
        "schema": 1,
        "name": "ledger",
        "blurb": "A cover, a wide picture, a small one.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [
                    {
                        "key": "stories",
                        "style": "story",
                        "items": [f"story-{n}" for n in range(items)],
                    }
                ],
            }
        ],
        "items": [
            {
                "id": f"story-{n}",
                "title": f"Story {n}",
                "source": "X",
                "deck": "A deck.",
                "byline": "R. Writer",
                "image": {"url": "art://cover.jpg", "width": 1600, "height": 1100},
                "body": body,
            }
            for n in range(items)
        ],
    }
    path = tmp_path / "ledger.json"
    path.write_text(json.dumps(data))
    return path


def _edition(tmp_path: Path) -> tuple[object, dict]:
    scenario = load_scenario(_scenario(tmp_path))
    profile = next(p for p in editorial.PROFILES if p.name == "editorial-calm")
    result = editorial.compose(scenario, profile)
    assert result.status != "refused", result.warnings
    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    return scenario, document


def test_every_picture_is_classified_and_none_is_lost(tmp_path: Path) -> None:
    scenario, document = _edition(tmp_path)
    pictures = images.ledger(scenario, document)
    kinds = {picture.drawn for picture in pictures}
    assert "unprinted" not in kinds, [p.as_dict() for p in pictures]
    assert "plate" in kinds, "the cover prints as the plate on part 1"
    assert kinds & {"figure", "inline"}, "the two body pictures must be drawn"
    for picture in pictures:
        if picture.drawn in images.DRAWN:
            assert picture.page, picture.as_dict()


def test_a_cover_is_not_listed_as_drawn_on_a_later_part(tmp_path: Path) -> None:
    scenario, document = _edition(tmp_path)
    pictures = [p for p in images.ledger(scenario, document) if p.item_id == "story-0"]
    plates = [p for p in pictures if p.drawn == "plate"]
    assert len(plates) == 1, [p.as_dict() for p in pictures]
    assert plates[0].block >= 0, "the plate is a body block, not a phantom identity"


def test_the_ledger_matches_a_reader_that_draws_everything_where_planned(
    tmp_path: Path,
) -> None:
    scenario, document = _edition(tmp_path)
    reader = {"pages": {}}
    for picture in images.ledger(scenario, document):
        if picture.drawn in images.DRAWN:
            reader["pages"].setdefault(picture.page, []).append(picture.url)
    report = images.review(scenario, document, reader)
    assert report["ok"] is True, report
    assert report["reader"]["moved"] == []


def test_a_picture_on_the_wrong_page_is_reported_not_counted(tmp_path: Path) -> None:
    scenario, document = _edition(tmp_path)
    pages = sorted(str(entry["page"]) for entry in document["items"])
    reader = {"pages": {}}
    moved = None
    for picture in images.ledger(scenario, document):
        if picture.drawn not in images.DRAWN:
            continue
        page = picture.page
        if moved is None and page:
            # Same total, wrong page: the defect equal counts hide.
            wrong = next(candidate for candidate in pages if candidate != page)
            reader["pages"].setdefault(wrong, []).append(picture.url)
            moved = (picture.identity, page, wrong)
            continue
        reader["pages"].setdefault(page, []).append(picture.url)
    assert moved is not None
    report = images.review(scenario, document, reader)
    assert report["ok"] is False
    assert report["reader"]["moved"], report["reader"]


def test_a_duplicate_reader_element_is_reported_as_extra(tmp_path: Path) -> None:
    scenario, document = _edition(tmp_path)
    reader: dict[str, list[str]] = {}
    for picture in images.ledger(scenario, document):
        if picture.drawn in images.DRAWN:
            reader.setdefault(picture.page or "", []).append(picture.url)
    first = next(page for page, urls in reader.items() if urls)
    reader[first] = reader[first] + [reader[first][0]]
    report = images.review(scenario, document, {"pages": reader})
    assert report["ok"] is False
    assert report["reader"]["extra"], report["reader"]


def test_one_picture_at_two_hosts_is_ambiguous_not_a_match(tmp_path: Path) -> None:
    scenario, document = _edition(tmp_path)
    pictures = images.ledger(scenario, document)
    twin = next(p for p in pictures if p.drawn in images.DRAWN)
    collided = images.Picture(
        item_id="other",
        block=9,
        url=f"https://other.example/copy/{images._key(twin.url)}",
        occurrence=1,
        drawn=twin.drawn,
        page=twin.page,
    )
    reader = {"pages": {twin.page or "A1": [twin.url]}}
    report = images.compare([*pictures, collided], reader)
    assert report.ok is False
    assert any(key.startswith("ambiguous:") for key in report.unexplained), report


def test_a_shared_picture_printed_twice_is_not_a_collision(tmp_path: Path) -> None:
    """The same URL in two stories is the same picture, drawn twice, on purpose."""
    scenario, document = _edition(tmp_path)
    pictures = images.ledger(scenario, document)
    twin = next(p for p in pictures if p.drawn in images.DRAWN)
    shared = images.Picture(
        item_id="other",
        block=9,
        url=twin.url,
        occurrence=1,
        drawn=twin.drawn,
        page=twin.page,
    )
    reader = {"pages": {twin.page or "A1": [twin.url, twin.url]}}
    report = images.compare([*pictures, shared], reader)
    assert not any(key.startswith("ambiguous:") for key in report.unexplained), report
    assert report.matched == 2, report


def test_a_picture_the_reader_paints_empty_is_a_missing_asset(tmp_path: Path) -> None:
    scenario, document = _edition(tmp_path)
    pictures = images.ledger(scenario, document)
    drawn = next(p for p in pictures if p.drawn in images.DRAWN)
    reader = {
        "pages": {
            drawn.page or "A1": [
                picture.url for picture in pictures if picture.page == drawn.page
            ]
        },
        "broken": [drawn.url],
    }
    report = images.review(scenario, document, reader)
    assert report["ok"] is False
    assert report["reader"]["broken"], report["reader"]


def test_a_proxied_picture_matches_its_source_url(tmp_path: Path) -> None:
    """The reader serves `art://x.jpg` from `/workbench/art/x.jpg`."""
    assert images._key("art://camera-page-1") == images._key(
        "http://127.0.0.1:5173/workbench/art/camera-page-1"
    )
    assert images._key("https://cdn/x.jpg?width=800") == "x.jpg"


def test_the_production_adapter_carries_the_solvers_part_numbers(
    tmp_path: Path,
) -> None:
    """Every part must not look like part 1: the reader draws the plate on part 1.

    The adapter copied the placement's blocks and span but not its part number, so
    the reader reprinted each cover on every continuation page: nineteen extra
    pictures in one edition whose totals still added up.
    """
    from composition_workbench.experiments import baseline

    body = [_para(40)] + [
        {"kind": "image", "url": "art://wide.jpg", "width": 1600, "height": 1000},
        _para(120),
    ] * 3
    data = {
        "schema": 1,
        "name": "parts",
        "blurb": "One story over several parts.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [{"key": "stories", "style": "story", "items": ["long"]}],
            }
        ],
        "items": [
            {
                "id": "long",
                "title": "A story long enough to continue",
                "source": "X",
                "deck": "A deck.",
                "byline": "R. Writer",
                "image": {"url": "art://cover.jpg", "width": 1600, "height": 1100},
                "body": body,
            }
        ],
    }
    path = tmp_path / "parts.json"
    path.write_text(json.dumps(data))
    scenario = load_scenario(path)
    result = baseline.compose(scenario)
    segments = [segment for page in result.pages for segment in page.segments]
    parts = [segment.part for segment in segments]
    assert len(segments) > 1, "the fixture must continue"
    assert parts == sorted(parts), parts
    assert parts[0] == 1
    assert parts[-1] == len(segments), parts
    assert all(segment.parts == len(segments) for segment in segments)

    document = emit.edition_document(result, scenario, rows_per_page=emit.page_rows())
    entries = [entry for entry in document["items"] if entry["item_id"] == "long"]
    assert [entry["part"] for entry in entries] == list(range(1, len(entries) + 1))
    # The story's plate decision stays true on every part so the reader suppresses
    # the body copy; only part 1 draws the plate itself.
    assert all(entry["display"]["plate"] for entry in entries)
    assert [entry["page"] for entry in entries if entry["part"] == 1] == ["A1"]


def test_a_placement_taller_than_the_page_is_reported_as_fill_overflow(
    tmp_path: Path,
) -> None:
    """A negative blank row is not fill: it is a page painted past its foot."""
    document = {
        "items": [
            {"page": "A1", "row": 0, "row_span": 39},
            {"page": "A2", "row": 0, "row_span": 46},
        ]
    }
    fill = emit.page_fill(document, rows_per_page=39)
    assert fill["over"] == [{"page": "A2", "bottom": 46, "excess": 7}], fill
    assert fill["blank_rows"] == 0, "an over-full page must not count as air"


def _document(*entries: dict) -> dict:
    return {"items": list(entries)}


def _entry(
    page: str,
    *,
    item: str = "story-0",
    part: int = 1,
    block_start: int = 0,
    block_end: int = 3,
    plate: bool = True,
    runs: list[dict] | None = None,
) -> dict:
    return {
        "item_id": item,
        "page": page,
        "part": part,
        "block_start": block_start,
        "block_end": block_end,
        "row_span": 20,
        "display": {"plate": plate, "runs": runs or []},
    }


def test_a_cover_no_part_printed_is_not_suppressed_it_is_lost(tmp_path: Path) -> None:
    """Negative regression: suppression must be earned by a printed plate.

    Part 1 refuses the plate and part 2 claims the cover prints as one, so the
    cover is drawn nowhere. Classing part 2's claim as `suppressed` would call that
    green: the ledger has to prove the plate printed before it believes a later
    part suppressed its reprint.
    """
    scenario = load_scenario(_scenario(tmp_path))
    document = _document(
        _entry("A1", part=1, plate=False, runs=[{"kind": "text", "from": 0, "to": 3}]),
        _entry("A2", part=2, block_start=4, block_end=6, plate=True,
               runs=[{"kind": "text", "from": 4, "to": 6}]),
    )
    pictures = images.ledger(scenario, document)
    cover = next(p for p in pictures if p.block == 1)
    assert cover.drawn == "unprinted", cover.as_dict()
    assert "no part drew it" in cover.note
    report = images.review(scenario, document)
    assert report["ok"] is False
    assert cover.identity in [p["identity"] for p in report["unprinted"]]


def test_a_printed_plate_still_explains_the_suppressed_reprint(tmp_path: Path) -> None:
    """The positive case the negative above must not break.

    The cover is one picture drawn once. What a later part suppresses is a
    *reprint*, so the row says `plate` and names the parts that do not reprint it.
    """
    scenario = load_scenario(_scenario(tmp_path))
    document = _document(
        _entry("A1", part=1, plate=True, runs=[{"kind": "text", "from": 0, "to": 3}]),
        _entry("A2", part=2, block_start=4, block_end=6, plate=True,
               runs=[{"kind": "text", "from": 4, "to": 6}]),
    )
    cover = next(p for p in images.ledger(scenario, document) if p.block == 1)
    assert cover.drawn == "plate", cover.as_dict()
    assert "parts A2 do not" in cover.note, cover.as_dict()


def test_a_second_copy_of_the_printed_cover_is_suppressed(tmp_path: Path) -> None:
    """A duplicate of a printed cover is the one case that is genuinely suppressed."""
    scenario = load_scenario(_scenario(tmp_path))
    document = _document(
        _entry("A1", part=1, plate=True, runs=[{"kind": "text", "from": 0, "to": 3}]),
    )
    only = images.ledger(scenario, document)
    cover = next(p for p in only if p.block == 1)
    assert cover.drawn == "plate"
    # The same file appears twice in the body (a copy author's mistake).
    item = scenario.item("story-0")
    doubled = dict(item.body[1])
    body = list(item.body)
    body.append(doubled)
    scenario.items["story-0"] = type(item)(
        id=item.id,
        title=item.title,
        source=item.source,
        body=tuple(body),
        deck=item.deck,
        byline=item.byline,
        image=item.image,
        image_width=item.image_width,
        image_height=item.image_height,
        kind=item.kind,
    )
    pictures = images.ledger(scenario, document)
    copy = next(p for p in pictures if p.block == len(body) - 1)
    assert copy.drawn == images.QUIET, copy.as_dict()
    assert "already prints this picture" in copy.note


def test_two_query_addressed_pictures_cannot_be_swapped(tmp_path: Path) -> None:
    """Negative regression: one path, two pictures, keyed apart by their query.

    Both URLs end in the same file name, so a filename key matches either one to
    either page and the swap reads as green. Identity keeps the query, so the swap
    is reported.
    """
    load_scenario(_scenario(tmp_path))
    left = "https://cdn.test/render?url=a.png"
    right = "https://cdn.test/render?url=b.png"
    assert images._key(left) == images._key(right) == "render", "the collision is real"
    assert images._identity(left) != images._identity(right)
    _document(
        _entry("A1", part=1, block_start=1, block_end=1,
               runs=[{"kind": "figure", "block": 1, "rows": 12}]),
        _entry("A2", part=2, block_start=2, block_end=2,
               runs=[{"kind": "inline", "block": 2, "rows": 2}]),
    )
    # Two pictures with the same path and the same file name, placed apart: the
    # plan's page for each is A1 and A2, and the reader drew them the other way.
    pictures = [
        images.Picture("story-0", 1, left, 1, "figure", "A1"),
        images.Picture("story-0", 2, right, 1, "inline", "A2"),
    ]
    report = images.compare(pictures, {"pages": {"A1": [right], "A2": [left]}})
    assert report.ok is False
    moved = {(m["identity"], m["reader_page"]) for m in report.moved}
    assert ("story-0#1", "A2") in moved, report.as_dict()
    assert ("story-0#2", "A1") in moved, report.as_dict()
    assert report.matched == 0


def test_two_pictures_under_one_file_name_are_never_matched_by_name(
    tmp_path: Path,
) -> None:
    """The fallback the proxy needs is refused as soon as the name is ambiguous."""
    scenario, document = _edition(tmp_path)
    pictures = images.ledger(scenario, document)
    twin = next(p for p in pictures if p.drawn in images.DRAWN)
    other = images.Picture(
        item_id="other",
        block=3,
        url=f"https://elsewhere.test/copy/{images._key(twin.url)}",
        occurrence=1,
        drawn=twin.drawn,
        page=twin.page,
    )
    reader = {"pages": {twin.page or "A1": [twin.url]}}
    report = images.compare([*pictures, other], reader)
    assert report.ok is False
    assert any(key.startswith("ambiguous:") for key in report.unexplained), report


def test_the_default_production_control_refuses_where_the_study_forces_on(
    tmp_path: Path,
) -> None:
    """Two controls, two policies: a refusal is the production outcome.

    The forced-partial study keeps composing past a section ceiling and reports
    what it cut. The default control must refuse the same material, or a report
    would credit the study's cuts to the composer.
    """
    from composition_workbench.experiments import baseline, production_default

    count = 30
    data = {
        "schema": 1,
        "name": "ceiling",
        "blurb": "More material than the edition page limit holds.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [
                    {
                        "key": "stories",
                        "style": "story",
                        "items": [f"long-{n}" for n in range(count)],
                    }
                ],
            }
        ],
        "items": [
            {
                "id": f"long-{n}",
                "title": f"Long story {n}",
                "source": "X",
                "body": [_para(320)],
            }
            for n in range(count)
        ],
    }
    path = tmp_path / "ceiling.json"
    path.write_text(json.dumps(data))
    scenario = load_scenario(path)

    forced = baseline.compose(scenario)
    default = production_default.compose(scenario)
    assert "diagnostic partial plan" in forced.label
    assert default.label == "Production solver (default policy)"
    assert forced.status == "composed"
    assert default.status == "refused", default.status
    assert default.pages == ()
    assert default.warnings
    assert "production outcome" in default.caveat
    assert "diagnostic" in default.warnings[1]


def test_page_order_reads_past_the_first_letter_run() -> None:
    """A 95-page paper reaches D79; ordering must not assume one letter."""
    pages = ["A9", "A10", "B1", "C57", "D79", "AA1"]
    assert sorted(pages, key=images._page_order) == [
        "A9",
        "A10",
        "B1",
        "C57",
        "D79",
        "AA1",
    ]
