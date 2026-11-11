"""The page's own findings: furniture, the overflow verdict, continuations, picture boxes.

One family: what the **drawn page** says about its box. `report.py` reconciles a plan against a
rendered surface and owns the artifact; the families that do the reconciling live beside it, so a
rule about a page's furniture is read in one file and a rule about a cue in another (`TASK-DK0258`).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from app.composition.intent import furniture
from app.composition.intent.boxes import PICTURE_BOX_TOLERANCE_PX
from app.composition.intent.ledger import part_index
from app.composition.intent.report_dom import page_costs_from_dom
from app.composition.intent.terms import Finding

FURNITURE_TOLERANCE_PX: Final[float] = 4.0


def furniture_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """The page's furniture reserve against what the page actually prints.

    The reserve is authored (`geometry.furniture_front`/`furniture_reading`) and it is part of
    the page box, so it is *not* fed from a render: a witness may not write the plan, or the
    next render is judged against a plan derived from itself. The render checks it instead. A
    mismatch names the role, both numbers and the delta, and it is the reader's problem when
    the reserve is short: the page prints taller than its paper.
    """
    geometry = plan.get("geometry") or {}
    declared = geometry.get("furniture") or {
        "front": geometry.get("furniture_front"),
        "reading": geometry.get("furniture_reading"),
    }
    measured = page_costs_from_dom(drawn)["furniture"]
    findings: list[Finding] = []
    for role, value in measured.items():
        want = declared.get(role)
        if want is None:
            continue
        delta = round(float(value) - float(want), 1)
        if abs(delta) <= FURNITURE_TOLERANCE_PX:
            continue
        if delta <= 0:
            # The reserve is longer than this snapshot's words. That is the design cost of one
            # authored number covering the tallest front, not a defect: the page prints less
            # than it could, never more than it may.
            findings.append(
                Finding(
                    "page.furniture-reserve-long",
                    {
                        "code": "page.furniture-reserve-long",
                        "role": role,
                        "declared_px": round(float(want), 1),
                        "measured_px": round(float(value), 1),
                        "delta_px": delta,
                    },
                )
            )
            continue
        findings.append(
            Finding(
                "page.furniture-mismatch",
                {
                    "code": "page.furniture-mismatch",
                    "role": role,
                    "declared_px": round(float(want), 1),
                    "measured_px": round(float(value), 1),
                    "delta_px": delta,
                    "why": "the reserve is short: this page prints taller than its box",
                },
            )
        )
    return findings


def diagnose_overflow(
    plan_page: Mapping[str, Any], drawn_page: Mapping[str, Any], page_box: Any
) -> tuple[str, dict[str, Any]]:
    """Why this page is taller than its box, from the evidence on the page.

    Three causes the evidence can support, and one it often cannot:

    * `block-taller-than-box` — a block on the page is taller than the content box;
    * `device-furniture` — a repeat or a stat renders on the page, which the capacity
      reserved by position rather than by content;
    * `margin-error` — the page fits by its planned use but renders over: the page margins
      or the folio are wrong;
    * `unknown` — none of the above is shown. Saying "unknown" is the honest answer; the
      plan must not blame a device that is not there.
    """
    boxes = [
        row
        for region in plan_page.get("regions", ())
        for row in region.get("blocks", {}).get("body", ())
    ]
    devices = [
        region.get("role")
        for region in plan_page.get("regions", ())
        if region.get("role") == "stat"
    ]
    if any(region.get("pull_quote") for region in plan_page.get("regions", ())):
        devices.append("pull_quote")

    height = drawn_page.get("height")
    over = (height - page_box.page_h) if height is not None else None
    capacity = furniture.capacity_for(page_box, str(plan_page.get("role") or "reading"))
    evidence: dict[str, Any] = {
        "page": plan_page.get("number"),
        "height_px": height,
        "page_h": round(page_box.page_h, 1),
        "capacity": round(capacity, 1),
        "planned_used_px": plan_page.get("used_px"),
        "devices": devices,
        "over_px": round(over, 1) if over is not None else None,
        "tallest_block_px": max(
            [row.get("height") or 0 for row in drawn_page.get("blocks", ())]
            + [row.get("height_px") or 0 for row in boxes]
            + [0]
        ),
    }

    if evidence["tallest_block_px"] > page_box.content_h:
        return "block-taller-than-box", evidence
    if devices:
        return "device-furniture", evidence
    planned = plan_page.get("used_px") or 0
    if (
        evidence["height_px"] is not None
        and planned
        and evidence["height_px"] > page_box.page_h
        and planned <= capacity + 0.5
        and evidence["tallest_block_px"] < page_box.content_h
    ):
        # The page was filled within its capacity but renders over: the box arithmetic
        # (margins, head, folio) is wrong, not the content.
        return "margin-error", evidence
    return "unknown", evidence


#: Findings that record a decision, not a way the artifact failed. Everything else blocks:
#: a code that is not listed here fails the build, so a new check cannot be added quietly
#: and then ignored. This is the difference between "the page chose to defer a picture" and
#: "the page is 380px taller than its box".
CONTINUED_MIN_LINES: Final[int] = 2


def continuation_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """A paragraph on two pages: was it recorded, and can each half be read on its own?

    A paragraph is one block. It may print on two pages only as a **recorded** continuation
    (`pagination.paragraph.continued`), only with at least two lines on each side, and only with
    no drop cap and no first-line indent on the second half: it is the same paragraph continuing,
    not a new one starting.

    Three facts, three sources. The record is the paginator's, through the plan's piece rows. The
    lines and the indent are read from the drawn page, because "two lines" is a fact about the
    render. And the pages are compared, so a piece that prints where the plan did not put it — or
    a plan piece that never printed — is named instead of passing.
    """
    findings: list[Finding] = []

    def rows_of(page: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        drawn_rows = [
            row
            for region in page.get("regions") or ()
            for row in region.get("blocks", {}).get("body") or ()
        ]
        return drawn_rows + list(page.get("blocks") or ())

    plan_pages = plan.get("pages") or ()

    def number_of(index: int) -> int:
        """The page's number as the plan states it; the drawn page's order is the plan's order."""
        if index < len(plan_pages) and plan_pages[index].get("number"):
            return int(plan_pages[index]["number"])
        return index + 1

    declared: dict[tuple[int, int], int] = {}
    for index, page in enumerate(plan_pages):
        for row in rows_of(page):
            part = part_index(row)
            if part is not None and row.get("block") is not None:
                declared[(int(row["block"]), number_of(index))] = part

    pieces: dict[int, dict[int, Mapping[str, Any]]] = {}
    for index, page in enumerate(drawn.get("pages") or ()):
        number = number_of(index)
        for row in page.get("blocks") or ():
            part = part_index(row)
            if part is None or row.get("block") is None:
                continue
            block = int(row["block"])
            if (block, number) not in declared:
                findings.append(
                    Finding(
                        "page.continuation-unrecorded",
                        {
                            "block": block,
                            "page": number,
                            "piece": part,
                            "why": "a piece of a paragraph printed on a page the plan did not "
                            "put it on, and no record names it there",
                        },
                    )
                )
                continue
            # A block printed twice on one page is the ledger's duplicate, not a continuation:
            # joining two such rows here would hide it, so only the first is kept.
            pieces.setdefault(block, {}).setdefault(number, row)
    for (block, number), part in sorted(declared.items()):
        if number not in pieces.get(block, {}):
            findings.append(
                Finding(
                    "page.continuation-missing",
                    {"block": block, "page": number, "piece": part},
                )
            )
    for block, printed in sorted(pieces.items()):
        numbers = sorted(printed)
        if len(numbers) != 2:
            continue
        first_page, second_page = numbers
        first, second = printed[first_page], printed[second_page]
        if second_page - first_page != 1 or part_index(second) != 2:
            findings.append(
                Finding(
                    "page.continuation-gap",
                    {
                        "block": block,
                        "from_page": first_page,
                        "to_page": second_page,
                        "why": "a continued paragraph prints on the page it leaves and the next "
                        "one, in order, with nothing between them",
                    },
                )
            )
            continue
        for where, page_number, row in (
            ("before", first_page, first),
            ("after", second_page, second),
        ):
            lines = row.get("lines")
            if lines is not None and int(lines) < CONTINUED_MIN_LINES:
                findings.append(
                    Finding(
                        "page.continuation-too-short",
                        {
                            "block": block,
                            "page": page_number,
                            "side": where,
                            "lines": int(lines),
                            "floor": CONTINUED_MIN_LINES,
                            "why": "a split that strands one line is a widow, not a page break",
                        },
                    )
                )
        # The second half continues the paragraph: it opens flush, and it carries no cap.
        indent = second.get("indent_px")
        if indent and float(indent) > 0.5:
            findings.append(
                Finding(
                    "page.continuation-indented",
                    {"block": block, "page": second_page, "indent_px": float(indent)},
                )
            )
        if second.get("starts_paragraph"):
            findings.append(
                Finding("page.continuation-capped", {"block": block, "page": second_page})
            )
    return findings


def picture_box_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """A picture's drawn box against the box the plan declared.

    This is the check that would have caught the plate on the first day: the plan said 90px
    and the browser drew 416px, and nothing compared them. The plan declares a box; the
    browser reports the box it drew; a difference of more than two pixels is a finding that
    names the page and both numbers.
    """
    declared: dict[tuple[int, int], Mapping[str, Any]] = {
        (int(page.get("number") or 0), int(row["block"])): row
        for page in plan.get("pages") or ()
        for region in page.get("regions") or ()
        for row in region.get("blocks", {}).get("body") or ()
        if row.get("kind") == "image"
    }
    findings: list[Finding] = []
    for index, page in enumerate(drawn.get("pages") or ()):
        for row in page.get("blocks") or ():
            if row.get("kind") != "image":
                continue
            box = declared.get((index + 1, int(row.get("block") or -1)))
            if box is None:
                continue
            height = row.get("height")
            width = row.get("width")
            height_off = (
                abs(float(height) - float(box["height_px"]))
                if (height is not None and box.get("height_px") is not None)
                else 0.0
            )
            width_off = (
                abs(float(width) - float(box["width_px"]))
                if (width is not None and box.get("width_px") is not None)
                else 0.0
            )
            if height_off <= PICTURE_BOX_TOLERANCE_PX and width_off <= PICTURE_BOX_TOLERANCE_PX:
                continue
            findings.append(
                Finding(
                    "pagination.picture-box-mismatch",
                    {
                        "page": index + 1,
                        "block": row.get("block"),
                        "declared_px": box.get("height_px"),
                        "rendered_px": height,
                        "declared_w_px": box.get("width_px"),
                        "rendered_w_px": width,
                    },
                )
            )
    return findings
