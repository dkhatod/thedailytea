"""The page-end funnel, read from a stored plan: one line per page, and no number that moved.

Two lanes independently wrapped `fill_last_page` to answer "why did this page end here", and both
had to discover the same trap by hand: the page a ladder row names is not always the page the ink
landed on. On 1 Dec a4 one desk owned three holes and the ladder wrote rows at pages 14, 21 and 28
while the band printed on 28 alone — so a number read out of a trace and matched to a plan can be
seven pages wrong, and a row matched by owner alone conflates three pages.

The falsifiers below are aimed at the failure that looks like success: a line that merges two
pages' numbers (the brief's own example line mixed p21's `air_share` with p14's `slack_px`), an
offset silently assumed to be zero, a `0` where the plan carried nothing, and a page the ladder
never named printed as if it had been measured. The fixture is a real `PagePlan` dumped to JSON,
the same shape `compose_days.write_bundle` writes, with `slack_px` set to the air measure so the
two owners agree where they should.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "edition_reel"))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))

import page_end  # noqa: E402  # pyrefly: ignore[missing-import]
import plan_reader  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.page_plan import (  # noqa: E402
    EndMark,
    Page,
    PagePlan,
    Palette,
    Primitive,
    Provenance,
)

PALETTE = Palette(
    stock="#f2eee4", accent="#87420a", paper="#f7f4ec", ink="#1b221f", chalk="#f4f1e8",
    soft="#8a867c",
)  # fmt: skip

NEWS = "desk:news"


def box(y: int, height: int = 100, **extra: Any) -> Primitive:
    """A drawn box: any primitive's box is ink, and a rule needs no lines to be one."""
    return Primitive(type="rule", x_px=40, y_px=y, w_px=300, h_px=height, role="rule", **extra)


def line(item: str, y: int, *, group: str = "body:0", mark: bool = False) -> Primitive:
    """One printed line of a story in a flow family, optionally closed on its end mark.

    A rule is a box like any other and carries the item and family a run is read from; the text
    contract (a cut, a metrics id, the glyph widths) says nothing the funnel reads.
    """
    return box(
        y,
        54,
        item_id=item,
        group_id=group,
        end_mark=EndMark(size_px=11.0) if mark else None,
    )


def band(owner: str = NEWS, y: int = 700) -> Primitive:
    """The 'From More' band a hole printed: its cells ride one group named for the owner."""
    return box(y, 40, group_id=f"preview:band:{owner}")


def row(code: str, page: int, item: str = NEWS, **params: Any) -> dict[str, Any]:
    """One decision row, as the composer writes it: `{kind, code, params}`, never prose."""
    return {
        "kind": "editor" if "band" in code else "layout",
        "code": code,
        "params": {"item": item, "page": page, **params},
    }


def plan_json(
    *,
    pages: list[Page],
    findings: list[dict[str, Any]] | None = None,
    frame: str = "a4",
) -> dict[str, Any]:
    """The plan as `write_bundle` stores it, with each page's `slack_px` set to the air measure.

    Two owners state a page's foot — the fill's `Page.slack_px` and `geometry.measured_slack`
    behind `plan_reader.air` — and the report prints both when they disagree. A fixture that let
    them drift would spawn that line on every page and hide the real disagreement it exists for.
    """
    plan = PagePlan(
        schema_version="12",
        edition_id="day-2026-12-01",
        frame_id=frame,
        provenance=Provenance(
            engine="curated",
            engine_version="1",
            style_name="magazine",
            style_version="1",
            contract_versions={"page_plan": "12"},
        ),
        palette=PALETTE,
        pages=pages,
        badness=12.5,
        findings=[] if findings is None else findings,
    )
    stored = plan.model_dump(mode="json")
    if findings is None:
        stored.pop("findings")
    spaces, _why = plan_reader.air(stored)
    for page in stored["pages"]:
        space = spaces.get(int(page["n"]))
        page["slack_px"] = 0 if space is None else space.foot_px
    return stored


def written(tmp_path: Path, plan: dict[str, Any], name: str = "day-2026-12-01-a4.json") -> Path:
    """The plan on disk, which is the only input the reader may have."""
    path = tmp_path / name
    path.write_text(json.dumps(plan))
    return path


def bundle(plan: dict[str, Any], *, desks: bool = True) -> dict[str, Any]:
    """A station bundle: the plan with the editorial plan beside it, as `write_bundle` writes it."""
    document: dict[str, Any] = {
        "kind": "real",
        "date": "2026-12-01",
        "edition_id": "day-2026-12-01",
        "frames": [{"frame": {"frame_id": plan.get("frame_id")}, "plan": plan}],
    }
    if desks:
        document["editorial"] = {
            "desks": [
                {
                    "desk_id": "news",
                    "name": "News",
                    "format": "briefing",
                    "item_ids": ["printed", "spare", "spare-two"],
                    "usual_minutes": 5,
                    "given_minutes": 5.0,
                    "reasons": [{"kind": "editor", "code": "desk.printed", "params": {"rows": 1}}],
                }
            ]
        }
    return document


def block(printed: str, page: str) -> str:
    """One page's two lines, as printed: the numbers a test reads belong to one page or none."""
    lines = printed.splitlines()
    start = next(
        (index for index, text in enumerate(lines) if text.split()[:1] == [page]),
        None,
    )
    assert start is not None, f"no line for {page} in {printed!r}"
    whole = [lines[start]]
    if start + 1 < len(lines) and lines[start + 1].startswith(" " * 4):
        whole.append(lines[start + 1])
    return "\n".join(whole)


# ------------------------------------------------- one page's numbers never belong to another


def test_one_line_per_page_keeps_each_page_s_own_numbers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The brief's example line merged two pages of 1 Dec a4: p21's `air_share 0.47` and p14's
    `slack_px 208` stood in one line. Here they are two pages, and neither may carry the other's
    numbers — a reader who sees `0.47` beside `208` again is looking at a bug, not a page."""
    plan = plan_json(
        pages=[
            Page(n=1, role="body", desk="news", slack_px=0, primitives=[box(100), box(400)]),
            Page(n=2, role="body", desk="news", slack_px=0, primitives=[box(100), box(600)]),
        ],
        findings=[
            row("page_end.band_rationed", 1, hole_share=0.47, cause="no_material"),
            row("page_end.designed_air", 1, air_share=0.47, mark="none"),
            row("page_end.band_rationed", 2, hole_share=0.204, cause="edition_rationed"),
        ],
    )
    code = page_end.main(["--plan", str(written(tmp_path, bundle(plan)))])
    printed = capsys.readouterr().out
    second, fourth = block(printed, "p1"), block(printed, "p2")
    assert "0.47" in second, "the stated air belongs to the page its row names"
    assert "0.47" not in fourth
    assert "0.204" in fourth and "0.204" not in second
    assert str(plan["pages"][1]["slack_px"]) in fourth
    assert str(plan["pages"][1]["slack_px"]) not in second.split("\n")[1]
    assert code == 0


def test_a_desk_with_two_holes_names_the_other_page_and_never_conflates_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """On 1 Dec a4 one desk owned holes at pages 14, 21 and 28: `desk:news` names three pages, so
    a row matched by owner alone conflates them. Each line says which other page it is *not*."""
    plan = plan_json(
        pages=[
            Page(n=1, role="body", desk="news", slack_px=0, primitives=[box(100), box(400)]),
            Page(n=2, role="body", desk="news", slack_px=0, primitives=[box(100), box(600)]),
        ],
        findings=[
            row("page_end.band_rationed", 1, hole_share=0.47, cause="stories_taken"),
            row("page_end.band_rationed", 2, hole_share=0.204, cause="edition_rationed"),
        ],
    )
    page_end.main(["--plan", str(written(tmp_path, bundle(plan)))])
    printed = capsys.readouterr().out
    second, fourth = block(printed, "p1"), block(printed, "p2")
    assert "0.47" in second and "0.204" not in second
    assert "0.204" in fourth and "0.47" not in fourth
    assert "same-owner p2" in second, "p1 says which page is the other hole of its desk"
    assert "same-owner p1" in fourth


def test_a_ladder_row_on_another_page_prints_the_distance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The trap itself: a row written at fill time names page 9, and the ink it chose is on p1.
    The report prints the distance with its direction and both numbers, never the number alone."""
    plan = plan_json(
        pages=[
            Page(
                n=1,
                role="body",
                desk="news",
                slack_px=0,
                primitives=[box(100), box(600), band(NEWS, 700)],
            )
        ],
        findings=[row("page_end.band_form", 9, hole_share=0.47, form="briefs", cause="chosen")],
    )
    page_end.main(["--plan", str(written(tmp_path, bundle(plan)))])
    printed = capsys.readouterr().out
    third = block(printed, "p1")
    assert "offset=-8 (p9→p1)" in third, third
    assert "cause=chosen" in third, "the outcome names the form and why it was chosen"


def test_run_ended_names_the_page_that_continues_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`run-ended=yes` on a page a later page carries on would be a lie about the paper: the
    report names the page a reader turns to, from `page_end_hole.continues` (one owner)."""
    plan = plan_json(
        pages=[
            Page(n=1, role="body", desk="news", slack_px=0, primitives=[line("story", 100)]),
            Page(n=2, role="body", desk="news", slack_px=0, primitives=[line("story", 100)]),
            Page(n=3, role="body", desk="news", slack_px=0, primitives=[line("story", 100)]),
        ],
        findings=[],
    )
    page_end.main(["--plan", str(written(tmp_path, bundle(plan)))])
    printed = capsys.readouterr().out
    assert "run-ended=no(next p2)" in block(printed, "p1")
    assert "run-ended=no(next p3)" in block(printed, "p2")
    assert "run-ended=yes" in block(printed, "p3")


# ------------------------------------------------------- the ladder's outcome, and its absences


def test_the_band_that_printed_is_the_outcome_not_a_form_it_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`choose_band` writes one row per form it measured; only one of them printed. The outcome is
    the form that is in the page's ink, so a reader cannot quote a refusal as the decision."""
    plan = plan_json(
        pages=[
            Page(
                n=1,
                role="body",
                desk="news",
                slack_px=0,
                primitives=[box(100), box(600), band(NEWS, 700)],
            )
        ],
        findings=[
            row(
                "page_end.band_form",
                1,
                hole_share=0.529,
                form="spotlight",
                cause="page_has_picture",
            ),
            row("page_end.band_form", 1, hole_share=0.529, form="rows", cause="chosen"),
        ],
    )
    page_end.main(["--plan", str(written(tmp_path, bundle(plan)))])
    third = block(capsys.readouterr().out, "p1")
    assert "band_form(rows,cause=chosen)" in third, third
    assert "spotlight" not in third.split("\n")[1], "a refused form is not this page's decision"


def test_designed_air_carries_the_cause_that_refused_the_band(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The brief's own token, and the one thing it got right: air is a decision, so the page that
    keeps it names the fact that sent the band elsewhere (`no_material`, `stories_taken`)."""
    plan = plan_json(
        pages=[Page(n=1, role="body", desk="news", slack_px=0, primitives=[box(100), box(600)])],
        findings=[
            row("page_end.band_rationed", 1, hole_share=0.47, cause="no_material"),
            row("page_end.designed_air", 1, air_share=0.47, mark="none"),
        ],
    )
    page_end.main(["--plan", str(written(tmp_path, bundle(plan)))])
    third = block(capsys.readouterr().out, "p1")
    assert "designed_air(0.47,cause=no_material)" in third, third
    assert "mark=none" in third


def test_a_page_the_ladder_never_named_is_not_measured_and_is_not_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An empty field reads as "nothing to report"; the truth is that the ladder wrote no row, so
    no share was ever measured here. That is a fact about the plan, and it costs exit 2."""
    plan = plan_json(
        pages=[Page(n=1, role="body", desk="news", slack_px=0, primitives=[box(100), box(600)])],
        findings=[],
    )
    code = page_end.main(["--plan", str(written(tmp_path, bundle(plan)))])
    third = block(capsys.readouterr().out, "p1")
    assert "ladder=NOT MEASURED (" in third
    assert "0.0" not in third, "an unmeasured share is not a share of zero"
    assert code == 2


def test_a_bare_frame_plan_has_no_desks_and_states_that_rather_than_a_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`desk_items - printed` needs the editorial plan, and a bare `<day>-<frame>.json` carries
    none: exact only from the station bundle, `NOT MEASURED` with the reason otherwise."""
    plan = plan_json(
        pages=[
            Page(
                n=1,
                role="body",
                desk="news",
                slack_px=0,
                primitives=[line("printed", 100), box(600)],
            )
        ],
        findings=[row("page_end.band_rationed", 1, hole_share=0.2, cause="hole_too_small")],
    )
    bare = page_end.main(["--plan", str(written(tmp_path, plan))])
    printed = capsys.readouterr().out
    third = block(printed, "p1")
    assert "desk_unprinted=NOT MEASURED (no editorial plan in this file: see `desks`)" in third
    assert "station bundle" in printed, "the reason is stated once, in the header, for the file"
    assert bare == 2

    kept = page_end.main(["--plan", str(written(tmp_path, bundle(plan), name="bundle.json"))])
    measured = block(capsys.readouterr().out, "p1")
    assert "desk_unprinted=2" in measured, measured
    assert kept == 0


def test_a_file_that_is_not_a_plan_is_named_and_costs_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A reader that printed `0 pages` for a directory would be trusted about a plan it never
    read."""
    path = tmp_path / "not-a-plan.json"
    path.write_text("[]")
    code = page_end.main(["--plan", str(path)])
    assert code == 1
    assert "page-end:" in capsys.readouterr().err


def test_the_report_names_the_key_it_read_and_says_a_plan_carries_no_git_sha(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Q3: say which build the bytes came from. A `PagePlan` carries its engine and style versions
    and no git sha — the cache directory's input key is the nearest fact, and the report says so
    instead of letting a reader assume the plan is this tree's."""
    plan = plan_json(
        pages=[Page(n=1, role="body", desk="news", slack_px=0, primitives=[box(100)])],
        findings=[],
    )
    key = "c16fb53b65ca1b296d54b0d49f0e793aec8ac8715ee1f2306cd7c99b632e60bc"
    page_end.main(["--plan", str(written(tmp_path, bundle(plan), name=f"{key}-a4.json"))])
    printed = capsys.readouterr().out
    assert "c16fb53b" in printed, "the compose key the bytes came from is printed"
    assert "no git sha" in printed
    assert "engine curated 1" in printed


def test_a_page_the_plan_does_not_print_is_named_and_not_silently_absent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--pages 99` printing nothing reads as "page 99 is fine", which nobody measured: the reader
    names the pages it could not find and the range the plan does print."""
    plan = plan_json(
        pages=[Page(n=1, role="body", desk="news", slack_px=0, primitives=[box(100)])],
        findings=[],
    )
    code = page_end.main(["--plan", str(written(tmp_path, plan)), "--pages", "99"])
    printed = capsys.readouterr().out
    assert "asked for 99, which this plan does not print (1..1)" in printed
    assert code == 2
