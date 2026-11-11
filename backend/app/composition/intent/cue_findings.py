"""The cue findings: a page that ends mid-story says where it continues, and it must be true.

`cues.py` decides what a page prints at its foot and its head; this module reconciles that against
the drawn page. It is its own file because a cue is a promise across a page break — the one thing a
reader can follow and be wrong about — and because `report.py` had grown past its ceiling carrying
every family of finding in one place (`TASK-DK0258`).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.composition.intent.cue_words import cue_label, folio_label
from app.composition.intent.terms import Finding


def cue_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """A cue prints, it prints the planned words, and it names the page it points at.

    The plan stated `jump_out` on the page while the renderer read `region.jump_out`, which
    nothing wrote: 0 `.jump` elements in every snapshot, and a reader who met a page break with
    no word about where the story went. The plan cannot prove its own page, so the check runs
    on the drawn document: the cue the plan states must be the cue the page prints.

    The third fact is the one a string cannot show: a cue that names a page by a label that page
    does not print sends the reader to look for something that is not there. The phone folio
    printed "1 / 16" while the cue said "continued on S2". So the cue's label is resolved
    against the **destination page's drawn folio** — the incoming cue against the page it came
    from, the outgoing cue against the page it goes to — and a bare number where the folio
    prints a signature is the same defect.
    """
    findings: list[Finding] = []
    pages = drawn.get("pages") or ()
    for index, page in enumerate(plan.get("pages") or ()):
        if index >= len(pages):
            continue
        drawn_page = pages[index]
        number = page.get("number") or index + 1
        for where, planned, printed in (
            ("in", page.get("jump_in"), drawn_page.get("jump_in")),
            ("out", page.get("jump_out"), drawn_page.get("jump")),
        ):
            if not planned:
                continue
            if not printed:
                findings.append(
                    Finding(
                        "page.jump-missing" if where == "out" else "page.jump-in-missing",
                        {"page": number, "cue": str(planned), "where": where},
                    )
                )
                continue
            if str(printed) != str(planned):
                findings.append(
                    Finding(
                        "page.jump-mismatch",
                        {"page": number, "planned": str(planned), "drawn": str(printed)},
                    )
                )
            # The destination is the page the cue sends the reader to: forwards for the outgoing
            # cue, backwards for the incoming one. Its folio is the label the reader will meet.
            destination = index + 1 if where == "out" else index - 1
            if not 0 <= destination < len(pages):
                findings.append(
                    Finding(
                        "page.cue-destination-missing",
                        {"page": number, "where": where, "cue": str(planned)},
                    )
                )
                continue
            destination_folio = pages[destination].get("folio")
            label = folio_label(destination_folio)
            if label is None:
                findings.append(
                    Finding(
                        "page.cue-destination-unmeasured",
                        {
                            "page": number,
                            "where": where,
                            "cue": str(planned),
                            "destination": destination + 1,
                            "why": "the destination page prints no folio, so the cue's label "
                            "cannot be resolved against it",
                        },
                    )
                )
                continue
            if cue_label(str(printed)) != label:
                findings.append(
                    Finding(
                        "page.cue-destination-mismatch",
                        {
                            "page": number,
                            "where": where,
                            "cue": str(printed),
                            "label": cue_label(str(printed)),
                            "destination": destination + 1,
                            "destination_folio": str(destination_folio),
                            "why": "the cue names a page by a label that page does not print",
                        },
                    )
                )
            if drawn_page.get("cues") is None:
                # A drawn page that names a cue and no box is not evidence of where it printed.
                # Saying so is the difference between "not checked" and "passes".
                findings.append(
                    Finding(
                        "page.cue-unmeasured",
                        {
                            "page": number,
                            "where": where,
                            "cue": str(planned),
                            "why": "the drawn page reports no cue box, so its position is not "
                            "evidence that the cue prints at the head of the page",
                        },
                    )
                )
                continue
            misplaced = _cue_misplaced(number, where, str(planned), drawn_page.get("cues") or {})
            if misplaced is not None:
                findings.append(misplaced)
    findings.extend(_cue_target_findings(plan, drawn))
    return findings


def _cue_target_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """An out-cue's destination is a block that prints on the page it names (Q19).

    The plan resolves the cue from the block that continues on the next page, and the drawing
    states that block (`data-jump-block`). Comparing the two is what makes the cue's *target*
    checkable rather than inferred from its wording: `long-read` A4 page 6 finishes one story and
    starts another that goes on, and only the block says which of the two the cue is about. A
    drawing that states no block is not evidence either way, and says so rather than passing.
    """
    findings: list[Finding] = []
    pages = drawn.get("pages") or ()
    for index, page in enumerate(plan.get("pages") or ()):
        planned_block = page.get("jump_out_block")
        if not page.get("jump_out") or planned_block is None or index >= len(pages):
            continue
        number = page.get("number") or index + 1
        cue = (pages[index].get("cues") or {}).get("out") or {}
        stated = cue.get("block")
        if stated is None:
            findings.append(
                Finding(
                    "page.cue-target-unstated",
                    {
                        "page": number,
                        "cue": str(page.get("jump_out")),
                        "block": int(planned_block),
                        "why": "the drawn cue does not say which block continues, so its target "
                        "cannot be checked against the block that prints on the next page",
                    },
                )
            )
            continue
        if int(stated) != int(planned_block):
            findings.append(
                Finding(
                    "page.cue-target-mismatch",
                    {
                        "page": number,
                        "cue": str(page.get("jump_out")),
                        "planned_block": int(planned_block),
                        "drawn_block": int(stated),
                    },
                )
            )
            continue
        if index + 1 >= len(pages):
            continue
        printed = {row.get("block") for row in pages[index + 1].get("blocks") or ()}
        if int(planned_block) not in printed:
            findings.append(
                Finding(
                    "page.cue-target-missing",
                    {
                        "page": number,
                        "cue": str(page.get("jump_out")),
                        "block": int(planned_block),
                        "destination": index + 2,
                        "why": "the cue names a page that does not print the block it says "
                        "continues there",
                    },
                )
            )
    return findings


#: The invariant both placements of the incoming cue share, and the one the check reads: whatever
#: line it takes, the cue sits **above the first body block** — the reader meets it before the text
#: it continues. The head's own line is one way to satisfy that; the column line above the first
#: block is the other. The check reads the box, never the branch.


def _cue_misplaced(number: int, where: str, cue: str, cues: Mapping[str, Any]) -> Finding | None:
    """The drawn box of one cue against the end of the page it belongs to.

    Two facts, both from the render. The incoming cue must be above the first body block (either
    placement satisfies it, and a test that demanded one branch would fail the other for no
    defect). The outgoing cue must be below the last body block, in the folio, where a reader
    looks to find out where the story goes on.
    """
    if where == "in":
        first = (cues.get("first_block") or {}).get("top")
        drawn_cue = cues.get("in") or {}
        cue_top = (drawn_cue.get("box") or {}).get("top")
        if drawn_cue.get("inside") not in ("head", "column"):
            return Finding(
                "page.cue-misplaced",
                {
                    "page": number,
                    "where": where,
                    "cue": cue,
                    "prints_in": drawn_cue.get("inside"),
                    "why": "the incoming cue prints outside the head of the page and outside "
                    "the column above the first block",
                },
            )
        if first is None or cue_top is None:
            return None
        if float(cue_top) >= float(first):
            return Finding(
                "page.cue-misplaced",
                {
                    "page": number,
                    "where": where,
                    "cue": cue,
                    "prints_in": drawn_cue.get("inside"),
                    "cue_top": round(float(cue_top), 1),
                    "first_block_top": round(float(first), 1),
                    "why": "the incoming cue does not sit above the first body block: a reader "
                    "meets the text before they meet the word about where it came from",
                },
            )
        return None
    drawn_cue = cues.get("out") or {}
    last = (cues.get("last_block") or {}).get("bottom")
    cue_bottom = (drawn_cue.get("box") or {}).get("bottom")
    if drawn_cue.get("inside") != "folio":
        return Finding(
            "page.cue-misplaced",
            {
                "page": number,
                "where": where,
                "cue": cue,
                "prints_in": drawn_cue.get("inside"),
                "why": "the outgoing cue does not print in the folio, at the foot of the sheet",
            },
        )
    if last is None or cue_bottom is None:
        return None
    if float(cue_bottom) <= float(last):
        return Finding(
            "page.cue-misplaced",
            {
                "page": number,
                "where": where,
                "cue": cue,
                "cue_bottom": round(float(cue_bottom), 1),
                "last_block_bottom": round(float(last), 1),
                "why": "the outgoing cue does not sit below the last body block",
            },
        )
    return None


#: A continued paragraph must leave at least this many lines on each side of the page break. The
#: paginator applies the same floor (`pagination.SPLIT_MIN_LINES`); this is the check on the page
#: it actually drew, because a split can only be judged by the lines a reader sees.
