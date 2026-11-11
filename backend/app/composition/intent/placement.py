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
from typing import Any

from app.composition.intent.boundaries import split_at_boundaries
from app.composition.intent.devices import BlockRange, Device, figure, quote
from app.composition.intent.folding import earn_pages, stated_pages
from app.composition.intent.geometry import PageBox, box
from app.composition.intent.heads import head_rule, page_heads
from app.composition.intent.holds import holds
from app.composition.intent.pagination import Fitted, Item, paginate, relocated
from app.composition.intent.segments import Exclusion, Segmentation, segment
from app.composition.intent.terms import Finding, Reason


@dataclass(frozen=True)
class Placed:
    """One item as placed: everything a page needs, and nothing about the edition."""

    box: PageBox
    body: Sequence[Mapping[str, Any]]
    found: Segmentation
    owner: Mapping[int, tuple[str, str, str | None]]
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


def place_item(
    envelope: Mapping[str, Any],
    body: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    lead_index: int,
    material: Mapping[str, Any],
    *,
    shape: str = "a4",
    heights: Mapping[int, float] | None = None,
    image_shapes: Mapping[str, Mapping[int, tuple[int, int]]]
    | Mapping[int, tuple[int, int]]
    | None = None,
    device_heights: Mapping[str, float] | None = None,
    rendered_pages: Mapping[str, float] | None = None,
    roles: Sequence[str] = (),
) -> Placed:
    """Place one item's rows on pages and state them. The edition is `build_intent`'s job."""
    # Contract-local helpers, imported here because `contract` imports this module: one-way arrow.
    from app.composition.intent.contract import (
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

    if not _paragraphs(body):
        raise ContractError(f"item {envelope.get('id')!r} has no paragraph blocks to print")
    lead_profile = profile_material(material)[str(envelope.get("id"))]

    page_box = box(shape)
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
    exclusions = found.excluded()
    excluded = {index for row in exclusions for index in row.blocks}
    # One call, two views: what prints, and what every block costs (a second call to `page_items`
    # would be a second author for one list).
    paged = page_items(body, page_box, heights, shapes_for_item)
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
    owner = {
        index: _story_key(row, lead_title=str(envelope.get("title") or ""))
        for row in found.segments
        for index in row.blocks
    }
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
        roles=roles, owner=owner,
    )
    # A boundary inside a page starts a new page, and the page numbers move with it: the findings
    # are renamed here, so a record written before the split names the page the artifact prints.
    split = split_at_boundaries(
        fit.pages,
        owner=owner,
        heights=heights_by_block,
        box=page_box,
        findings=fit.findings,
        roles=roles,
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
        owner=owner,
        box=page_box,
        rendered_pages=rendered_pages,
        page_identities=stated,
        roles=roles,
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
    held_blocks = sorted(held)
    if held_blocks:
        exclusions = exclusions + tuple(
            Exclusion(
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
    )
