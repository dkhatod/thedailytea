"""Cutting a page at a material boundary: one piece of material per page.

`split_at_boundaries` cuts a page that straddles two stories. Since `paginate` states the boundary
as it places (`owner`), the cut is the case that remains: material that arrived on one page for a
reason other than placement — a fold, a hold, a page built by hand. It moves a repeat with the block
it repeats, so a pull quote never prints twice, which is the split's half of that rule.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.composition.intent import furniture
from app.composition.intent.geometry import PageBox
from app.composition.intent.page_records import records_for
from app.composition.intent.pagination import JOINING_KINDS, Fitted, PageFit, renumbered
from app.composition.intent.terms import Finding, Reason


def _groups(
    blocks: Sequence[int],
    owner: Mapping[int, tuple[str, str, str | None]],
    pictures: frozenset[int] = frozenset(),
) -> list[list[int]]:
    """Consecutive runs of blocks that belong to the same story.

    A picture is not a piece of its own: it joins the piece the page already holds, whatever story
    key its segment carries. A plate read as its own piece takes a sheet of its own — the cut and
    the placement both did that, and a page of one picture is pure air (TASK-DK0285).
    """
    groups: list[list[int]] = []
    for block in blocks:
        joins = groups and (
            owner[block][0] == owner[groups[-1][0]][0]
            or block in pictures
            or owner[block][1] in JOINING_KINDS
        )
        if joins:
            groups[-1].append(block)
        else:
            groups.append([block])
    return groups


def split_at_boundaries(
    pages: Sequence[Fitted],
    *,
    owner: Mapping[int, tuple[str, str, str | None]],
    heights: Mapping[int, float],
    box: PageBox,
    findings: Sequence[Finding] = (),
    roles: Sequence[str] = (),
    offset: int = 0,
) -> PageFit:
    """A page holds one piece of material: a boundary inside a page starts a new page.

    `owner` maps a block to the story it belongs to: `(story key, kind, title)`. A page whose
    blocks belong to one owner keeps its own break reason. A page that straddles a
    boundary is cut at the boundary: the second piece moves to a page of its own with
    `break.segment-start` naming the material, so a page cannot print one story under
    another story's head.

    Cutting a page only ever shortens it, so a split cannot push a page over its box.
    A repeat prints on the piece that holds the block it repeats (`Fitted.repeats_from`), so a cut
    moves a pull quote with its material instead of copying it to both pieces and spending the
    reader's attention and the sheet's height twice. A page that does not state which block a
    repeat repeats keeps the repeat on the piece that begins the page and records
    `device.source-unstated`: a split never answers that question by printing the repeat twice.
    Numbers are reassigned in reading order, and each page's use and capacity follow
    its new position (the front page has less room than a continuation). A finding that names a
    page is renamed with it: a record written before a split that named page 15 must name the
    page 15 became, or it cannot be resolved against the plan.
    """
    limits = {block: height for page in pages for block, height, _width in page.pictures}
    # A page that holds one piece of a continued paragraph holds that piece, not the whole block.
    # Recomputing the page's use from the whole height made `long-read`'s phone page 3 claim 818.2
    # of a 592.9 box while it printed 575.4: the numbers a reader never sees were wrong, and every
    # page holding a piece was recorded as an overflow.
    continuations = {
        int(row.params["block"]): int(row.params.get("split_after_lines") or 0)
        for row in findings
        if row.code == "paragraph.continued" and "block" in row.params
    }
    seen: set[int] = set()

    def height_of(block: int) -> float:
        whole = limits.get(block, heights[block])
        if block not in continuations:
            return whole
        before = continuations[block] * box.line_px
        return before if block not in seen else whole - before

    # blocks, why the page ends, the reductions, every placed picture, every repeat, and the
    # source block of each of those repeats.
    Row = tuple[
        tuple[int, ...],
        Reason,
        tuple[tuple[int, float, float], ...],
        tuple[tuple[int, float, float], ...],
        tuple[tuple[str, float], ...],
        tuple[int, ...],
    ]
    rows: list[Row] = []
    unstated: list[Finding] = []
    renumber: dict[int, int] = {}
    for page in pages:
        # A page keeps its number if it is not split; if it is, the first piece keeps it and the
        # rest move on, so a record about the page names the piece that begins on it.
        renumber[page.number] = len(rows) + 1
        groups = _groups(page.blocks, owner, frozenset(limits))
        if len(groups) == 1:
            rows.append(
                (
                    page.blocks,
                    page.reason,
                    page.shrunk,
                    page.pictures,
                    page.repeats,
                    page.repeats_from,
                )
            )
            continue
        if page.repeats and len(page.repeats_from) != len(page.repeats):
            # The page prints a repeat and cannot say what it repeats, so the cut has no way to
            # read the association. The repeat stays where the page begins, and the state is
            # named: a page that lost a repeat in silence is the defect this rule was written for.
            unstated.append(
                Finding(
                    "device.source-unstated",
                    {
                        "page": page.number,
                        "devices": [name for name, _px in page.repeats],
                        "blocks": list(page.blocks),
                        "why": "the page does not state the block each repeat repeats, so the "
                        "repeat stays on the piece its material begins on",
                    },
                )
            )
        for position, group in enumerate(groups):
            blocks = tuple(group)
            kept, pictures, repeats, sources = records_for(page, group, first=position == 0)
            if position == 0:
                rows.append((blocks, page.reason, kept, pictures, repeats, sources))
                continue
            _story, kind, title = owner[group[0]]
            rows.append(
                (
                    blocks,
                    Reason(
                        "break",
                        "break.segment-start",
                        {"at": group[0], "kind": kind, "title": title},
                    ),
                    kept,
                    pictures,
                    repeats,
                    sources,
                )
            )

    # A page that holds **half** a paragraph is charged for its half: the split record states the
    # lines each side carries, and `height_of` would charge the whole block to whichever page holds
    # it — over-charging one page and under-charging the other, which is how an overflow could be
    # recorded for a page the paginator had already made fit (TASK-DK0321 review).
    halves: dict[tuple[int, int], float] = {}
    for finding in findings:
        if finding.code != "paragraph.continued":
            continue
        block = finding.params.get("block")
        where = (finding.params.get("from_page"), finding.params.get("to_page"))
        lines = (finding.params.get("lines_before"), finding.params.get("lines_after"))
        if block is None or None in (*where, *lines):
            continue
        halves[(int(where[0]), int(block))] = float(lines[0]) * box.line_px
        halves[(int(where[1]), int(block))] = float(lines[1]) * box.line_px
    out: list[Fitted] = []
    for number, (blocks, reason, shrunk, pictures, repeats, sources) in enumerate(rows, start=1):
        # What the page holds: its blocks (a half by its half), and the repeats it made room for.
        used = sum(
            halves.get((number, block), height_of(block)) for block in blocks
        ) + sum(px for _name, px in repeats)
        seen.update(blocks)
        out.append(
            Fitted(
                number=number,
                blocks=blocks,
                used_px=used,
                overflow_px=max(0.0, used - furniture.room(box, offset + number, roles)),
                reason=reason,
                shrunk=shrunk,
                pictures=pictures,
                repeats=repeats,
                repeats_from=sources,
            )
        )
    return PageFit(tuple(out), renumbered((*findings, *unstated), renumber))
