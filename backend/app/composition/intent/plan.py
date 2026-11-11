"""Draw the contract: the plan an intermediate renderer reads (S1, not F5).

The real reader has no seam for a stance page yet (F5 is a proposal, `paper-surface`
is the intermediate renderer), so this module emits the plan that surface already
knows how to draw: pages, regions, blocks. It adds nothing the surface cannot show
and it invents no text: every string comes from the contract's source ranges.

Two shapes, one plan: the width decides the measure, not the page's contents.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Final

from app.composition.intent import contents, furniture, pagination, subheads
from app.composition.intent.briefs import (
    briefs_height,
    briefs_that_fit,
    held_briefs,
    held_rows,
)
from app.composition.intent.contents import attach
from app.composition.intent.contract import (
    Contract,
    Device,
    Page,
    Sentence,
    build_intent,
    redundant_opener,
    segment_index,
)
from app.composition.intent.cues import continues_on_next
from app.composition.intent.geometry import box as page_box
from app.composition.intent.heads import head_words, printed_head, prints_the_deck
from app.composition.intent.pages import page_label
from app.composition.intent.pagination import is_stub
from app.composition.intent.placement import grid_of
from app.composition.intent.segments import (
    KIND_CLOSING,
    label_for_page,
    one_label_a_page,
    own_title,
    region_label,
)
from app.composition.intent.steps import (
    curve_for,
    movement_for,
)
from app.composition.intent.steps import (
    monotone_runs as monotone_runs,
)
from app.composition.intent.steps import (
    step_for as step_for,
)

RENDERER: Final[dict[str, Any]] = {
    "name": "paper-surface",
    "kind": "intermediate",
    "label": "intermediate renderer: harness-local/paper-surface, not the reader",
}


#: A kind of material that has no title of its own prints under a label, not the lead's
#: title. `segments.own_title` is the one home for that rule: the page head, the section
#: opener and the ledger's identity check must name the same material the same way.
def _own_headline(segment: Any) -> str:
    """The story head for a page: only the material's own words, never a label.

    A label is page furniture, not a headline: closing matter prints with its running
    head naming what it is, and with no story title above it to borrow.
    """
    return "" if segment is None else str(segment.title or "")


def _remainder_use_for_regions(regions: list[dict[str, Any]]) -> str | None:
    for region in regions:
        if region.get("role") == "stat" or region.get("pull_quote"):
            return "margin-column"
    return None


def _shape(shape: str) -> dict[str, Any]:
    if shape == "phone":
        # The phone keeps the lead plate: a front page without its photograph is a different
        # front page, and the phone is not a lesser edition.
        return {"label": "phone paper", "wide": False, "span": 12, "plate": True}
    if shape == "a4":
        return {"label": "a4 paper", "wide": True, "span": 12, "plate": True}
    raise ValueError(f"unknown shape {shape!r}: this slice draws a4 and phone only")


def _flag_notes(rows: list[dict[str, Any]], *, front: bool) -> list[dict[str, Any]]:
    """The front page's credit line is a note, not the opening paragraph.

    A disclosure or a numeral takes lines without giving the reader a start. It keeps its place
    in the reading flow — a small note under the byline — and the body begins at the first
    substantive paragraph, which is where the drop cap belongs. The row stays in the flow: a
    second list of the same blocks is a second author for one decision.
    """
    if not front:
        return rows
    for row in rows:
        if row["kind"] in ("paragraph", "heading") and is_stub(row["kind"], row.get("text")):
            row["note"] = True
    return rows


def _page_boxes(page: Page) -> dict[int, tuple[float, float]]:
    """The declared box of each picture on the page: (height_px, width_px)."""
    return {block: (height, width) for block, height, width in page.picture_boxes}


def _source_body(contract: Contract, item: str | None = None) -> list[dict[str, Any]]:
    """One item's body: the blocks a page's indices index, in source order.

    `item` is the page's own (`Page.item`). A missing item is the bare contract a caller builds by
    hand, where the lead is the only body there is.
    """
    wanted = item or contract.lead.item
    return next(
        (row["body"] for row in contract.source["items"] if str(row["id"]) == wanted),
        [],
    )


def _blocks(page: Page, contract: Contract) -> list[dict[str, Any]]:
    """Every block this page draws, whole, in source order.

    Nothing is skipped because a device repeats it: a pull quote and a figure are
    display text *on top of* the reading flow, and the ledger checks that both them
    and the paragraph they came from are accounted for.
    """
    body = _source_body(contract, page.item)
    drawn: list[dict[str, Any]] = []
    drawn_indices = _drawn_indices(page)
    # An excluded picture never draws and never takes an occurrence number: the ledger
    # counts the pictures that print, and a number spent on paid placement is a lie.
    # One item's exclusion is not another's: a block index is only meaningful inside its own body.
    excluded = {
        index
        for row in contract.exclusions
        if (row.item or contract.lead.item) == page.item
        for index in range(row.start, row.end)
    }
    boxes = _page_boxes(page)
    # The page each deferred picture left the source order on, and whether that hop was the
    # reader's start: one author for the move (`pagination.deferred_from`), not a number derived
    # from where the picture landed.
    left_on = pagination.deferred_from(contract.findings)
    # A paragraph the paginator continued prints as two pieces of one block. The record is the
    # one author of where the cut is (`pagination.paragraph.continued`): this reads it, rather
    # than deciding again from the room each page happens to have.
    continued_parts: dict[int, dict[int, dict[str, Any]]] = {}
    for finding in contract.findings:
        if finding.code != "paragraph.continued":
            continue
        params = finding.params
        if "block" not in params:
            continue
        block = int(params["block"])
        split = int(params.get("split_after_lines") or params.get("lines_before") or 0)
        # The cut in characters when the record states one (ADR-0083): the drawing cuts there
        # exactly. A record that states lines only adds no key.
        stated = params.get("split_offset_utf16")
        cut = {} if stated is None else {"split_offset_utf16": int(stated)}
        continued_parts.setdefault(block, {}).update(
            {
                int(params["from_page"]): {
                    "index": 1,
                    "of": 2,
                    "split_after_lines": split,
                    "lines": int(params.get("lines_before") or split),
                    **cut,
                },
                int(params["to_page"]): {
                    "index": 2,
                    "of": 2,
                    "split_after_lines": split,
                    "lines": int(params.get("lines_after") or 0),
                    **cut,
                },
            }
        )
    # The plate is the front page's first printing picture. It is flagged on its own row,
    # not copied into a second field: one row, one drawing path, one declared box.
    plate_block: int | None = None
    # A picture's occurrence number is its place among the source's pictures, counted before
    # anything moves, so a deferral cannot renumber the picture that stayed.
    occurrence_of: dict[int, int] = {}
    for index, block in enumerate(body):
        if index in excluded:
            continue
        if block.get("kind") == "image" and block.get("url"):
            occurrence_of[index] = len(occurrence_of)
    # The order the rows print in. The paginator placed these blocks (`page.blocks`, in the order
    # it put them down), and the plan draws what it placed: a deferred picture can print *behind*
    # the tail of a continued paragraph, and reading the source order instead would draw it above
    # the sentence it must follow. A row in the page's ranges that the placement does not name
    # keeps its source place at the end — the plan may never drop a row by an ordering rule.
    placed = [index for index in page.blocks if index in drawn_indices]
    placed_set = set(placed)
    order = placed + [index for index in sorted(drawn_indices) if index not in placed_set]
    for index in order:
        block = body[index]
        if block.get("kind") == "image" and block.get("url"):
            height, width = boxes.get(index, (None, None))
            if page.role == "front" and plate_block is None:
                plate_block = index
            drawn.append(
                {
                    "kind": "image",
                    "url": block["url"],
                    "block": index,
                    "occurrence": occurrence_of[index],
                    # The declared box: the renderer applies this height and no other.
                    "height_px": None if height is None else round(height, 1),
                    "width_px": None if width is None else round(width, 1),
                    # The lead picture is a flag on the row, not a second drawing path.
                    "plate": index == plate_block,
                    # It did not fit where it arrived; it prints here instead, having
                    # left the source order on the page the record names.
                    "deferred_from_page": left_on.get(index, (None, False))[0],
                    "deferred_for_reader_start": bool(left_on.get(index, (0, False))[1]),
                }
            )
        else:
            kind = str(block.get("kind") or "")
            if kind in ("paragraph", "heading", "quote") and block.get("text"):
                drawn.append(
                    {
                        "kind": kind,
                        "text": block["text"],
                        "block": index,
                        # One block in two pieces: the same text on both rows, and the row says
                        # which half this page holds. The renderer cuts it; the ledger joins it.
                        "part": continued_parts.get(index, {}).get(page.number),
                    }
                )
            elif kind == "list" and block.get("items"):
                drawn.append(
                    {
                        "kind": "list",
                        "items": [str(row) for row in block["items"]],
                        "block": index,
                    }
                )
            else:
                # Name it on the page as well as in the ledger: a block kind the engine
                # cannot render must not leave a gap that reads as normal typography.
                drawn.append(
                    {"kind": "unsupported", "source_kind": kind or "unknown", "block": index}
                )
    return drawn


def _drawn_indices(page: Page) -> frozenset[int]:
    return frozenset(index for span in page.ranges for index in range(span.start, span.end))


def _figure_region(device: Device, span: int) -> dict[str, Any]:
    payload = device.payload
    return {
        "role": "stat",
        "span": span,
        "repeat": device.repeats,
        "value": getattr(payload, "value", ""),
        "clause": getattr(payload, "clause", ""),
        "range": payload.range.as_dict() if payload else None,
        "reason": device.reason.as_dict(),
    }


def _story(page: Page, contract: Contract, shape: dict[str, Any]) -> dict[str, Any]:
    wanted = page.item or contract.lead.item
    envelope = next(i for i in contract.source["items"] if str(i["id"]) == wanted)
    # A block index is meaningful only inside its own body: this page asks its own item's pieces.
    found = contract.segments_of(wanted)
    # A repeat prints on the page that made room for it: the paginator placed it, so the page
    # says so. Reading the page's ranges to guess was a second author for the same decision.
    # The page's own item's device: two items share block indices, so the edition's map printed one
    # item's quote on another item's page (TASK-DK0291).
    own_devices = contract.devices_of(wanted)
    device = own_devices.get("pull_quote")
    repeats_px = dict(page.repeats)
    pull = None
    payload = device.payload if device else None
    if "pull_quote" in repeats_px and isinstance(payload, Sentence):
        pull = payload.text

    # Every row this page draws, whole, in source order. The plate is one of them, flagged;
    # there is no second list of notes and no second copy of the picture.
    body_rows = _flag_notes(_blocks(page, contract), front=page.role == "front")
    auto_plate = next((row["block"] for row in body_rows if row.get("plate")), None)
    plate_block = auto_plate if shape["plate"] else None
    for row in body_rows:
        row["plate"] = row["block"] == plate_block
    # The drop cap belongs to the first *substantive* paragraph: a note is not a start, and the
    # second half of a continued paragraph is not a start either - the paragraph began on the
    # page before, and a cap on its tail would say it began here.
    drop_cap_block = next(
        (
            row["block"]
            for row in body_rows
            if row["kind"] == "paragraph"
            and not row.get("note")
            and (row.get("part") or {}).get("index") != 2
        ),
        None,
    )
    # A page that prints two pieces of material names the second one where it starts. The
    # reader is already in the story the page head names; the material that begins later is
    # not handed to them under that story's title, and the page head is not rewritten to the
    # title of a story the reader has not reached. A section mark that a story title follows at
    # once prints no opener of its own: two openers in a row say one thing twice.
    title, deck, byline = head_words(*page.head, opens=bool(page.opens), lead=page.role == "front")
    for at, row in enumerate(body_rows):
        owner = found.owner(row["block"])
        if subheads.is_subhead(row, owner):
            continue
        if (
            subheads.carries_opener(body_rows, at, owner, title, contract, page)
            and page.segment is not None
            and owner.start != page.segment.start
        ):
            # A lead-in that the next piece names at once prints no opener of its own
            # (`contract.redundant_opener`; the contract records the collapse). The pair is a
            # property of the source, so the whole segmentation decides it, not this page.
            if redundant_opener(found.segments, segment_index(found, owner)):
                continue
            name = own_title(owner)
            # The device is the plan's decision, stated in the row: when the piece's own first
            # block already prints its name, that row **is** the opener (drawn as one, still a
            # source block for the ledger); otherwise the name prints before the row. Naming it
            # twice is the defect this avoids.
            prints_as_title = prints_the_deck(name, row["kind"], row.get("text"))
            row["section_opener"] = {
                "title": name,
                "prints": "as-title" if prints_as_title else "before",
            }

    # A deck the page already prints as a note is not printed twice. The note keeps its place
    # in the reading flow; the deck gives way, and the contract records the collapse
    # (`deck.repeated-in-note`). One rule for "these are the same sentence":
    # `heads.prints_the_deck`.

    # The head above the body is the **page's**, and the page already states it: its own piece's
    # title where it begins one, with deck and byline only on the page that introduces the story.
    # Printing the display head again on a continuing page is the same words twice; printing the
    # *lead's* head on a page that opens another piece was the defect Q103 §2 names.
    # The words **that print**, not the item's words: `heads.head_words` is the one rule for which
    # of the three a page draws. The loop's per-item pages open a piece mid-edition, so they print a
    # title and no deck or byline — the front page is the one region the renderer draws those for.
    # Stating them here anyway made the plan declare words the drawing does not carry, and the
    # measured round could not bind the page (`TASK-DK0299`).
    starts_piece = page.opens
    # Whose words the page says it prints: the piece it opens, or the one run the page is - so a
    # publisher's words never print under the item's head (`segments.label_for_page`).
    carried = [found.owner(row["block"]) for row in body_rows]
    label = label_for_page(page.segment, carried, opens=bool(starts_piece))
    # The material a labelled run contributes is named **where it starts**, not only at the page
    # head: on a page that also holds the item's text the head names the item, and these are not
    # its words (TASK-DK0288). One row per run, so the chip is not repeated down the page.
    named: set[int] = set()
    for row, owner in zip(body_rows, carried, strict=True):
        if owner is None or owner.kind != KIND_CLOSING or owner.start in named:
            continue
        words = region_label(owner)
        if words is None:
            continue
        named.add(owner.start)
        row["material_label"] = words
    regions: list[dict[str, Any]] = [
        {
            "role": "lead" if page.role == "front" else "continuation",
            "span": shape["span"],
            # The region states the item it prints. A block index is meaningful only inside its
            # own body, so a region whose item is unstated is a range a reader must guess the
            # owner of — and the round's head check cannot bind a page it cannot name: the plan
            # stated no title where the page drew one (TASK-DK0340, `7f99a673`'s residual). Every
            # region that prints body rows names its item, always; the page row states its own.
            "item": wanted,
            "blocks": {
                "title": title,
                "label": label,
                "kind": str(page.segment.kind) if page.segment else None,
                "deck": deck,
                "byline": byline,
                "source": str(envelope.get("source") or "") if starts_piece else "",
                "body": body_rows,
                "drop_cap_block": drop_cap_block,
            },
            "pull_quote": pull,
            **furniture.region_head(contract.box, page.role, title, deck),
            # The drop cap is a page decision: the renderer reads it here, not from the item's
            # metadata.
            "drop_cap_block": drop_cap_block,
            "repeat": bool(pull) and device.repeats if device else False,
            "continued": page.role != "front",
            "range": page.ranges[0].as_dict() if page.ranges else None,
            "ranges": [r.as_dict() for r in page.ranges],
        }
    ]

    figure = contract.devices_of(page.item or contract.lead.item).get("figure")
    if figure and figure.used and "figure" in repeats_px:
        regions.append(_figure_region(figure, shape["span"]))
    return {"regions": regions, "wide": shape["wide"]}



def _opening_region(
    page: Page, placed: Any, contract: Contract, shape: dict[str, Any]
) -> dict[str, Any]:
    """The page's second placement, drawn as the page it would have been: its own item, its head.

    Built by the one function that draws a placement (`_story`) from a page that states it alone, so
    the opening's rows, opener, note flags and ranges cannot disagree with the page's own. Its role
    is `opening`: the renderer draws it after the page's material, and the reader meets a new story
    under its own title rather than under the page's running head (TASK-DK0341).
    """
    head = placed.head
    alone = replace(
        page,
        item=placed.item,
        role="reading",
        blocks=placed.blocks,
        ranges=placed.ranges,
        passages=placed.passages,
        pictures=(),
        picture_boxes=(),
        deferred_blocks=(),
        repeats=(),
        shrunk=(),
        segment=placed.segment,
        opens=placed.opens,
        head=head,
        identity=(),
        identity_block=placed.blocks[0],
        used_px=placed.used_px,
        extra=(),
    )
    opening = _story(alone, contract, shape)["regions"][0]
    return {**opening, "role": "opening", "continued": False, "item": placed.item}


def surface_plan(contract: Contract, *, shape: str = "a4") -> dict[str, Any]:
    """The plan the intermediate surface draws. Deterministic for a given shape."""
    chosen = _shape(shape)
    chosen_box = grid_of(page_box(shape), contract.sequence)
    if contract.box is not None and contract.box.format != shape:
        # Heights belong to a format. A different page format gets its own estimate-driven
        # pagination; the caller re-measures it (measure → place → re-measure).
        contract = build_intent(contract.source, shape=shape, sequence=contract.sequence)
    envelope = next(i for i in contract.source["items"] if i["id"] == contract.lead.item)
    # The voice is asked once, before the pages: each page states the grid it is set in.
    voice = None if contract.sequence is None else contract.sequence.voice

    pages: list[dict[str, Any]] = []
    for page in contract.pages:
        row: dict[str, Any] = {
            "number": page.number,
            # The item whose body this page's blocks index (`Page.item`), so a reader of the plan
            # resolves them against that body and never the lead's (TASK-DK0299).
            "item": page.item,
            "role": page.role,
            # The sequence's word for the material this page opens, the role the page carries, and
            # which way it got there: `earned` when its own material carried the proposal,
            # `refused` when it could not and the page fell back to `reading` (Q98 §2). A page
            # that opens nothing new proposes nothing, so `proposed` is null on a continuation.
            "proposed": page.proposed,
            "earned": None if page.earned is None else page.earned.as_dict(),
            "refused": None if page.refused is None else page.refused.as_dict(),
            # The reserve this page was charged for its role: planned arithmetic, not a browser
            # measurement. The measured numbers are `used_px` and the gate's box comparison, and
            # the gate is what checks this claim (`geometry.reserve` is the whole table).
            "reserve_px": round(furniture.reserve(chosen_box, page.role), 1),
            # A front, a turn and a close read wide; a reading page takes the stance's columns
            # (TASK-DK0298 Phase B). One author for the page's grid: `furniture.page_grid`.
            **({"grid": furniture.page_grid(chosen_box, page.role).as_dict()} if voice else {}),
            # The page's own name, printed in its folio. The plan states it so the surface
            # cannot spell it a second way, and a cue quotes the same function's answer.
            "folio": {"label": page_label(shape, page.number), "of": str(len(contract.pages))},
            "section": str(
                envelope.get("source") or contract.source.get("name") or "The Daily Tea"
            ),
            "reason": page.reason.as_dict(),
            # No device verdict here: whether a device printed is one decision for the edition,
            # stated once at the top level with the `used` the drawer reads. A per-page copy
            # carried the reason alone, so the drawer labelled every printed device "withheld"
            # (harness-local/answers.md Q82 §2). A page's own is its reason and its regions.
            "ranges": [r.as_dict() for r in page.ranges],
            "passages": [p.as_dict() for p in page.passages],
            "pictures": list(page.pictures),
            "used_px": round(page.used_px, 1),
            "overflow_px": round(page.overflow_px, 1),
            "fits": page.fits,
            "shrunk": [list(row) for row in page.shrunk],
            # A page prints under the name of the material it opens with, never under the
            # name of a story that starts later on it: the material's own title when it has
            # one, an explicit label when it has none.
            "running_title": own_title(page.segment),
            "segment": page.segment.as_dict() if page.segment else None,
            # Every piece the page prints, in reading order: a mixed page says where it starts.
            "identity": [piece.as_dict() for piece in page.identity],
            # The owner's pin, on the page that prints the story it decided prints. Absent on an
            # edition with no pin, so that plan is byte-identical (TASK-DK0326).
            **({"pins": [reason.as_dict() for reason in page.pins]} if page.pins else {}),
            # A mixed page states both pieces, and the head it prints first (`printed_head`).
            **({"placements": [p.as_dict() for p in page.placements]} if page.extra else {}),
            **({"head": list(printed_head(page.placements))} if page.extra else {}),
            **{
                name: reason.as_dict()
                for name, reason in (
                    ("opening_refused", page.opening_refused),
                    ("opening_handed", page.opening_handed),
                    ("opening_shared", page.opening_shared),
                )
                if reason is not None
            },
            **furniture.page_head(chosen_box, page.role, page.head[0]),
            # **The unit this page is measured and drawn in**, and the crown it keeps: stated per
            # page because the page is its author, not the edition (`TASK-DK0347`). One call.
            **furniture.page_unit_row(chosen_box, page.role),
            "text_w": round(chosen_box.text_w, 1),
            "remainder_px": round(max(0.0, chosen_box.content_w - chosen_box.text_w), 1),
            "remainder_use": None,
            "unresolved": [
                gap.as_dict()
                for gap in contract.unresolved
                if any(span.start <= gap.at < span.end for span in page.ranges)
            ],
        }
        if page.role == "index":
            pages.append(contents.index_sheet(row))
            continue
        if page.role == "close":
            content_pages = [p for p in contract.pages if p.role != "close"]
            row["counts"] = {
                "edition_pages": len(content_pages),
                "blocks": sum(span.end - span.start for p in content_pages for span in p.ranges),
                "pictures": sum(len(p.pictures) for p in content_pages),
                "held": len(contract.held),
                "excluded": [excluded.as_dict() for excluded in contract.exclusions],
            }
            row["archive"] = [
                {"label": "earlier editions", "detail": "kept, not reprinted here"},
            ]
            row["note"] = None
            row["list"] = held_rows(contract.held)
            # The stories held for length, as doors: their own words and their own links, while
            # the `held` record above stays as it was (`briefs.held_briefs`, TASK-DK0297).
            row["briefs"] = held_briefs(contract.held, contract.source)
            # A door is content, and a close page with no regions was charged nothing for the
            # rows the reader draws: three doors on the phone measured 903.3px on a page whose
            # whole box is 683.1, and the plan said `used_px: 0`. The height is charged here, so
            # the page states what it spends and an over-full close is refused like any other
            # (TASK-DK0339).
            room = furniture.capacity_for(chosen_box, row["role"])
            doors = row["briefs"]
            kept = briefs_that_fit(chosen_box, doors, room)
            if len(kept) != len(doors):
                # A door the page cannot hold is not a held story the reader loses: the page's
                # `list` still names every held story, one line each. The plan says which doors
                # it printed and which it could not, so the cut is a record and not a silence.
                row["briefs"] = kept
                row["briefs_capped"] = [b["item"] for b in doors[len(kept) :]]
            briefs_px = briefs_height(chosen_box, kept)
            if briefs_px:
                row["briefs_px"] = briefs_px
                row["used_px"] = round(row["used_px"] + briefs_px, 1)
                row["overflow_px"] = round(max(0.0, row["used_px"] - room), 1)
                row["fits"] = row["overflow_px"] <= 0.0
            pages.append(row)
            continue
        story = _story(page, contract, chosen)
        story["regions"].extend(
            _opening_region(page, placed, contract, chosen) for placed in page.extra
        )
        row["regions"] = story["regions"]
        row["wide"] = story["wide"]
        row["remainder_use"] = _remainder_use_for_regions(story["regions"])
        pages.append(row)

    one_label_a_page(pages)
    # The incoming cue names where the page's own piece came from; the outgoing cue names the
    # material that continues, and that is not always the page's own piece (Q19).
    content = [
        (row, page)
        for row, page in zip(pages, contract.pages, strict=True)
        if page.role not in ("close", "index")
    ]
    for index, (page, source_page) in enumerate(content):
        body = _source_body(contract, source_page.item)
        # `continues_from`: the page a piece came from when another story interrupted it.
        from_page = source_page.continues_from or page["number"] - 1
        page["jump_in"] = (
            None if source_page.opens else f"continued from {page_label(shape, from_page)}"
        )
        # The block that continues on the next page, read from the block and not the identity.
        following = content[index + 1][1] if index + 1 < len(content) else None
        continuing = continues_on_next(source_page, following, body)
        to_page = source_page.continues_on or page["number"] + 1  # material past another story
        if source_page.continues_on is not None:
            continuing = continuing or source_page.blocks[-1]
        page["jump_out"] = (
            None if continuing is None else f"Continued on {page_label(shape, to_page)}"
        )
        page["jump_out_block"] = continuing

    plan: dict[str, Any] = {
        "schema": 1,
        # The material this plan was cut from, copied and not computed. The DOM names the plan it
        # was drawn from, so the material arrives with the record the browser verified.
        "material_sha256": contract.material_sha256,
        "title": "The Daily Tea",
        "label": chosen["label"],
        "renderer": RENDERER,
        "lead": contract.lead.as_dict(),
        "devices": {name: device.as_dict() for name, device in contract.devices.items()},
        "structure": {name: device.as_dict() for name, device in contract.structure.items()},
        "constraints": [rule.as_dict() for rule in contract.constraints],
        "held": [row.as_dict() for row in contract.held],
        # Every short source block and what the classifier made of it. Nothing draws differently.
        "short_blocks": [row.as_dict() for row in contract.short_blocks],
        # A picture whose sameness was uncertain, so it printed (amendment 03 item 4). The plan
        # carries the reason beside the exclusions that take a repeated picture away.
        "identity_uncertain": [row.as_dict() for row in contract.identity_uncertain],
        "held_omitted": [
            row.params.get("rows", [])
            for row in contract.findings
            if row.code == "held.omitted-for-space"
        ],
        # The seams this plan could establish, the ones it could not, and what it left out.
        "segments": [row.as_dict() for row in contract.segmentation.segments],
        "unresolved": [gap.as_dict() for gap in contract.unresolved],
        "exclusions": [row.as_dict() for row in contract.exclusions],
        "accounting": {kind: dict(row) for kind, row in contract.accounting.items()},
        # What each page is for, as the pass decided it: the sequence's own record, so a reviewer
        # can compare what was proposed with what each page carries (`pages[].proposed`/`role`).
        # `items` rather than one `item`: a briefs page takes three, and a singular name would
        # drop two (harness-local/answers.md Q94).
        "sequence": [] if contract.sequence is None else contract.sequence.rows(),
        # The roles the pages were cut against, in page order. Stated rather than re-derived: a
        # measured height is filed under a key that binds the page's role, so the producer of that
        # key has to read the same schedule the paginator used, not a guess at it.
        "schedule": list(contract.schedule),
        "geometry": {
            **chosen_box.as_dict(),
            # The whole table, once, and the stance it came from: context for the page's
            # `reserve_px`, and enough for a critic to print "a feature reserves 340px and this
            # page had 300" (Q96). Stated rather than re-derived, because a table that moves
            # afterwards would silently change what an archived plan's numbers meant.
            "reserve": furniture.table(chosen_box),
            "reserve_from": None if contract.sequence is None else contract.sequence.stance,
        },
        "pagination": {
            "method": "capacity + reading boundary",
            "content_h": round(chosen_box.content_h, 1),
            "pages": [
                {
                    "number": page["number"],
                    "blocks": [
                        row.get("block")
                        for region in page.get("regions", ())
                        for row in region.get("blocks", {}).get("body", [])
                    ],
                    "used_px": page.get("used_px"),
                    "overflow_px": page.get("overflow_px"),
                    "fits": page.get("fits"),
                }
                for page in pages
                if page.get("regions")
            ],
        },
        "pages": pages,
    }
    # Which voice the material is set in, why (`TASK-DK0294`), and what it spent on gestures —
    # the budget a spanning device is drawn from, so a plan without one can say why (`DK0298`).
    # Stated only for an edition that was planned: a `null` would claim one was considered, and
    # absent keeps every such plan byte-identical to what it printed before.
    # The edition's grid, for the surface and for a reader asking what the paper is set in.
    if voice is not None:
        plan["body_grid"] = furniture.body_grid_dict(chosen_box, voice)
    # The monotony a reviewer is asked to judge, named by page: three or more consecutive content
    # pages of one shape is the page-as-a-slot a reader feels as "the same article again". It is a
    # review line, never a gate: a paper may repeat a shape on purpose, and the record says which
    # pages did rather than refusing the build (TASK-DK0330).
    for index, row in enumerate(pages):
        step = step_for(index, pages, chosen_box, contract)
        # The step is written **before** the movement, because the movement reads it: a page that
        # states its own hole is the page that can be `quiet`, and a page that states what the
        # next story needed is the page that can say why it carries no opening. Asked the other
        # way round, `quiet` cannot fire — measured on two corpus plans (TASK-DK0340).
        if step:
            row["step"] = step
        pages[index].update(movement_for(index, pages))
        # A page that is deeper is not a hole: step 1 is the paginator's own question, and a page
        # whose article is simply being read is not the answer to it (TASK-DK0341).
        if pages[index].get("movement") == "deeper" and step.get("code") == "page.laid-out-short":
            pages[index]["step"] = {**step, "code": "page.deeper"}
    # The curve, stated: how many sheets of each movement, and the day's two ends by their own
    # numbers. A reviewer argues with a page number; a reader feels a rhythm (TASK-DK0340).
    plan["curve"] = curve_for(pages, chosen_box)
    # What the edition says it is, resolved from the sheets above: a listing's page number is the
    # page the reader turns to, and it moves with the artifact (TASK-DK0340). The index **sheet**
    # that reads this record is the next step; the record is what makes it honest.
    # The index's record, resolved from the sheets above and put on the sheet that draws it: a
    # listing's page number is the page the reader turns to (TASK-DK0340). **No index sheet, no
    # record** — but only for a paper a sequence planned: a one-piece planned paper has no map and
    # states no rows, so a consumer reads `None` rather than `showing: 0, more: 1`, a sheet
    # apologising for itself (`TASK-DK0347`). A paper with no sequence is the one this engine
    # printed before roles existed, and it keeps its record byte for byte.
    if contract.sequence is None or any(row.get("role") == "index" for row in pages):
        plan["index"] = attach(pages, contract)
    monotone = monotone_runs(pages)
    if monotone:
        plan["review"] = {"monotone": monotone}
    if contract.sequence is not None:
        plan["stance"] = {
            "name": contract.sequence.stance,
            "label": contract.sequence.voice.label if contract.sequence.voice else "",
            "reason": None
            if contract.sequence.stance_reason is None
            else contract.sequence.stance_reason.as_dict(),
            "gestures": {"spent": contract.sequence.gestures, "budget": contract.sequence.budget},
        }
    return plan
