"""Falsifiers for the art-director loop.

The loop is an instrument: it must select real printed pages, crop them from the shooter's
own grid, name a bad style key without a traceback, and refuse a day whose route did not
fire. These tests use small plan documents, not a live browser or the corpus.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from loop import (  # noqa: E402
    check_rows,
    empty_picture_rows,
    error_file,
    page_crop,
    route_rows,
    sheet_pad,
    style_error,
    targets,
)
from reel import DEFAULT_CORPUS, DEFAULT_MEASURED, corpus_days, corpus_of, parser  # noqa: E402

GRID = {"columns": 3, "width": 794, "gap": 24, "pad": 24}


def plan_document() -> dict:
    palette = {
        "stock": "#f3eee3",
        "paper": "#f3eee3",
        "ink": "#1b1a17",
        "chalk": "#1b1a17",
        "accent": "#e0b26a",
        "accent_paper": "#876223",
        "soft": "#6d706a",
    }
    pages = []
    for number, section in enumerate(
        ("cover", "contents", "lead", "lead", "watch_grid", "more"), 1
    ):
        pages.append(
            {
                "n": number,
                "role": "body" if number > 2 else section,
                "section": section,
                "stock": number == 1,
                "primitives": [
                    {"type": "text", "role": "label", "tone": "accent", "size_px": 12.0}
                ],
            }
        )
    return {"palette": palette, "pages": pages}


def test_target_indices_come_from_the_plan_pages() -> None:
    """The five frames are selected by role/section, never by a fixed page number."""
    found = targets(plan_document())
    assert found == {"cover": 0, "contents": 1, "news": 2, "watching": 4, "more": 5}


def test_a_page_the_edition_did_not_print_is_not_invented() -> None:
    document = plan_document()
    document["pages"] = document["pages"][:1]
    found = targets(document)
    assert found["watching"] is None and found["more"] is None


def test_pad_is_read_from_the_manifest_when_state_is_present() -> None:
    grid = {"columns": 3, "width": 794, "gap": 24, "pad": {"x": 49, "y": 24}}
    assert sheet_pad(grid, sheet=(2528, 1171), pages=1, height_px=1123) == (49, 24)


def test_pad_is_measured_from_the_sheet_when_the_manifest_has_none() -> None:
    """The shooter's horizontal pad is 49 px, not the CSS value of 24."""
    grid = {"columns": 3, "width": 794, "gap": 24}
    assert sheet_pad(grid, sheet=(2528, 1171), pages=1, height_px=1123) == (49, 24)


def test_a_stale_strip_count_does_not_make_the_pad_negative() -> None:
    grid = {"columns": 18, "width": 390, "gap": 12}
    assert sheet_pad(grid, sheet=(6838, 892), pages=18, height_px=844) == (8, 24)


def test_a_phone_sheet_at_the_shooter_viewport_floor_still_crops() -> None:
    """A short or many-page phone day must not defeat the crop at 2560x1400.

    `shoot.mjs:105` states phone columns from the day's page count and `:108-112`
    floors every viewport at 2560x1400. The pad may be wider than the CSS margin
    on a short day; the sheet is the authority, not a plausible-margin cap.
    """
    one_page = {"columns": 1, "width": 390, "gap": 12}
    seven_pages = {"columns": 7, "width": 390, "gap": 12}
    assert sheet_pad(one_page, sheet=(2560, 1400), pages=1, height_px=844) == (1085, 278)
    assert sheet_pad(seven_pages, sheet=(2560, 1400), pages=7, height_px=844) == (80, 278)


def test_crop_offsets_use_the_measured_pad() -> None:
    """Page 4 of a three-column A4 sheet sits in column 0, row 1."""
    x, y, width, height = page_crop(GRID, height_px=1123, index=3, pad=(49, 24))
    assert (x, y, width, height) == (49, 24 + 1123 + 24, 794, 1123)


def test_watch_plane_accent_is_allowed_on_its_own_dark_ground() -> None:
    document = plan_document()
    document["pages"][0]["stock"] = False
    document["pages"][4]["stock"] = True
    document["pages"][4]["primitives"][0]["tone"] = "accent"
    document["palette"]["stock"] = "#1b211c"
    plane = {"stock": "#1b211c", "accent": "#e0b26a"}
    allowed = {row["check"]: row for row in check_rows(document, plane)}
    refused = {row["check"]: row for row in check_rows(document)}
    assert allowed["accent_only_on_paper"]["status"] == "PASS"
    assert refused["accent_only_on_paper"]["status"] == "FAIL"


def test_an_empty_picture_box_is_an_error() -> None:
    rows = empty_picture_rows(
        [
            {"day": "d", "frame": "a4", "pictures": {"printed": 1, "broken": 0}},
            {"day": "e", "frame": "phone", "pictures": {"printed": 0, "broken": 1}},
        ]
    )
    assert [row["status"] for row in rows] == ["PASS", "FAIL"]


def test_a_token_error_points_at_the_sheet() -> None:
    assert error_file(ValueError("no token `colour.look.paper.stock`")) == "tokens.json"


def test_a_missing_browser_dependency_has_a_real_fix() -> None:
    error = RuntimeError("ERR_MODULE_NOT_FOUND playwright/index.mjs")
    assert "npm ci" in style_error(error, "picture-cache")["fix"]


def test_an_extra_style_key_names_the_key_and_the_fix() -> None:
    from pydantic import ValidationError

    from app.curated.contracts.style import Look

    try:
        Look.model_validate(
            {
                "look_id": "paper",
                "group": "Page",
                "name": "Paper",
                "sentence": "House",
                "stock": "#f3eee3",
                "ink": "#1b1a17",
                "accent": "#876223",
                "second": "#5b6e57",
                "lead": "cover",
                "bogus": 1,
            }
        )
    except ValidationError as error:
        typed = style_error(error, "looks.json")
        assert typed["key"].endswith("bogus")
        assert "Remove the unknown key" in typed["fix"]
    else:
        raise AssertionError("an extra key was accepted")


def test_a_bad_style_key_names_the_file_key_and_fix() -> None:
    """A designer sees one line, not a traceback or a Python object repr."""
    error = ValueError("no token `colour.day.unknown`: `colour.day` names nothing")
    typed = style_error(error, "tokens.json")
    assert typed["file"] == "tokens.json"
    assert "colour.day.unknown" in typed["key"]
    assert "token" in typed["message"].lower()
    assert typed["fix"]
    assert "Traceback" not in str(typed)


def test_a_day_with_no_route_fails_the_route_table() -> None:
    """A route-less day is a harness defect, not a page to judge."""
    rows = route_rows({"day-a": {"frame": "a4", "routes": [], "refusal": None}})
    assert rows[0]["status"] == "FAIL"
    assert rows[0]["reason_codes"] == []


def test_accent_on_a_dark_ground_fails_even_when_the_ratio_is_high() -> None:
    """The house has one accent hue on cream; a dark slab with gold is the ugly case."""
    document = plan_document()
    document["pages"][0]["stock"] = True
    document["palette"]["stock"] = "#1b1a17"
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["accent_only_on_paper"]["status"] == "FAIL"
    assert rows["one_accent"]["status"] == "PASS"


def test_text_contrast_uses_the_ground_it_prints_on() -> None:
    """Accent ink is measured against its own page ground, not the scheme's paper."""
    document = plan_document()
    document["pages"][1]["primitives"][0]["tone"] = "accent"
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["text_contrast_aa"]["status"] == "PASS"
    assert rows["text_contrast_aa"]["worst_ratio"] >= 4.5


def test_a_real_headline_saying_round_is_not_dev_text() -> None:
    document = plan_document()
    document["pages"][2]["primitives"][0]["role"] = "body"
    document["pages"][2]["primitives"][0]["lines"] = [{"text": "Wasserman Final Round"}]
    row = next(r for r in check_rows(document) if r["check"] == "dev_words")
    assert row["status"] == "PASS"
    document["pages"][2]["primitives"][0]["role"] = "label"
    row = next(r for r in check_rows(document) if r["check"] == "dev_words")
    assert row["status"] == "FAIL"


def test_preflight_findings_are_shown_not_swallowed() -> None:
    document = plan_document()
    document["findings"] = [
        {"kind": "limit", "code": "text_contrast.below_floor", "params": {}},
        {"kind": "layout", "code": "route.selected", "params": {}},
    ]
    row = next(r for r in check_rows(document) if r["check"] == "preflight_findings")
    assert row["status"] == "FAIL" and "below_floor" in row["detail"]


def test_only_day_files_are_days(tmp_path: Path) -> None:
    """The export-status record is not an edition, even when it shares the folder."""
    (tmp_path / "day-2026-11-28.json").write_text('{"name": "d", "items": []}')
    (tmp_path / "export-status.json").write_text("{}")
    assert corpus_days(tmp_path, None) == ["day-2026-11-28"]


def test_a_day_may_be_named_the_way_a_person_types_it(tmp_path: Path) -> None:
    """`--days 2026-11-30` was refused while every other tool takes that spelling.

    The file is `day-2026-11-30.json`; a person types the date, and `page_png.py`'s docstring
    promises bare dates are fine. Three lanes lost a cycle to a named interface that could not
    succeed as named, so both spellings resolve and a miss names what is here.
    """
    (tmp_path / "day-2026-11-30.json").write_text('{"name": "d", "items": []}')
    (tmp_path / "day-live-2026-11-16.json").write_text('{"name": "d", "items": []}')
    assert corpus_days(tmp_path, ["2026-11-30"]) == ["day-2026-11-30"]
    assert corpus_days(tmp_path, ["day-2026-11-30"]) == ["day-2026-11-30"]
    assert corpus_days(tmp_path, ["live-2026-11-16"]) == ["day-live-2026-11-16"]
    assert corpus_days(tmp_path, ["2026-11-30", "live-2026-11-16"]) == [
        "day-live-2026-11-16",
        "day-2026-11-30",
    ]
    with pytest.raises(FileNotFoundError) as found:
        corpus_days(tmp_path, ["2026-10-01"])
    assert "2026-10-01" in str(found.value) and "e.g." in str(found.value)


def test_shooter_decodes_every_image_before_the_screenshot() -> None:
    """A loaded image can still paint white; decode is the gate, not `complete`."""
    source = (SCRIPTS / "shoot.mjs").read_text()
    decode = source.index("image.decode")
    shot = source.index(".screenshot(")
    assert 0 < decode < shot


def test_a_news_text_block_may_not_end_inside_a_word() -> None:
    """A clipped deck ends on a word plus the style's ellipsis, never mid-word."""
    document = plan_document()
    document["pages"][3]["primitives"].append(
        {
            "type": "text",
            "role": "body",
            "tone": "ink",
            "group_id": "rundown:desk:news:story-1",
            "lines": [{"text": "changed her career and her"}, {"text": "li"}],
        }
    )
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["cut_ends_on_word"]["status"] == "FAIL"
    document["pages"][3]["primitives"][-1]["lines"][-1]["text"] = "li…"
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["cut_ends_on_word"]["status"] == "PASS"


def test_a_story_printed_twice_on_body_pages_is_an_error() -> None:
    """A preview grid and a desk row may not both print the same story."""
    document = plan_document()
    for group in ("preview:news", "rundown:desk:news:story-1"):
        document["pages"][3]["primitives"].append(
            {
                "type": "text",
                "role": "title",
                "tone": "ink",
                "size_px": 20.0,
                "item_id": "story-1",
                "group_id": group,
                "lines": [{"text": "One story", "width_px": 80}],
            }
        )
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["story_once"]["status"] == "FAIL"
    document["pages"][3]["primitives"].pop()
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["story_once"]["status"] == "PASS"


def _pages_that_print_a_main(document: dict) -> dict:
    """A paper whose first reading page sets a real body down the whole page."""
    document["frame_id"] = "a4"
    page = document["pages"][2]
    page["primitives"] = [
        {
            "type": "text",
            "role": "body",
            "tone": "ink",
            "item_id": "story-1",
            "group_id": "body:0",
            "size_px": 18.0,
            "y_px": 107,
            "h_px": 740,
            "lines": [{"text": "The story opens where a story starts", "width_px": 280}],
        }
    ]
    document["printed_bodies"] = {
        "story-1": {
            "item_id": "story-1",
            "end_block": 2,
            "body_words": 640,
            "printed_words": 660,
            "printed_minutes": 2.75,
            "cut": {
                "body_words": 700,
                "blocks": [
                    {"kind": "heading", "words": 8, "text": "The story's subhead"},
                    {"kind": "paragraph", "words": 320, "text": "A"},
                    {"kind": "paragraph", "words": 320, "text": "B"},
                ],
            },
        }
    }
    return document


def test_a_paper_that_prints_no_body_fails_main_depth() -> None:
    """A main-depth PASS with no record is a lie: the row must name the absence."""
    rows = {row["check"]: row for row in check_rows(plan_document())}
    assert rows["main_depth"]["status"] == "FAIL"
    assert "no printed body record" in rows["main_depth"]["detail"]


def test_a_paper_that_prints_no_main_fails_main_fill() -> None:
    """No body on any page means no main's last page to measure."""
    rows = {row["check"]: row for row in check_rows(plan_document())}
    assert rows["main_fill"]["status"] == "FAIL"
    assert "no main printed" in rows["main_fill"]["detail"]


def test_a_printed_body_that_reaches_its_cut_passes_main_depth() -> None:
    """The honest pass: the record's words reach the chosen cut's words."""
    rows = {row["check"]: row for row in check_rows(_pages_that_print_a_main(plan_document()))}
    assert rows["main_depth"]["status"] == "PASS"
    assert rows["main_fill"]["status"] == "PASS"


def test_a_printed_body_short_of_its_cut_fails_main_depth() -> None:
    """Half a cut printed is still a fail, with the item and both numbers named."""
    document = _pages_that_print_a_main(plan_document())
    document["printed_bodies"]["story-1"]["body_words"] = 120
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["main_depth"]["status"] == "FAIL"
    assert "story-1" in rows["main_depth"]["detail"]
    assert "120/640 words" in rows["main_depth"]["detail"]


def test_printed_minutes_is_read_as_the_number_the_bundle_states() -> None:
    """A record's printed minutes are a number, never a ledger record."""
    document = _pages_that_print_a_main(plan_document())
    document["ledger"] = {"numbers": {"edition.read": {"value": 2.75}}}
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["minutes_truth"]["status"] == "PASS"


def test_a_hollow_page_fails_the_dead_area_check() -> None:
    """Only the paper's last page may leave more than a quarter of its body empty."""
    document = plan_document()
    document["frame_id"] = "a4"
    document["pages"] = [document["pages"][2], document["pages"][-1]]
    document["pages"][0]["primitives"] = [
        {
            "type": "text",
            "role": "body",
            "tone": "ink",
            "size_px": 15.0,
            "y_px": 74,
            "h_px": 40,
            "lines": [{"text": "One line", "width_px": 60}],
        }
    ]
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["dead_area"]["status"] == "FAIL"
    document["pages"][0]["primitives"][0]["h_px"] = 850
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["dead_area"]["status"] == "PASS"


def _main_last_page(**extra: Any) -> dict:
    """A paper whose main ends on one page of its own ink, with an optional stranger."""
    document = _pages_that_print_a_main(plan_document())
    page = document["pages"][2]
    page["primitives"][0]["h_px"] = 906
    if extra.get("stranger"):
        page["primitives"].append(
            {
                "type": "text",
                "role": "body",
                "tone": "ink",
                "item_id": "deal-9",
                "group_id": "body:0",
                "size_px": 15.0,
                "y_px": 900,
                "h_px": 40,
                "lines": [{"text": "Two Cyber Monday deals under $100", "width_px": 280}],
            }
        )
    if extra.get("pull"):
        page["primitives"].append(
            {
                "type": "text",
                "role": "quote",
                "tone": "ink",
                "item_id": "story-1",
                "group_id": "pull:1",
                "size_px": 34.0,
                "y_px": 860,
                "h_px": 120,
                "lines": [{"text": "A sentence that stands alone", "width_px": 280}],
            }
        )
    if extra.get("short"):
        page["primitives"][0]["h_px"] = 400
    return document


def test_a_main_last_page_under_the_floor_names_its_own_ink() -> None:
    """PREDICATE main_fill: the article's own ink reaches 80% of the working area."""
    rows = {row["check"]: row for row in check_rows(_main_last_page(short=True))}
    assert rows["main_fill"]["status"] == "FAIL"
    assert "own ink" in rows["main_fill"]["detail"]


def test_a_main_last_page_filled_by_another_item_is_refused() -> None:
    """The owner, 30 Nov 2026: an unrelated item from the same outlet never fills it."""
    rows = {row["check"]: row for row in check_rows(_main_last_page(stranger=True))}
    assert rows["main_fill"]["status"] == "FAIL"
    assert "filled by another item" in rows["main_fill"]["detail"]


def test_a_main_last_page_whose_pull_quote_reaches_the_floor_passes() -> None:
    """The article's own pull quote is ink the page earned (owner's fill order, first step)."""
    rows = {row["check"]: row for row in check_rows(_main_last_page(pull=True))}
    assert rows["main_fill"]["status"] == "PASS"


def test_a_paragraphs_last_line_alone_on_a_page_is_a_widow() -> None:
    """PREDICATE main_widow: a block's last line on a page with none of its other lines."""
    document = _main_last_page()
    page = document["pages"][2]
    page["primitives"].append(
        {
            "type": "text",
            "role": "body",
            "tone": "ink",
            "item_id": "story-1",
            "group_id": "body:1",
            "block_index": 1,
            "line_index": 4,
            "size_px": 18.0,
            "y_px": 700,
            "h_px": 24,
            "lines": [{"text": "one line", "width_px": 280}],
        }
    )
    earlier = document["pages"][1]
    earlier["primitives"] = [
        {
            "type": "text",
            "role": "body",
            "tone": "ink",
            "item_id": "story-1",
            "group_id": "body:1",
            "block_index": 1,
            "line_index": line,
            "size_px": 18.0,
            "y_px": 107 + 24 * line,
            "h_px": 24,
            "lines": [{"text": f"line {line}", "width_px": 280}],
        }
        for line in range(4)
    ]
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["main_widow"]["status"] == "FAIL"
    assert "block 1 line 4 of 5" in rows["main_widow"]["detail"]


def test_a_merged_run_of_lines_is_not_a_widow() -> None:
    """The row counts the lines the runs carry, not `line_index + 1` (measured 1 December).

    The columns merge a run of a paragraph's lines into one primitive that states its first
    line in `line_index` and its lines in `lines`, so a page that carries three of a block's
    six lines read as "line 3 of 4" — a widow the paper does not print. The control is the
    same shape with a genuine one-line run: that one is still a widow.
    """
    document = _main_last_page()
    earlier, page = document["pages"][1], document["pages"][2]
    earlier["primitives"] = [_run(1, first_line=0, lines=3)]
    page["primitives"].append(_run(1, first_line=3, lines=3))
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["main_widow"]["status"] == "PASS", rows["main_widow"]["detail"]

    page["primitives"][-1] = _run(1, first_line=3, lines=1)
    rows = {row["check"]: row for row in check_rows(document)}
    assert rows["main_widow"]["status"] == "FAIL", "a real one-line run is still a widow"


def _run(block: int, *, first_line: int, lines: int) -> dict:
    """One body primitive for a run of `lines` lines of one block."""
    return {
        "type": "text",
        "role": "body",
        "tone": "ink",
        "item_id": "story-1",
        "group_id": f"body:{block}",
        "block_index": block,
        "line_index": first_line,
        "size_px": 18.0,
        "y_px": 107 + 24 * first_line,
        "h_px": 24 * lines,
        "lines": [{"text": f"line {n}", "width_px": 280} for n in range(lines)],
    }


def test_a_corpus_with_no_day_files_fails_loudly(tmp_path: Path) -> None:
    """`warm` exited 0 having fetched nothing when the folder held no days (G41).

    A silent success is the bug: the folder is named in the error, with the folder the real
    nights live in, so the next person does not debug an empty cache.
    """
    (tmp_path / "export-status.json").write_text("{}")
    with pytest.raises(FileNotFoundError) as found:
        corpus_days(tmp_path, None)
    assert str(tmp_path) in str(found.value)
    assert "measured" in str(found.value)


def test_the_warm_default_reads_the_corpus_the_real_nights_live_in() -> None:
    """`make reel REEL_MODE=warm` names no flag, so its own default must be the measured corpus (G41)."""
    assert corpus_of(parser().parse_args(["warm"])) == DEFAULT_MEASURED.resolve()
    assert corpus_of(parser().parse_args(["run"])) == DEFAULT_CORPUS.resolve()
    stated = corpus_of(parser().parse_args(["warm", "--corpus", "somewhere-else"]))
    assert stated == Path("somewhere-else").resolve()
