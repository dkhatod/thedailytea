"""Where a page sits on the shooter's sheet, and how many quotations it sets large.

Two facts an art lane kept rebuilding by hand (14 December 2026): the crop arithmetic, and the
per-page count of display quotes. Both are read from the reel's own files — the shoot manifest
states the grid and the pixel size, the plan states the primitives — so this module learns no
style, no day and no rule of its own.

The real sheet is not in every worktree (`harness-local/` is included selectively), so the test
of the real material skips when it is absent rather than passing on nothing.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

EDITION_REEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITION_REEL))

import pages  # noqa: E402

#: The 14 December sheet: three 794 px pages, a 24 px gap, 49 px of viewport chrome either side.
GRID = {"columns": 3, "width": 794, "gap": 24}
SHEET = (2528, 16082)
PAGES = 41


def manifest(
    tmp_path: Path, *, grid: dict | None = None, pixel_size: tuple[int, int] = SHEET
) -> Path:
    """A reel directory holding one day's manifest, as the shooter writes it."""
    reel = tmp_path / "reel"
    reel.mkdir()
    (reel / "shoot-manifest.json").write_text(
        json.dumps(
            [
                {
                    "day": "day-1",
                    "frame": "a4",
                    "pages": PAGES,
                    "grid": grid or GRID,
                    "pixel_size": list(pixel_size),
                }
            ]
        )
    )
    return reel


def text_primitive(*, kind: str | None, block: int | None, item: str, group: str) -> dict:
    return {
        "type": "text",
        "kind": kind,
        "block_index": block,
        "item_id": item,
        "group_id": group,
        "lines": [{"text": "words", "width_px": 10, "indent_px": 0}],
    }


def rule_primitive(*, item: str, group: str, block: int | None) -> dict:
    return {"type": "rule", "block_index": block, "item_id": item, "group_id": group}


def display_quote(block: int, *, item: str = "i1") -> list[dict]:
    group = f"body:{block}"
    return [
        rule_primitive(item=item, group=group, block=block),
        text_primitive(kind="quote", block=block, item=item, group=group),
    ]


def inline_quote(block: int, *, item: str = "i1") -> dict:
    return text_primitive(kind="quote", block=block, item=item, group=f"body:{block}")


# --- R9: the crop -------------------------------------------------------------------------


def test_a_page_is_its_column_and_row_on_the_sheet(tmp_path: Path) -> None:
    reel = manifest(tmp_path)
    assert pages.page_crop_for(reel, "day-1", "a4", 26, height_px=1123) == (867, 9200, 794, 1123)
    assert pages.page_crop_for(reel, "day-1", "a4", 1, height_px=1123) == (49, 24, 794, 1123)
    assert pages.page_crop_for(reel, "day-1", "a4", 3, height_px=1123) == (1685, 24, 794, 1123)


def test_the_frame_height_is_the_style_s_own(tmp_path: Path) -> None:
    """The manifest does not state a page's height; the style's frame does."""
    assert pages.frame_height("a4") == 1123


def test_a_day_the_manifest_does_not_hold_is_refused_by_name(tmp_path: Path) -> None:
    reel = manifest(tmp_path)
    with pytest.raises(KeyError, match="day-2"):
        pages.page_crop_for(reel, "day-2", "a4", 1, height_px=1123)


# --- R10: the display-quote count ---------------------------------------------------------


def test_a_display_quote_is_a_quotation_under_a_rule() -> None:
    page = {"n": 26, "primitives": [*display_quote(13), *display_quote(14), inline_quote(15)]}
    assert pages.display_quotes(page) == {"i1": 2}, "the inline quotation is not the page's voice"


def test_a_sheet_composed_before_the_kind_was_stamped_still_counts() -> None:
    """The stored 14 December sheet states no `kind` on a box's text: the rule is the mark."""
    older = {
        "n": 26,
        "primitives": [
            rule_primitive(item="i1", group="body:13", block=13),
            {**text_primitive(kind=None, block=None, item="i1", group="body:13")},
        ],
    }
    assert pages.display_quotes(older) == {"i1": 1}


def test_two_stories_are_counted_apart() -> None:
    page = {"n": 4, "primitives": [*display_quote(1), *display_quote(2, item="i2")]}
    assert pages.display_quotes(page) == {"i1": 1, "i2": 1}


def test_a_page_with_no_quotation_counts_nothing() -> None:
    assert pages.display_quotes({"n": 2, "primitives": []}) == {}


def test_the_counts_are_per_page_and_per_item_in_reading_order() -> None:
    plan = {
        "pages": [
            {"n": 24, "primitives": [*display_quote(4), *display_quote(5), *display_quote(6)]},
            {"n": 26, "primitives": [*display_quote(13), *display_quote(14), inline_quote(15)]},
        ]
    }
    assert pages.quote_counts(plan) == [(24, "i1", 3), (26, "i1", 2)]
    assert pages.quotes_by_item(plan) == {"i1": 5}


def test_the_slack_totals_are_the_sheet_s_own_numbers() -> None:
    plan = {
        "pages": [{"n": 1, "slack_px": 637}, {"n": 2, "slack_px": 208}, {"n": 3, "slack_px": 3}]
    }
    assert pages.slack_total(plan) == (848, 637, 2), "total, worst, and pages over 200 px"


def test_a_page_the_plan_does_not_set_says_so(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--page 999` on a plan that sets 24 and 26 is a miss, and a miss is a sentence.

    Measured on 14 December 2026: the tool printed the edition-wide counts and the slack line
    and *nothing* about page 999, so a page with no quotation and a page number that was never
    set read the same. Green-and-empty is the class that cost three commands with `shortp.py`.
    """
    plan = {"pages": [{"n": 24, "primitives": [*display_quote(4)]}, {"n": 26, "primitives": []}]}
    monkeypatch.setattr(pages, "plan_of", lambda *a, **k: plan)

    code = pages.main(["--day", "day-1", "--page", "999"])

    out = capsys.readouterr().out
    assert "found nothing (searched page 999 of day-1, frame a4, at " in out, out
    assert code == 0, "a miss is an answer, not a failure: the exit code stays 0"


# --- the real material, when this worktree has it -----------------------------------------


ROOT = EDITION_REEL.parents[1]  # repo root, never a home path: `make verify-docs` runs scrub
REEL = ROOT / "harness-local" / "evidence" / "edition-reel" / "latest"


@pytest.mark.skipif(not (REEL / "day-2026-12-01-a4.json").exists(), reason="the reel is not here")
def test_the_real_sheet_s_quotes_and_slack_before_the_cap() -> None:
    plan = pages.plan_of(REEL, "day-2026-12-01", "a4")
    counts = pages.quotes_by_item(plan)
    assert counts["ae884000-6cfc-4bee-a85a-946d00522478"] == 11, (
        "the article that started this lane prints eleven of its own quotations large"
    )
    assert pages.display_quotes(next(p for p in plan["pages"] if p["n"] == 26)) == {
        "ae884000-6cfc-4bee-a85a-946d00522478": 2
    }
    assert pages.slack_total(plan) == (2668, 637, 5)
