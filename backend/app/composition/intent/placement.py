"""One item placed: its pieces found, its rows placed, its pages folded and stated.

`build_intent` composes an edition of one item. Everything that is a fact about *one item* — which
of its blocks print, what each costs, the devices chosen from it, the pages those rows make, the
folds and holds those pages earn, and the head each page prints — is `place_item`. What is left in
`build_intent` is the edition: which item opens it, the close page, the accounting across items, and
the contract itself.

Extracted unmoved (TASK-DK0291 phase 1): the body is the one `build_intent` ran, and the suite is
the oracle. The edition loop that follows calls it once per item.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

from app.composition.intent import furniture
from app.composition.intent.boundaries import split_at_boundaries
from app.composition.intent.devices import BlockRange, Device, figure, quote
from app.composition.intent.folding import earn_pages, stated_pages
from app.composition.intent.geometry import PageBox, box
from app.composition.intent.heads import head_rule, head_words, page_heads
from app.composition.intent.holds import holds
from app.composition.intent.pagination import (
    Fitted,
    Item,
    paginate,
    relocated,
    renumbered,
)
from app.composition.intent.placements import (
    OwnerKey,
    OwnerRow,
    Page,
    owner_rows,
)
from app.composition.intent.segments import Exclusion, Segmentation, segment
from app.composition.intent.terms import Finding, Reason
from app.composition.stance.measure import derive_body_grid

#: The share of a page's room below which its foot is not conspicuous (TASK-DK0271, ADR-0064).
#: A stated short page is a decision; a silent one is the defect this threshold finds.
SHORT_SHARE: Final[float] = 0.15


def short_pages(
    pages: Sequence[Any],
    *,
    box: PageBox,
    roles: Sequence[str],
    offset: int,
    by_block: Mapping[int, Item],
) -> tuple[Finding, ...]:
    """The pages whose foot the material could not fill, each with the numbers that say so.

    `SHORT_SHARE` decides only which feet are *conspicuous*: a page states the record because a
    reviewer would see the hole, not because a percentage was missed. `why` is the break's own
    code, and `next` is the row that did not fit, so the claim can be checked rather than believed.
    """
    rows: list[Finding] = []
    numbered = {page.number: page for page in pages}
    for page in pages:
        room = furniture.room(box, offset + page.number, roles)
        free = room - page.used_px
        if page.used_px <= 0 or free < room * SHORT_SHARE:
            continue
        following = numbered.get(page.number + 1)
        first = by_block.get(following.blocks[0]) if following and following.blocks else None
        # The four-step order (`ADR-0071` amendment 01 §3), asked in order and answered with the
        # step that was reached. A hole is not a licence for a device: a device is step 3 and only
        # when it has a job, so this pass never places one.
        params: dict[str, Any] = {
            "page": page.number,
            "used_px": round(page.used_px, 1),
            "capacity_px": round(room, 1),
            "free_px": round(free, 1),
            "share": round(free / room, 3),
            "why": page.reason.code,
            "next": None
            if first is None
            else {
                "block": first.block,
                "kind": first.kind,
                "height_px": round(first.height, 1),
            },
        }
        params["step"] = _step_code(page, first, free).split(".")[1]
        params["step_code"] = _step_code(page, first, free)
        rows.append(Finding("page.short-for-material", params))
    return tuple(rows)


def _step_code(page: Any, first: Item | None, free: float) -> str:
    """Which of the four steps this hole reached (`ADR-0071` amendment 01 §3).

    **Step 1** (lay it out better) leaves nothing to say: the paginator already filled the page
    with what fit, and a column that is short by a block is the page's measure, not a decision.
    **Step 2** is the next story's opening: today the page cannot take it, because a page's ranges
    index one item's body (`Page.item`) and a page of two stories is a model this planner does not
    have. So the record states what the opening needed and what the room was — the number that
    makes the missing step visible instead of silent. **Step 3** (a device) is never used to fill a
    hole: a repeat needs a job. **Step 4** is the honest one: the material is spent, and the page
    says so.
    """
    if first is not None and page.reason.code != "break.source-exhausted":
        return "page.next-story-refused"
    return "page.paced-short"


def grid_of(page_box: PageBox, sequence: Any) -> PageBox:
    """The box with the stance's column grid, when the edition is set in one (TASK-DK0298).

    `columns_body` is tried in the stance's order and the first count whose column clears
    `characters_multi` wins — `derive_body_grid` is the one author of that rule and the plan
    states it. A caller with no sequence has no stance, so its body is one column of the box's
    own measure: every such plan keeps the pages it printed.
    """
    voice = None if sequence is None else sequence.voice
    if voice is None:
        return page_box
    counts = (1,) if page_box.format == "phone" else voice.measure.columns
    body_px = voice.scale.size("body")
    grid = derive_body_grid(
        voice.measure, content_w=page_box.content_w, body_px=body_px, counts=counts
    )
    # A page that takes one column draws the stance's measure, which is narrower than the box:
    # it is the same trial with one count, so the two can never disagree.
    wide = derive_body_grid(
        voice.measure, content_w=page_box.content_w, body_px=body_px, counts=(1,)
    )
    return replace(
        page_box,
        columns=grid.columns,
        gutter=grid.gutter,
        measure_w=wide.column_w,
        body_px=body_px,
        # The stance's own numbers travel with the box, because `furniture.page_grid` must choose
        # a page's column count per role and state the stance's band — not a second copy of it.
        counts_multi=tuple(counts),
        rule_multi=voice.measure.characters_multi,
        rule_single=voice.measure.characters,
        head_steps=tuple(
            (name, voice.scale.size(name), voice.scale.leading(name))
            for name in furniture.HEAD_MEASURE_STEPS
        ),
        # The dateline's line, at the step it prints in: the crown is the nameplate **and** this,
        # and a page that omits it is short by exactly one caption line (`TASK-DK0347`).
        dateline_px=voice.scale.size("caption") * voice.scale.leading("caption"),
    )


@dataclass(frozen=True)
class Placed:
    """One item as placed: everything a page needs, and nothing about the edition."""

    box: PageBox
    body: Sequence[Mapping[str, Any]]
    found: Segmentation
    owner: Mapping[OwnerKey, OwnerRow]
    printable: Sequence[Item]
    exclusions: tuple[Exclusion, ...]
    figure: Device
    quote: Device
    pages: tuple[Fitted, ...]
    findings: tuple[Finding, ...]
    heads: Mapping[int, tuple[bool, tuple[str, str, str]]]
    deferred: frozenset[int]
    first_printed: int
    shapes: Mapping[int, tuple[int, int]]
    envelope: Mapping[str, Any]
    profile: Any


def place_item(
    envelope: Mapping[str, Any],
    body: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    lead_index: int,
    material: Mapping[str, Any],
    *,
    shape: str = "a4",
    heights: Mapping[str, Mapping[int, float]] | None = None,
    image_shapes: Mapping[str, Mapping[int, tuple[int, int]]]
    | Mapping[int, tuple[int, int]]
    | None = None,
    device_heights: Mapping[str, float] | None = None,
    rendered_pages: Mapping[str, float] | None = None,
    roles: Sequence[str] = (),
    sequence: Any = None,
    offset: int = 0,
) -> Placed:
    """Place one item's rows on pages and state them. The edition is `build_intent`'s job."""
    # Contract-local helpers, imported here because `contract` imports this module: one-way arrow.
    from app.composition.intent.contract import (
        MEDIA_KINDS,
        ContractError,
        _identity_block,
        _page_segment,
        _paragraphs,
        _runs,
        _story_key,
        _with_devices,
        _with_height,
        collapses_into_next,
        page_items,
    )
    from app.composition.intent.profile import profile_material

    # A media item's text is its description, and a description is optional: with no paragraph it
    # still places, as a row carrying its title and its art — and with no art too, as the title row
    # (`TASK-DK0305`). Anything else with no paragraph has nothing to print, which is the refusal
    # this guard was written for.
    if (
        not _paragraphs(body)
        and not any(block.get("kind") == "image" for block in body)
        and str(envelope.get("kind") or "") not in MEDIA_KINDS
    ):
        raise ContractError(f"item {envelope.get('id')!r} has no paragraph blocks to print")
    lead_profile = profile_material(material)[str(envelope.get("id"))]

    # The keyed form: this item's measured heights, or its estimate (`build_intent` adapts a flat
    # map once, at the top, so no layer below asks which form it was handed).
    heights_by_block = (heights or {}).get(str(envelope.get("id")))

    page_box = grid_of(box(shape), sequence)
    # A measured height is the height the page drew: the same unit the estimate now states (the
    # drawn column), so it enters unconverted. The conversion this used to need was the second
    # correction over one mistake (TASK-DK0321).
    # One payload is not one story: find the pieces first, then place what prints.
    # Shapes may arrive per item (from a DOM measurement) or flat (from a test). Normalise once.
    shapes_for_item: Mapping[int, tuple[int, int]] = {}
    if image_shapes:
        if all(isinstance(key, str) for key in image_shapes):
            shapes_for_item = dict(image_shapes.get(str(envelope["id"]), {}))  # type: ignore[arg-type]
        else:
            shapes_for_item = dict(image_shapes)  # type: ignore[arg-type]
    found = segment(
        body,
        item_title=str(envelope.get("title") or ""),
        other_titles=[
            (str(other["id"]), str(other.get("title") or ""))
            for position, other in enumerate(items)
            if position != lead_index
        ],
        image_shapes=shapes_for_item,
        page_h=page_box.page_h,
        content_w=page_box.content_w,
    )
    exclusions = tuple(replace(row, item=str(envelope.get("id"))) for row in found.excluded())
    excluded = {index for row in exclusions for index in row.blocks}
    # One call, two views: what prints, and what every block costs (a second call to `page_items`
    # would be a second author for one list).
    paged = page_items(body, page_box, heights_by_block, shapes_for_item)
    by_block: dict[int, Item] = {item.block: item for item in paged}
    printable = [item for item in paged if item.block not in excluded]
    # A section mark that introduces the next piece keeps with it: the paginator may not end a
    # page on one (`Item.keep_with_next`). One rule for "this mark is a lead-in", the same one
    # that decides it prints no opener of its own.
    lead_in = {
        row.start
        for position, row in enumerate(found.segments)
        if collapses_into_next(found.segments, position)
    }
    if lead_in:
        printable = [
            replace(item, keep_with_next=True) if item.block in lead_in else item
            for item in printable
        ]
    if not printable:
        raise ContractError("every block was excluded: there is nothing to print, which is no page")
    this_item = str(envelope.get("id"))
    # Keyed `(item, block)`: a page may hold the next story's opening, and a block index alone then
    # names two stories' material (TASK-DK0341). The map is the fact; every reader below works on
    # one item's pages, so it is narrowed once (this line) and never by a reader of its own.
    owner = {
        (this_item, index): _story_key(row, lead_title=str(envelope.get("title") or ""))
        for row in found.segments
        for index in row.blocks
    }
    mine = owner_rows(owner, this_item)
    heights_by_block = {item.block: item.height for item in paged}
    # A display repeat is chosen from the blocks that print, before any page is cut: its
    # choice must not depend on where a page break falls. Then it is placed as a block, so the
    # page that carries it pays for it. Choosing it afterwards (`shown`, the pages' ranges) is
    # how a 125px pull quote came to print on a page that had no room for one.
    spans = [BlockRange(item.block, item.block + 1) for item in printable]
    chosen_figure = _with_height(figure(body, spans), "figure", page_box, device_heights)
    claimed = (
        {chosen_figure.payload.range.start}
        if chosen_figure.used and chosen_figure.payload
        else set()
    )
    chosen_quote = _with_height(
        quote(
            lead_profile,
            item=str(envelope.get("id")),
            body=body,
            spans=spans,
            claimed=claimed,
        ),
        "pull_quote",
        page_box,
        device_heights,
    )
    fit = paginate(
        _with_devices(printable, {"figure": chosen_figure, "pull_quote": chosen_quote}),
        page_box,
        roles=roles,
        owner=mine,
        offset=offset,
    )
    # A boundary inside a page starts a new page, and the page numbers move with it: the findings
    # are renamed here, so a record written before the split names the page the artifact prints.
    split = split_at_boundaries(
        fit.pages,
        owner=mine,
        heights=heights_by_block,
        box=page_box,
        findings=fit.findings,
        roles=roles,
        offset=offset,
    )
    # A boundary does not buy a sheet: fold or hold what cannot fill one, and decide a fold on the
    # height the browser drew for this candidate (`rendered_pages`). The pages are stated as they
    # will print first, keyed by number, because a height is evidence only for the page it measured
    # (Q47 #1): the key binds the material, the fragments, the devices, the role and the furniture.
    #
    # The head rule is a function of a page's **blocks**, never of its number: a fold renumbers, and
    # a head looked up by number is the removed page's (Q108 §1). The cut pages are stated first so
    # a fold candidate has somewhere to start; `PageIdentity.merged_with` recomputes it over the
    # merged rows, and the finished pages below are stated again from the blocks they hold.
    envelope_deck = str(envelope.get("deck") or "")

    def piece_of(blocks: Sequence[int]) -> Any:
        """The piece these blocks open: the page's own material, never the page's number."""
        return _page_segment(found, _identity_block(found, blocks, body))

    def runs_of(blocks: Sequence[int]) -> tuple[tuple[int, int], ...]:
        return tuple((run.start, run.end) for run in _runs(blocks))

    rule = head_rule(
        body=body,
        piece_of=piece_of,
        deck=envelope_deck,
        byline=str(envelope.get("byline") or ""),
    )

    def heads_for(pages: Sequence[Any]) -> dict[int, tuple[bool, tuple[str, str, str]]]:
        """Each page's head, and whether it opens its piece, from the blocks that page holds."""
        return page_heads(
            pages, rule=rule, piece_of=piece_of, runs_of=runs_of, body=body, roles=roles
        )

    stated = stated_pages(
        split,
        body=body,
        starts=frozenset(row.start for row in found.segments),
        box=page_box,
        heads=heads_for(split.pages),
        head_of=rule,
        roles=roles,
    )
    earned = earn_pages(
        split,
        owner=mine,
        box=page_box,
        rendered_pages=rendered_pages,
        page_identities=stated,
        roles=roles,
        offset=offset,
    )
    # A continuation's two pages are the pages its block prints on, resolved against the finished
    # artifact: a boundary split can move one half without the other, and a shifted page number
    # would then name a page the paragraph is not on.
    relocated_findings = relocated(earned.findings, earned.pages)
    fitted = earned.pages
    # The head of the **finished** page: the fold has merged, removed and renumbered, and a head
    # is a fact about the blocks the page now holds (Q108 §1).
    final_heads = heads_for(fitted)
    # Held pages: the blocks are out of the paper, so they are exclusions with a reason — decided
    # against the pages that print, so a block the fold kept elsewhere is never held as well.
    page_findings, held = holds(relocated_findings, fitted)
    # ADR-0064: a page may end short, and must say why. Stated on the **finished** pages, after the
    # boundary cut and the fold: a record written before them names a page that does not print
    # (TASK-DK0271). It is the statement, never a fill target — the room it could not use, the
    # room there was, and the break that ended it, so a reviewer can check the claim.
    page_findings = (
        *page_findings,
        *short_pages(fitted, box=page_box, roles=roles, offset=offset, by_block=by_block),
    )
    held_blocks = sorted(held)
    if held_blocks:
        exclusions = exclusions + tuple(
            Exclusion(
                # A block's identity is its item and its number (TASK-DK0301): a held block
                # with no item is a block any story could claim, and the check reads it against
                # the lead's body, so `item-09`'s tail came back as `item-12`'s (TASK-DK0300).
                item=str(envelope.get("id")),
                kind=str(getattr(found.owner(block), "kind", "other")),
                start=block,
                end=block + 1,
                reason=Reason(
                    "exclusion",
                    "segment.held",
                    {
                        "block": block,
                        "why": "furniture thinner than a page, with no page of its kind to join",
                    },
                ),
                # A held page is cross-edition accounting, not a boundary inside one item's
                # text (Q84): the evidence is the holding, and it carries the surviving word.
                evidence=Reason("exclusion", "segment.held", {"block": block}),
            )
            for block in held_blocks
        )
        excluded = excluded | set(held_blocks)

    # A page whose picture the paginator deferred prints without it: both finding lists name the
    # same code, so one comprehension reads them together rather than two copies of one rule.
    deferred = {
        int(finding.params["block"])
        for finding in (*fit.findings, *page_findings)
        if finding.code == "pagination.picture-deferred" and "block" in finding.params
    }
    first_printed = printable[0].block
    return Placed(
        box=page_box,
        body=body,
        found=found,
        owner=owner,
        printable=printable,
        exclusions=exclusions,
        figure=chosen_figure,
        quote=chosen_quote,
        pages=fitted,
        findings=page_findings,
        heads=final_heads,
        deferred=frozenset(deferred),
        first_printed=first_printed,
        shapes=shapes_for_item,
        envelope=envelope,
        profile=lead_profile,
    )


def pages_of(
    placed: Placed,
    *,
    offset: int,
    sequence: Any,
    proposed: str | None,
) -> tuple[list[Any], list[Finding]]:
    """One item's pages as the plan prints them, numbered after `offset`, and their records.

    The per-item half of the edition: a page's role, head and identity come from the item's own
    pages, so an edition of several items is a matter of numbering these and appending them. A
    page's number is `offset + its number in this item`, so `Page.number` and every record
    that names a page are the edition's — the item's own records arrive here too, renumbered
    once, rather than being appended where they were written (TASK-DK0300).
    """
    from app.composition.intent.archetypes import page_material
    from app.composition.intent.contract import (
        Page,
        _identity_block,
        _page_identity,
        _page_role,
        _page_segment,
        _paragraph_ranges,
        _pictures_in,
        _runs,
        redundant_opener,
        segment_index,
    )
    from app.composition.intent.heads import prints_the_deck
    from app.composition.intent.segments import own_title

    found = placed.found
    body, envelope = placed.body, placed.envelope
    fitted, deferred = placed.pages, set(placed.deferred)
    pages: list[Page] = []
    # The unit's pages as the edition numbers them: a record's two pages are resolved against
    # these, never against the item's own count from one (TASK-DK0300).
    printed: list[Fitted] = []
    for page in fitted:
        # The edition's number, not the item's: a role is `role_for(page number)`, and page 2 of an
        # edition is a reading page however early it falls inside its item. The unit's own number
        # still keys the heads, which were stated per unit.
        local = page.number
        page = replace(page, number=offset + local)
        printed.append(page)
        runs = _runs(page.blocks)
        # Whether this page begins the piece it prints, from the heads stated per unit: the front's
        # head, the deck and the byline are drawn on it, so the role it carries is decided here too
        # (`_page_role`), rather than from the block index the page happens to hold.
        opens, head = placed.heads[local]
        # The page the sequence's proposal was made for: the **first** page of the unit that placed
        # the item, when the piece begins there. A piece can begin twice inside one unit (`opens`
        # is a fact about the blocks a page holds — the phone's lead states it on pages 1 and 6),
        # and only the first of those is the page the proposal belongs to: a second "front" on
        # page six is the page-two defect moved down the paper (TASK-DK0347).
        carries = bool(opens) and local == 1
        # The page's **own** material decides its role (Q90 §1). The proposal reaches only the page
        # that opens the item it was made for; every other page of that item is a continuation,
        # and a continuation is a reading page. A proposal this page cannot carry falls back to
        # `reading` with `page.refused` naming what it wanted and what this page had.
        role, earned, refused = _page_role(
            page,
            page_material(
                placed.profile,
                body,
                tuple((run.start, run.end) for run in runs),
                placed.box,
            ),
            sequence,
            proposed,
            opens=carries,
        )
        span = BlockRange(page.blocks[0], page.blocks[-1] + 1)
        identity_block = _identity_block(found, page.blocks, body)
        # The words the page **draws**, not the item's words: a page that opens a piece mid-edition
        # prints a title and no deck or byline, because the front page is the one region the
        # renderer draws those for (`heads.head_words`). Stating them anyway made the contract
        # declare words the drawing does not carry, and the measured round could not bind the page
        # (TASK-DK0299).
        if head is not None:
            head = head_words(*head, opens=bool(opens), lead=role == "front")
        pages.append(
            Page(
                number=page.number,
                role=role,
                item=str(placed.envelope.get("id")),
                refused=refused,
                proposed=proposed if carries else None,
                earned=earned,
                opens=opens,
                head=head,
                reason=page.reason,
                blocks=tuple(page.blocks),
                ranges=runs,
                passages=tuple(passage for run in runs for passage in _paragraph_ranges(body, run)),
                pictures=tuple(url for run in runs for url in _pictures_in(body, run)),
                picture_boxes=page.pictures,
                deferred_blocks=tuple(block for block in page.blocks if block in deferred),
                repeats=page.repeats,
                jump_head=None
                if page.number == 1
                else f"continued from page {page.number - 1} · block {span.start}",
                used_px=page.used_px,
                overflow_px=page.overflow_px,
                shrunk=page.shrunk,
                segment=_page_segment(found, identity_block),
                identity_block=identity_block,
                identity=_page_identity(found, page.blocks),
            )
        )
    # A page that prints two pieces of material says so, with the blocks each one owns. The
    # reader meets the second one at its opener, not under the first one's name.
    mixed = [
        Finding(
            "identity.mixed",
            {
                "page": page.number,
                "first_block": page.identity_block,
                "titles": [
                    {"title": own_title(row), "start": row.start, "end": row.end}
                    for row in page.identity
                ],
            },
        )
        for page in pages
        if len(page.identity) > 1
    ]
    # Two openers in a row say one thing twice: a section mark that the next piece follows at
    # once prints no opener of its own, and the collapse is recorded.
    repeated_opener = [
        Finding(
            "opener.repeated",
            {
                "page": page.number,
                "block": piece.start,
                "title": own_title(piece),
                "kept": own_title(found.segments[segment_index(found, piece) + 1]),
            },
        )
        for page in pages
        for piece in page.identity[1:]
        if redundant_opener(found.segments, segment_index(found, piece))
    ]
    # The front page's deck against its own rows: a sentence the page already prints as a note
    # is not printed twice. The note keeps its place in the reading flow; the deck, which is a
    # label the page would borrow for the story, is what gives way.
    repeated_deck = [
        Finding(
            "deck.repeated-in-note",
            {
                "page": page.number,
                "block": block,
                "chars": len(str(envelope.get("deck") or "")),
                "why": "the page already prints this sentence as a note; a credit is not a deck",
            },
        )
        for page in pages
        if page.role == "front"
        for block in [
            next(
                (
                    index
                    for span in page.ranges
                    for index in range(span.start, span.end)
                    if prints_the_deck(
                        str(envelope.get("deck") or ""),
                        body[index].get("kind"),
                        body[index].get("text"),
                    )
                ),
                None,
            )
        ]
        if block is not None
    ]
    # The unit's own records name pages too, and they are the edition's: a story placed at page
    # five does not continue a paragraph on page one. `renumbered` shifts a page with the sheet it
    # prints on; `relocated` then puts a continuation on the two pages its block actually prints,
    # which a boundary split can move apart. Both read the finished pages, never the plan
    # (TASK-DK0300).
    move = {page.number: offset + page.number for page in fitted}
    return pages, [
        *relocated(renumbered(placed.findings, move), printed),
        *mixed,
        *repeated_opener,
        *repeated_deck,
    ]
