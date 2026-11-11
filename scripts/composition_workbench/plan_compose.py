"""Composition: intent, pagination, and the ledger that proves the material survived.

- The intent is format-free: order, gestures, and a structured reason for each.
- The composition belongs to a format: page breaks, exact block ranges, contents rows.
- The ledger is the content claim, and `resolve()` refuses to return an edition that fails it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from composition_workbench.directions import Item
from composition_workbench.plan_format import Format, caps_for
from composition_workbench.plan_moves import (
    MoveSpec,
    blocks_of,
    fieldable,
    fieldable_indices,
    is_reference,
    profile,
    reference_entries,
)
from composition_workbench.plan_render import Edition, Ledger, PagePlan, render
from composition_workbench.visions import _deck, _images, _title


@dataclass
class Intent:
    """Editorial decisions that do not depend on the sheet.

    No block range appears here. The order, the gestures and the reasons are the same at A4
    and on a phone; the composition that carries them out is not.
    """

    edition: str
    voice: str
    order: list[str]
    opening: str
    strip: str | None
    turn: str | None
    reasons: list[dict]
    notes: list[str] = field(default_factory=list)
    placed: dict = field(default_factory=dict)
    # A recipe writes these; the defaults are the plain Spread.
    sections: list[str] = field(default_factory=lambda: ["lead", "features"])
    lead_stories: int = 1
    briefs: int = 0
    pictures: str = "one-per-story"
    # Items printed as a reference index instead of as reading pages. Their blocks are
    # accounted for as summarised, with a code, never dropped.
    references: list[str] = field(default_factory=list)
    reference_entries: int = 24
    # A ceiling on reading pages. Past it, an item becomes a pointer in one "rest of the
    # paper" list. 0 means no ceiling.
    page_budget: int = 0
    # An article longer than this is not a reading page any more: it goes to the briefs or
    # to the held list. 0 disables the rule.
    long_item_words: int = 0
    # Pages a single source may take. A source that exhausts its share keeps its place in
    # the paper as a pointer instead of crowding out every other source.
    source_limits: dict[str, int] = field(default_factory=dict)
    # item id -> the code that says why it is held, not printed
    pointered: dict[str, str] = field(default_factory=dict)


def intent_for(
    items: list[Item], edition_id: str = "edition", *, keep_order: bool = False
) -> Intent:
    """Choose order and gestures from the material, and say why, in structured reasons.

    `keep_order` respects the sequence the edition already has. Re-ranking a composed paper
    is a different paper: it changes which story a reader meets first, so it is a choice the
    caller makes, not a default the composer hides.
    """
    profiles = {item.id: profile(item) for item in items}
    items_by_id = {item.id: item for item in items}
    order = sorted(
        items,
        key=(
            (lambda item: item.id)
            if keep_order
            else (lambda item: (profiles[item.id].shape != "single", -profiles[item.id].words))
        ),
    )
    opening = next((item for item in order if profiles[item.id].can_plate), order[0])
    rest = [item for item in order if item.id != opening.id]
    # "Most pictured" must be the story with the most pictures, not the first one with two.
    strip_item = max(
        (item for item in rest if profiles[item.id].can_strip),
        key=lambda item: profiles[item.id].pictures,
        default=None,
    )
    # The colour field prints a whole block, so a candidate must have one to print. An
    # intent that promises a gesture the material cannot carry is a false claim.
    turn_item = max(
        (item for item in rest
         if profiles[item.id].can_turn and fieldable_indices(item)),
        key=lambda item: profiles[item.id].words,
        default=None,
    )
    reasons: list[dict] = [
        {
            "kind": "order",
            "code": "edition-order-kept" if keep_order else "longest-read-first",
            "params": {
                "stories": len(order),
                "blocks": sum(profiles[item.id].blocks for item in order),
            },
        },
        {
            "kind": "opening",
            "code": "opens-on-widest-picture",
            "params": {
                "item": opening.id,
                "pictures": profiles[opening.id].pictures,
                "landscape": profiles[opening.id].landscape,
            },
        },
    ]
    if strip_item is not None:
        others = sorted(
            (p.pictures for i, p in profiles.items() if i not in {opening.id, strip_item.id})
        )
        reasons.append(
            {
                "kind": "gesture",
                "code": "strip-on-most-pictured",
                "params": {
                    "item": strip_item.id,
                    "pictures": profiles[strip_item.id].pictures,
                    "runner_up": others[-1] if others else 0,
                },
            }
        )
    if turn_item is not None:
        reasons.append(
            {
                "kind": "gesture",
                "code": "turn-on-longest-read",
                "params": {"item": turn_item.id, "words": profiles[turn_item.id].words},
            }
        )
    references = [item.id for item in order if is_reference(item)]
    if references:
        reasons.append(
            {
                "kind": "section",
                "code": "reference-by-shape",
                "params": {
                    "items": references,
                    "headings": sum(
                        len(reference_entries(items_by_id[item_id])[0])
                        for item_id in references
                    ),
                },
            }
        )
    return Intent(
        edition=edition_id,
        voice="spread",
        references=references,
        order=[item.id for item in order],
        opening=opening.id,
        strip=strip_item.id if strip_item else None,
        turn=turn_item.id if turn_item else None,
        reasons=reasons,
        notes=[
            "No cover page: deferred by the owner until it can print a contents "
            "list that earns it.",
            "One story per page; a page never borrows a title, quote, picture or caption.",
            "Pictures print at their own aspect. They are not cropped and not filtered.",
            "Every story continues until its last block prints; the ledger checks it.",
        ],
    )


# ------------------------------------------------------------------ pagination

def _field_boundary(
    item: Item, start: int, take: int, total: int
) -> tuple[int, int] | None:
    """Where to end a page so the next one starts on a block the field can print whole.

    A colour field prints a block in full, so it can only sit where a page begins. Rather
    than quote a fragment (and record the whole block as printed), the paginator moves the
    page break to the next fieldable block. Returns `(take, field_index)` or None.
    """
    if total <= start + 1:
        return None
    blocks = blocks_of(item)
    for index in range(start + 1, min(start + take, total)):
        if fieldable(blocks[index]):
            return index - start, index
    return None


def paginate(
    intent: Intent,
    items: dict[str, Item],
    caps: dict[str, int],
    tight: dict[tuple[str, int], int] | None = None,
    dense: dict[tuple[str, int], int] | None = None,
) -> list[PagePlan]:
    """Turn the intent into pages with exact block ranges, at one format's capacity.

    The paginator consumes blocks in source order until a story is exhausted, then starts the
    next story on a new page. Nothing is dropped: a smaller cap makes more pages.
    """
    plate_scale = max(30, int(caps.get("plate", 100))) / 100
    tight = tight or {}
    dense = dense or {}
    pages: list[PagePlan] = []
    lead_ids = set(intent.order[: max(1, intent.lead_stories)])
    pointers: dict[str, str] = {}
    spent: dict[str, int] = {}
    for item_id in intent.order:
        item = items[item_id]
        source_pages = spent.get(item.source, 0)
        # The most specific reason wins: an item too long for a paper is held for its own
        # sake, not because the paper happened to run out of pages first.
        if intent.long_item_words and profile(item).words > intent.long_item_words:
            pointers[item_id] = "too-long-for-paper"
            continue
        if intent.page_budget and len(pages) >= intent.page_budget:
            pointers[item_id] = "paper-budget"
            continue
        limit = intent.source_limits.get(item.source)
        if limit and source_pages >= limit:
            pointers[item_id] = "source-page-limit"
            continue
        if item_id in intent.references:
            headings, entries = reference_entries(item)
            blocks = blocks_of(item)
            heading_cap = max(4, int(caps.get("reference_headings", 24)))
            entry_cap = max(2, int(caps.get("reference_entries", 12)))
            shown_headings = headings[:heading_cap]
            shown_entries = entries[:entry_cap]
            heading_index = [
                index
                for index, block in enumerate(blocks)
                if block.get("kind") == "heading"
            ][:heading_cap]
            entry_index = [
                index
                for index, block in enumerate(blocks)
                if block.get("kind") in {"paragraph", "list"}
            ][:entry_cap]
            pages.append(
                PagePlan(
                    str(len(pages) + 1),
                    "reference",
                    "reference",
                    item_id,
                    [
                        MoveSpec(
                            "reference",
                            {
                                "headings": shown_headings,
                                "entries": [
                                    str(block.get("text") or "")
                                    for block in shown_entries
                                ],
                                "total_entries": len(entries),
                                "headings_total": len(headings),
                                "printed": sorted({*heading_index, *entry_index}),
                            },
                            {
                                "kind": "section",
                                "code": "reference-index",
                                "params": {
                                    "item": item_id,
                                    "headings": len(headings),
                                    "entries": len(entries),
                                },
                            },
                        )
                    ],
                )
            )
            continue
        # The recipe decides which stories carry a picture; the material still decides whether
        # the picture can fill a measure.
        wanted = intent.pictures != "none" and (
            intent.pictures == "one-per-story" or item_id in lead_ids
        )
        total = len(blocks_of(item))
        first = True
        start = 0
        field_at: int | None = None
        field_done = False  # one colour field per edition, on the story the intent names
        if total == 0:
            pages.append(
                PagePlan(str(len(pages) + 1), "opening", "opening", item_id, [])
            )
            continue
        while start < total:
            role = "opening" if first else "continuation"
            # A page that overran in the last render keeps its own smaller capacity. The
            # first page of a story is its opening; the rest are continuations.
            take = min(tight.get((item_id, start), caps[role]), total - start)
            # The move and the candidate share one condition: the field prints a whole
            # block, and the story is long enough to earn the gesture.
            if (
                not field_done
                and field_at is None
                and item_id == intent.turn
                and profile(item).can_turn
            ):
                boundary = _field_boundary(item, start, take, total)
                if boundary is not None:
                    take, field_at = boundary
            take = max(1, take)
            moves: list[MoveSpec] = []
            if first:
                # The recipe decides the lead budget; the opening story is simply the first
                # of them, which keeps an unset recipe identical to the old behaviour.
                lead = item_id in lead_ids
                moves.append(
                    MoveSpec(
                        "display",
                        {"scale": 1.0 if lead else 0.62, "per_line": 17 if lead else 24},
                        {
                            "kind": "page",
                            "code": "story-opens",
                            "params": {"item": item_id},
                        },
                    )
                )
                pictures = profile(item).pictures
                if wanted and item_id == intent.strip and profile(item).can_strip:
                    moves.append(
                        MoveSpec(
                            "strip",
                            {"count": 2, "cap": round(0.8 * plate_scale, 3)},
                            {
                                "kind": "gesture",
                                "code": "strip-two-pictures",
                                "params": {"pictures": pictures},
                            },
                        )
                    )
                elif wanted:
                    cap = (1.0 if lead else 0.55) * plate_scale
                    moves.append(
                        MoveSpec(
                            "plate",
                            {"cap": round(cap, 3)},
                            {
                                "kind": "gesture",
                                "code": "plate-one-picture",
                                "params": {"pictures": pictures},
                            },
                        )
                    )
            else:
                moves.append(MoveSpec("runner", {"scale": 0.3}))
            if start == field_at:
                moves.append(
                    MoveSpec(
                        "turn",
                        {"index": start},
                        {
                            "kind": "gesture",
                            "code": "turn-whole-block",
                            "params": {"item": item_id, "block": start + 1},
                        },
                    )
                )
                # The field printed the block; the columns start at the next one.
                remaining = max(0, take - 1)
                if remaining:
                    moves.append(
                        MoveSpec("columns", {"start": start + 1, "count": remaining})
                    )
                field_at = None
                field_done = True
            else:
                moves.append(
                    MoveSpec(
                        "columns",
                        {
                            "start": start,
                            "count": take,
                            "drop": first,
                            "body": dense.get((item_id, start), 100) / 100,
                        },
                    )
                )
            pages.append(
                PagePlan(str(len(pages) + 1), "opening" if first else "continuation",
                         role, item_id, moves, start=start)
            )
            start += take
            first = False
        spent[item.source] = spent.get(item.source, 0) + sum(
            1 for page in pages if page.item_id == item_id
        )
    if pointers:
        pages.append(
            PagePlan(
                "0",
                "rest",
                "rest",
                None,
                [
                    MoveSpec(
                        "rest",
                        {
                            "rows": [
                                {
                                    "item": item_id,
                                    "title": _title(items[item_id]),
                                    "blocks": len(blocks_of(items[item_id])),
                                    "code": code,
                                    "url": items[item_id].url,
                                }
                                for item_id, code in pointers.items()
                            ],
                            "budget": intent.page_budget,
                        },
                        {
                            "kind": "section",
                            "code": "paper-budget",
                            "params": {
                                "pages": intent.page_budget,
                                "pointers": len(pointers),
                            },
                        },
                    )
                ],
            )
        )
        intent.pointered = pointers
    return pages


def _contents_pages(
    intent: Intent, items: dict[str, Item], pages: list[PagePlan], rows: int
) -> list[PagePlan]:
    """A contents page lists every story. More stories means more contents pages.

    The page also carries the edition's shape, because a list of titles is a menu: which
    story leads, and which stories the paper held instead of printing.
    """
    starts = {page.item_id: page.folio for page in reversed(pages) if page.item_id}
    entries = [
        {
            "folio": starts.get(item_id, ""),
            "title": _title(items[item_id]),
            "deck": _deck(items[item_id]),
            "blocks": len(blocks_of(items[item_id])),
            "pictures": len(_images(items[item_id])),
            # The badge must be true. It marks the story the reader meets first, which is
            # the edition's first item — not `intent.opening`, which this recipe can set to
            # a story that prints on a later page (see the two-opening finding in
            # docs/e2-probe.md). Marking any other row tells the reader something false.
            "lead": item_id == intent.order[0],
        }
        for item_id in intent.order
    ]
    held = [
        {"title": _title(items[item_id]), "code": code, "url": items[item_id].url}
        for item_id, code in intent.pointered.items()
    ]
    if not entries:
        return []
    out: list[PagePlan] = []
    for offset in range(0, len(entries), rows):
        chunk = entries[offset : offset + rows]
        out.append(
            PagePlan(
                str(len(out) + 1),
                "contents",
                "contents",
                None,
                [
                    MoveSpec(
                        "contents",
                        {
                            "rows": chunk,
                            "from": offset + 1,
                            "total": len(entries),
                            "stories": len(entries),
                            "blocks": sum(entry["blocks"] for entry in entries),
                            "pictures": sum(entry["pictures"] for entry in entries),
                            "lead": starts.get(intent.opening, ""),
                            # Only the last contents page names the holds, so the reader is
                            # told once, after the whole list.
                            "held": held if offset + len(chunk) >= len(entries) else [],
                        },
                        {
                            "kind": "page",
                            "code": "contents-lists-every-story",
                            "params": {
                                "from": offset + 1,
                                "to": offset + len(chunk),
                                "total": len(entries),
                                "leads": intent.opening,
                                "held": len(held),
                            },
                        },
                    )
                ],
            )
        )
    return out


def _briefs_pages(
    intent: Intent,
    items: dict[str, Item],
    body: list[PagePlan],
    rows: int,
    lead: int,
    shift: int,
) -> list[PagePlan]:
    """Briefs: a pointer row per teased story, with the page its full text starts on.

    A briefs page placed before the features moves every teased story's folio by the number of
    briefs pages; when the briefs section is last, nothing moves. `shift` says which, and the
    page count is fixed before the rows are filled, so a pointer cannot drift.
    """
    teased = intent.order[lead:][: intent.briefs]
    if not teased:
        return []
    starts = {page.item_id: int(page.folio) for page in reversed(body) if page.item_id}
    out: list[PagePlan] = []
    for offset in range(0, len(teased), rows):
        chunk = teased[offset : offset + rows]
        entries = [
            {
                "item": item_id,
                "title": _title(items[item_id]),
                "deck": _deck(items[item_id]),
                "folio": str(starts[item_id] + shift),
                "pictures": len(_images(items[item_id])),
                "blocks": len(blocks_of(items[item_id])),
            }
            for item_id in chunk
        ]
        out.append(
            PagePlan(
                "0",
                "briefs",
                "briefs",
                None,
                [
                    MoveSpec(
                        "briefs",
                        {
                            "rows": entries,
                            "from": offset + 1,
                            "total": len(teased),
                        },
                        {
                            "kind": "page",
                            "code": "briefs-pointers",
                            "params": {
                                "from": offset + 1,
                                "to": offset + len(entries),
                                "total": len(teased),
                            },
                        },
                    )
                ],
            )
        )
    return out


def compose(
    intent: Intent,
    items: dict[str, Item],
    fmt: Format,
    caps: dict[str, int],
    tight: dict[tuple[str, int], int] | None = None,
    dense: dict[tuple[str, int], int] | None = None,
    *,
    contents: str = "front",
) -> Edition:
    """Intent + format + capacity -> pages.

    `contents` is a placement, not a boolean: `front` (a contents page before the lead),
    `back` (an index after the last story) or `none`. The lead-first sequence needs a
    navigation surface that is not page one; that is what `back` is for.
    """
    if contents not in {"front", "back", "none"}:
        raise ValueError(f"contents must be front, back or none, not {contents!r}")
    rows = max(1, int(caps.get("contents", fmt.rows_for_contents)))
    body = paginate(intent, items, caps, tight, dense)
    # Briefs come after the lead section, or after the features when the recipe says so.
    lead = min(max(1, intent.lead_stories), len(intent.order))
    briefs: list[PagePlan] = []
    if "briefs" in intent.sections and intent.briefs > 0:
        sections = list(intent.sections)
        at_end = sections.index("briefs") == len(sections) - 1
        teased = min(intent.briefs, max(0, len(intent.order) - lead))
        brief_rows = max(1, int(caps.get("briefs", rows)))
        pages_needed = -(-teased // brief_rows) if teased else 0
        briefs = _briefs_pages(
            intent,
            items,
            body,
            brief_rows,
            lead,
            shift=0 if at_end else pages_needed,
        )
        if briefs and at_end:
            body = body + briefs
        elif briefs:
            cut = 0
            for index, page in enumerate(body):
                if page.item_id in set(intent.order[:lead]):
                    cut = index + 1
            body = body[:cut] + briefs + body[cut:]
    if contents == "none":
        for index, page in enumerate(body):
            page.folio = str(index + 1)
        return Edition(
            intent=intent,
            format=fmt.name,
            pages=body,
            ledger=Ledger(
                stories=[], missing_blocks=[], duplicate_blocks=[], duplicate_pictures=[]
            ),
        )
    if contents == "front":
        # A story's page number is its body folio shifted by the number of contents pages.
        contents_pages = -(-len(intent.order) // rows)
        for index, page in enumerate(body):
            page.folio = str(index + contents_pages + 1)
            # A briefs pointer is a page number too, so it moves with the same shift.
            if page.page == "briefs":
                for row in page.moves[0].params["rows"]:
                    row["folio"] = str(int(row["folio"]) + contents_pages)
        pages = _contents_pages(intent, items, body, rows) + body
    else:
        for index, page in enumerate(body):
            page.folio = str(index + 1)
        pages = body + _contents_pages(intent, items, body, rows)
    for index, page in enumerate(pages):
        page.folio = str(index + 1)
    return Edition(
        intent=intent,
        format=fmt.name,
        pages=pages,
        ledger=Ledger(
            stories=[], missing_blocks=[], duplicate_blocks=[], duplicate_pictures=[]
        ),
    )


# --------------------------------------------------------------------- ledger

# A strip prints two pictures side by side; a plate prints one at a scale the story earns.
# No other gesture carries a picture, so these are the whole budget the page model has.
PICTURE_CAPACITY = {"strip": 2, "plate": 1}


def _picture_gesture(pages: list[PagePlan], item_id: str) -> tuple[str | None, int]:
    """The gesture that printed this story's pictures, and how many it can carry."""
    for page in pages:
        if page.item_id != item_id:
            continue
        for move in page.moves:
            capacity = PICTURE_CAPACITY.get(move.kind)
            if capacity is not None:
                return move.kind, capacity
    return None, 0


def _pictures_would_print(index: int) -> list[str]:
    """Gestures that would have printed this picture. An empty list is a result."""
    return [kind for kind, capacity in PICTURE_CAPACITY.items() if index < capacity]


def ledger_for(edition: Edition, items: dict[str, Item]) -> Ledger:
    """Check that every block printed once, in emission order, and report every picture.

    Order is part of completeness: a complete set of blocks in the wrong order is a
    different edition. `printed` is kept in the order the page emitted it, never sorted,
    so a reversed page cannot hide behind a tidy list.
    """
    stories: list[dict] = []
    missing: list[dict] = []
    duplicates: list[dict] = []
    picture_dupes: list[dict] = []
    for item_id in edition.intent.order:
        item = items[item_id]
        total = len(blocks_of(item))
        printed: list[int] = []
        folios: list[str] = []
        images: list[int] = []
        for page in edition.pages:
            if page.item_id != item_id:
                continue
            folios.append(page.folio)
            printed.extend(page.printed)
            images.extend(page.pictures)
        seen: set[int] = set()
        for index in printed:
            if index in seen:
                duplicates.append({"item": item_id, "block": index + 1})
            seen.add(index)
        pointered_code = edition.intent.pointered.get(item_id)
        pointered = pointered_code is not None
        is_ref = item_id in edition.intent.references or pointered
        for index in range(total):
            if index not in seen and not is_ref:
                missing.append({"item": item_id, "block": index + 1})
        picture_dupes.extend(
            {"item": item_id, "picture": index + 1}
            for index in sorted({p for p in images if images.count(p) > 1})
        )
        summarised = (
            [index for index in range(total) if index not in seen]
            if is_ref
            else []
        )
        # The page gesture decides how many pictures a story could print, so it is the only
        # honest source for why the rest did not: name it, its capacity, and any gesture
        # that would have printed the picture.
        gesture, budget = _picture_gesture(edition.pages, item_id)
        printed_pictures = sorted(set(images))
        stories.append(
            {
                "item": item_id,
                "title": _title(item),
                "folios": folios,
                "kind": (
                    "pointer"
                    if pointered
                    else ("reference" if item_id in edition.intent.references else "story")
                ),
                "blocks_total": total,
                "blocks_printed": len(seen),
                "blocks_summarised": len(summarised),
                "summarised_code": (
                    pointered_code
                    if pointered
                    else ("reference-index" if summarised else None)
                ),
                "printed_order": printed == sorted(printed),
                "first_block": printed[0] + 1 if printed else None,
                "last_block": printed[-1] + 1 if printed else None,
                "pictures_total": len(_images(item)),
                "pictures_printed": len(set(images)),
                "pictures": sorted(set(images)),
                "pictures_unprinted": [
                    {
                        "picture": index + 1,
                        "code": "beyond-the-picture-budget",
                        "params": {
                            "item": item_id,
                            "picture": index + 1,
                            "policy": edition.intent.pictures,
                            "gesture": gesture,
                            "budget": budget,
                            "printed": printed_pictures,
                            "would_print": _pictures_would_print(index),
                        },
                    }
                    for index in range(len(_images(item)))
                    if index not in set(images)
                ],
            }
        )
    return Ledger(
        stories=stories,
        missing_blocks=missing,
        duplicate_blocks=duplicates,
        duplicate_pictures=picture_dupes,
    )


def _placed(edition: Edition) -> dict:
    """Which gestures the composition actually drew, by kind.

    An intent can name a gesture the material or the fit pass could not place. Recording
    `placed` keeps that distinction visible instead of letting the intent imply a page.
    """
    codes = {reason.get("code") for page in edition.pages for reason in page.reasons}
    return {
        "plate": bool(codes & {"plate-one-picture"}),
        "strip": "strip-two-pictures" in codes,
        "turn": "turn-whole-block" in codes,
    }


def resolve(
    intent: Intent,
    items: dict[str, Item],
    fmt: Format,
    caps: dict[str, int] | None = None,
    tight: dict[tuple[str, int], int] | None = None,
    dense: dict[tuple[str, int], int] | None = None,
    *,
    contents: str = "front",
) -> Edition:
    """Compose, render, and account. The ledger is checked here, not in a test."""
    edition = compose(
        intent, items, fmt, caps or caps_for(fmt), tight, dense, contents=contents
    )
    render(edition, items, fmt)
    edition.ledger = ledger_for(edition, items)
    edition.intent.placed = _placed(edition)
    if not edition.ledger.complete:
        problems = {
            "missing": edition.ledger.missing_blocks[:4],
            "repeated": edition.ledger.duplicate_blocks[:4],
            "out_of_order": [
                story["item"] for story in edition.ledger.stories
                if not story["printed_order"]
            ][:4],
        }
        raise ValueError(f"composition did not print the material: {problems}")
    return edition
