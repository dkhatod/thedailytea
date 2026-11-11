#!/usr/bin/env python3
"""S1: build one snapshot into an opening page, a continuation, and an accounting.

    PYTHONPATH=backend uv run --project backend python scripts/slice/build.py \
        synthetic long-read sparse image-heavy

Each snapshot is read from `harness-local/freeze/<snapshot>/material.json` when that
file exists, else from `scripts/slice/fixtures/<snapshot>.json`. The fixture carries
invented text, so another checkout reproduces the slice without any private article
content:

    ... python scripts/slice/build.py synthetic

Writes, per snapshot, into `harness-local/slice/out/<snapshot>/`:

    contract.json    the intent contract as data
    ledger.json      every source block the pages must account for, per occurrence
    plan-a4.json     what the surface draws at 1440
    plan-phone.json  the same ranges at 390
    index.html       the surface, which names the renderer that drew it
    image-shapes.json  the intrinsic size of every picture in the material, and the reason for
                     each one that could not be measured (`--shapes-check` gates it)

and prints the counts. Exit code is non-zero if any finding is not empty.

Two flags serve the **shape pass** (`scripts/slice/measure-shapes.mjs`), one commands the
freeze, and one adopts an archive. They exist so the store, its keys and the derivation it is
refusable under have one author — this module — and the browser script only measures:

    --shapes-plan <snapshot>    the work order: every picture URL the material carries, with its
                                identity, the derivation and the column width, as JSON
    --shapes-record <snapshot>  read `{"measured": {url: [w, h]}, "failed": {url: why}}` from
                                stdin and write `image-shapes.json`; prints the store's verdict
    --shapes-check <snapshot>…  the freeze gate: exit 1 while any picture has no measured shape
    --shapes-adopt <path>       re-stamp an archived store under this pass's derivation, after
                                checking its keys are source URLs and its sizes plausible. A
                                person runs this once; no build, pass or check calls it

`--shapes-plan` and `--shapes-record` accept `--material <path>` in place of a snapshot name.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from slice.usage import asked_for_help, say_help, unknown  # noqa: E402

from app.composition.intent import slice_report  # noqa: E402
from app.composition.intent.folding import (  # noqa: E402
    PageIdentity,
    candidate_key,
    head_digests,
    stated_pages,
)
from app.composition.intent.geometry import box  # noqa: E402
from app.composition.intent.material_digest import material_sha256  # noqa: E402
from app.composition.intent.pagination import Fitted, PageFit  # noqa: E402
from app.composition.intent.report import (  # noqa: E402
    blocking,
    image_shapes_from_evidence,
    page_costs_from_dom,
    shape_evidence_from_dom,
)
from app.composition.intent.terms import Finding, Reason, asset_identity  # noqa: E402

FIXTURES = ROOT / "scripts" / "slice" / "fixtures"
FREEZE = ROOT / "harness-local" / "freeze"
OUT = ROOT / "harness-local" / "slice" / "out"
SURFACE = ROOT / "scripts" / "slice" / "surface"


def material_for(snapshot: str) -> tuple[dict, str]:
    frozen = FREEZE / snapshot / "material.json"
    if frozen.exists():
        return json.loads(frozen.read_text()), f"freeze/{snapshot}/material.json"
    fixture = FIXTURES / f"{snapshot}.json"
    if not fixture.exists():
        raise SystemExit(f"no snapshot {snapshot!r}: neither {frozen} nor {fixture} exists")
    return json.loads(fixture.read_text()), f"scripts/slice/fixtures/{snapshot}.json"


def _named_plan(drawn: Mapping[str, Any]) -> dict[str, Any] | None:
    """The plan this DOM was drawn from, or None when the file no longer hashes to its digest.

    A page height is evidence for the page it measured, in the box it was drawn in. The DOM names
    the plan it came from (`plan_path`, `plan_sha256`); if that file no longer hashes to the
    recorded digest, neither the geometry nor the material is this DOM's, and its pages are not
    offered as evidence for a fold.
    """
    named = str(drawn.get("plan_path") or "")
    path = ROOT / named.lstrip("/")
    if not named or not path.is_file():
        return None
    if hashlib.sha256(path.read_bytes()).hexdigest() != drawn.get("plan_sha256"):
        return None
    return json.loads(path.read_text())


def _lead_body(plan: Mapping[str, Any], material: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
    """The blocks the plan's pages are cut from: the lead item's body, in source order.

    The plan names its lead (`lead.item`), so this reads the material the way the consumer did
    instead of guessing which item leads. Block numbers are indices into this list.
    """
    lead = str((plan.get("lead") or {}).get("item") or "")
    for envelope in material.get("items") or ():
        if str(envelope.get("id")) == lead:
            return list(envelope.get("body") or ())
    raise SystemExit(f"the plan names lead item {lead!r}, which this material does not carry")


def _plan_rows(page: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The body rows the plan page draws, in the order it placed them."""
    return [
        row
        for region in page.get("regions") or ()
        for row in (region.get("blocks") or {}).get("body") or ()
    ]


def _plan_repeats(page: Mapping[str, Any]) -> tuple[tuple[str, float], ...]:
    """The display repeats this plan page carries, by name.

    The plan states a repeat where it prints: a pull quote is the lead region's `pull_quote` text,
    and a number-with-clause is a `stat` region of its own. `Fitted.repeats` carries a cost as
    well; the identity binds the name only, so the cost is not invented here.
    """
    names: list[str] = []
    for region in page.get("regions") or ():
        if str(region.get("role")) == "stat":
            names.append("figure")
        elif region.get("pull_quote"):
            names.append("pull_quote")
    return tuple((name, 0.0) for name in names)


def plan_fit(plan: Mapping[str, Any]) -> PageFit:
    """The plan's pages as the paginator's own record, so the fold can state them again.

    This rebuilds the `PageFit` the plan was cut from out of what the plan draws: the blocks each
    page holds, the display repeats it carries, and the two halves of every continued paragraph —
    which are the `paragraph.continued` records the fold reads. A page whose paragraph continued
    onto the next page names the cut line, so the page's identity binds the fragment.

    One derivation and not two: `folding.stated_pages` states these pages, exactly as
    `contract.py` does before it folds. A second way of deriving an identity is how a key stops
    matching its own producer.
    """
    pages: list[Fitted] = []
    halves: dict[int, dict[int, tuple[int, int]]] = {}
    for page in plan.get("pages") or ():
        rows = _plan_rows(page)
        number = int(page["number"])
        reason = page.get("reason") or {}
        pages.append(
            Fitted(
                number=number,
                blocks=tuple(int(row["block"]) for row in rows),
                used_px=float(page.get("used_px") or 0.0),
                overflow_px=float(page.get("overflow_px") or 0.0),
                reason=Reason(
                    str(reason.get("kind") or "page"),
                    str(reason.get("code") or "page.unknown"),
                    dict(reason.get("params") or {}),
                ),
                repeats=_plan_repeats(page),
            )
        )
        for row in rows:
            part = row.get("part") or {}
            if not part:
                continue
            block = int(row["block"])
            halves.setdefault(block, {})[int(part["index"])] = (
                number,
                int(part.get("split_after_lines") or 0),
            )
    findings = tuple(
        Finding(
            "paragraph.continued",
            {
                "block": block,
                "from_page": sides[1][0],
                "to_page": sides[2][0],
                "split_after_lines": sides[1][1],
            },
        )
        for block, sides in halves.items()
        if {1, 2} <= set(sides)
    )
    return PageFit(tuple(pages), findings)


def _unverified(page: Any, field: str, why: str) -> dict[str, Any]:
    """A record for a page height that was not filed, naming the input that could not be bound.

    Structured, not prose: `field` is the thing a reader can go and fix, and it is the same name at
    both ends of the seam — `material` at the plan's end, `fragments.part`, `devices` at the DOM's.
    """
    return {"page": page, "field": field, "why": why}


def plan_refusal(
    plan: Mapping[str, Any], material: Mapping[str, Any], shape: str
) -> dict[str, Any] | None:
    """Why this plan states no page identity for this material, or None when it does.

    A plan is evidence for **one material printed in one box**, and it records both: the material
    it was cut from (`material_sha256`, copied from the contract) and the box it was cut in
    (`geometry`). `plan_identities` derives every block's digest from the *current* material, so a
    plan cut from other material would file this material's digests under a page the browser drew
    for the other one: the page is the same and the material is not, and the height belongs to
    the material. So the material is checked first and the reason names **material**, never
    "plan": a plan whose hash matches is not the suspect, and calling it stale would send the
    reader to the wrong file. A plan that records no digest is refused the same way — absent is
    unverifiable, not probably fine (Q61).
    """
    recorded = plan.get("material_sha256")
    if not isinstance(recorded, str) or not recorded:
        return _unverified(None, "material", "the plan records no material_sha256")
    if recorded != material_sha256(material):
        return _unverified(None, "material", "the plan was cut from other material")
    drawn = plan.get("geometry") or {}
    today = box(shape).as_dict()
    if any(drawn.get(key) != value for key, value in today.items()):
        # Every field of the box, and not the whole record: `geometry` also states the reserve
        # table and the stance it came from (Q96), which are the page's economy and not its
        # measure. Comparing the whole record would refuse every plan the day a key is added —
        # a version nobody reads, with the version read too strictly.
        return _unverified(None, "geometry", f"the plan draws {shape} in another box than today's")
    if _plan_head(plan) is None:
        return _unverified(None, "head", "the plan states no title, deck or byline to bind")
    return None


def _plan_head(plan: Mapping[str, Any]) -> tuple[str, str, str] | None:
    """The words the plan prints above its body's first page: title, deck and byline.

    Read from the plan's own head region, because the plan is what the browser drew and the head
    costs lines: a page prints the title wherever the plan states one, and the deck and byline only
    where it opens the piece (`folding.head_digests`). A lead region that states none of the three
    is not a page with no head — it is a plan that cannot say what the head says — so the caller
    refuses the shape and names `head` (Q68).

    The page is the first one that draws a body, not the page whose role is `front`: once a
    sequence is planned, page one may be a `briefs` page (a short lead is an index entry), and a
    search for `front` would then file no height for the whole shape while the page in front of
    the reader stated its head (`TASK-DK0244`).
    """
    opening = next((row for row in plan.get("pages") or () if row.get("regions")), None)
    regions = (opening or {}).get("regions") or ()
    if not regions:
        return None
    blocks = regions[0].get("blocks") or {}
    if not (blocks.get("title") or blocks.get("deck") or blocks.get("byline")):
        return None
    return (
        str(blocks.get("title") or ""),
        str(blocks.get("deck") or ""),
        str(blocks.get("byline") or ""),
    )


def plan_heads(plan: Mapping[str, Any]) -> dict[int, tuple[bool, tuple[str, str, str]]]:
    """The three words each plan page prints above its body: **the row's head**, else the region's.

    The page states its own head (its own piece's title where it begins one, the deck and byline
    only on the page that introduces the story), so the producer reads them and does not re-derive
    the rule: a re-derivation is a second author, and a key that disagrees with its drawing refuses
    every page it was meant to bind (Q103 §2). A page that draws no body states no head.

    **The row is read first.** A mixed page hands its opening to a second placement, and that
    placement's region is not `regions[0]`: reading the first region read a **continuation**, which
    is necessarily bare, and refused `long-read` A4 page 6 against a drawing that prints “Be
    outside for the sunrise” (`b62e07fd`, `TASK-DK0348`).

    **The fallback is for a legacy plan, and it is stated here because it is a second rule:** a plan
    written before a page stated its own head has no `row["head"]`, so the first region that names
    a piece answers instead. A page whose regions all name nothing still reads `regions[0]`, which
    is what this function read before the row existed.
    """
    heads: dict[int, tuple[bool, tuple[str, str, str]]] = {}
    for row in plan.get("pages") or ():
        regions = row.get("regions") or ()
        if not regions:
            continue
        stated = row.get("head")
        if isinstance(stated, (list, tuple)) and len(stated) == 3:
            title, deck, byline = (str(one or "") for one in stated)
        else:
            blocks = next(
                (
                    region.get("blocks") or {}
                    for region in regions
                    if (region.get("blocks") or {}).get("title")
                ),
                regions[0].get("blocks") or {},
            )
            title = str(blocks.get("title") or "")
            deck, byline = str(blocks.get("deck") or ""), str(blocks.get("byline") or "")
        # `opens` is what decides whether a title prints; the plan states the title, so a page that
        # prints one begins its piece. It is only read by a merge, and the producer states no rule.
        heads[int(row["number"])] = (bool(title), (title, deck, byline))
    return heads


def plan_identities(
    plan: Mapping[str, Any], material: Mapping[str, Any], shape: str
) -> dict[int, PageIdentity]:
    """One identity per plan page: what that page prints, as the fold stated it before folding.

    Keyed by page number and derived from the plan the DOM names, so a rendered height can be
    filed under the page it measured — but only while the plan still speaks for this material and
    this box: `plan_refusal` states when it does not, and then there are no identities at all
    rather than identities derived from material the plan never saw. Nothing is substituted when a
    fact is absent: a page the plan shows no block for is stated with the blocks it does show, and
    every bound field comes from the plan — the head included, read from the plan's own lead region
    so the key states the words the browser was asked to print (Q61 #3).
    """
    head = _plan_head(plan)
    if plan_refusal(plan, material, shape) is not None or head is None:
        return {}
    return stated_pages(
        plan_fit(plan),
        body=_lead_body(plan, material),
        starts=frozenset(int(row["start"]) for row in plan.get("segments") or () if "start" in row),
        box=box(shape),
        # Each page's own words, read from the region the plan drew. A page that draws no body
        # states no head, which is the answer the consumer states for it too.
        heads=plan_heads(plan),
        # The schedule the pages were cut against, as the plan states it: a page's role is part of
        # the key a height is filed under, so a producer that re-derived it would file every page
        # the sequence moved (`stated_pages`, Q47 #1, TASK-DK0244).
        roles=tuple(plan.get("schedule") or ()),
    )


def _page_number(page: Mapping[str, Any]) -> int:
    """A drawn page's number, or 0 when its id is not one (a page the plan does not have)."""
    tail = str(page.get("id") or "").removeprefix("page-")
    return int(tail) if tail.isdigit() else 0


@dataclass(frozen=True)
class DrawnPage:
    """One drawn page as the probe stated it, and the first field it could not state.

    `blocks` is the material it held, `fragments` the halves of a continued paragraph it split,
    `devices` the display repeats it printed. All three are bound by `folding.PageIdentity`, so all
    three must be read here: a page compared on its blocks alone is filed under a page that split
    a paragraph elsewhere or dropped a pull quote, and that page draws another height. `missing`
    names the first field the snapshot does not carry, so the measurement is `unverified` and says
    which field to probe — never a match that skipped the field.
    """

    blocks: tuple[int, ...]
    fragments: tuple[tuple[int, int, int], ...]
    devices: tuple[str, ...]
    head: tuple[str, ...] = ()
    missing: str | None = None
    #: The page's number. The DOM is drawn from *this* plan (the sha says so), so its number is the
    #: plan page's number: the pair is found by it, and the identity decides whether the height may
    #: be filed. A block set cannot be the key that finds the pair when it is the thing the pair is
    #: checked about (TASK-DK0299).
    number: int = 0


def drawn_page(page: Mapping[str, Any]) -> DrawnPage:
    """Read one drawn page: what it held, how it split it, what it printed beside the body.

    The field names are the plan's own, so a refusal names a field a reader can re-probe:
    `fragments.part` and `fragments.split_after_lines` come from the `data-part` and
    `data-split-after` the renderer stamps, and `devices` from the page's `[data-repeat]` nodes. A
    snapshot taken before the probe read one of them says so. Empty is an answer and absent is
    not: a closing page holds no block, and the probe records `blocks: []` for it.
    """
    rows = page.get("blocks")
    missing = None if rows is not None else "blocks"
    fragments: set[tuple[int, int, int]] = set()
    for row in rows or ():
        if "part" not in row:
            missing = missing or "fragments.part"
            continue
        if row["part"] is None:
            continue
        if row.get("split_after") is None:
            missing = missing or "fragments.split_after_lines"
            continue
        # The renderer numbers a block's pieces from one (`data-part` 1, then 2); `PageIdentity`
        # names the same fact as the half a page holds, from zero. One conversion, here, so the
        # comparison is in the paginator's vocabulary and not in two.
        half = int(row["part"]) - 1
        fragments.add((int(row["block"]), half, int(row["split_after"])))
    repeats = page.get("repeats")
    if repeats is None:
        missing = missing or "devices"
    for key, field in (("head", "head.title"), ("deck", "head.deck"), ("byline", "head.byline")):
        if key not in page:
            missing = missing or field
    return DrawnPage(
        number=_page_number(page),
        blocks=tuple(sorted({int(row["block"]) for row in rows or () if "block" in row})),
        fragments=tuple(sorted(fragments)),
        devices=tuple(
            sorted({str(row["device"]) for row in repeats or () if row.get("device") is not None})
        ),
        # What the page printed above its body, as three digests in the order the key states them.
        # Nothing is gated here: the snapshot says which of the three printed, and that is the
        # point of asking it. `continued=False` because a drawn page is asked what it shows, not
        # what a plan expected it to show.
        head=head_digests(
            str(page.get("head") or ""),
            str(page.get("deck") or ""),
            str(page.get("byline") or ""),
        ),
        missing=missing,
    )


def _disagrees(identity: PageIdentity, drawn: DrawnPage) -> str | None:
    """The first bound field this plan page and this drawn page do not agree about, or None."""
    if tuple(block for block, _digest in identity.blocks) != drawn.blocks:
        return "blocks"
    if identity.fragments != drawn.fragments:
        return "fragments"
    if identity.devices != drawn.devices:
        return "devices"
    if identity.head != drawn.head:
        return "head"
    return None


def _miss(stated: Mapping[int, PageIdentity], drawn: DrawnPage) -> str:
    """Name the page, the material and the field that stopped a drawn page binding.

    A refusal that says "no plan page draws these blocks, fragments and devices together" hides
    the cause it was written to reveal. The closest plan page is the one holding these blocks, so
    the miss names **that page, that field, and the two values** — which is the difference between
    re-probing and re-paginating (`TASK-DK0299`).
    """
    blocks = ", ".join(str(block) for block in drawn.blocks) or "no block"
    holding = [
        (number, identity)
        for number, identity in stated.items()
        if tuple(block for block, _digest in identity.blocks) == drawn.blocks
    ]
    if not holding:
        return f"blocks: no plan page holds blocks [{blocks}]"
    number, identity = holding[0]
    field = _disagrees(identity, drawn) or "blocks"
    if field == "head":
        names = ("title", "deck", "byline")
        differ = [
            names[index]
            for index in range(3)
            if identity.head[index] != drawn.head[index]
        ]
        return (
            f"head: plan page {number} states a different {', '.join(differ)} than the page drew "
            f"(plan {list(identity.head)}, drawn {list(drawn.head)})"
        )
    return f"{field}: plan page {number} and the drawing disagree, blocks [{blocks}]"


def _page_holding(
    stated: Mapping[int, PageIdentity], drawn: DrawnPage
) -> tuple[PageIdentity | None, str | None]:
    """The plan page this drawn page measured; and, when none did, what stopped the match.

    The pair is found by **page number** and judged by **identity**: the DOM was drawn from the plan
    whose sha it names, so a drawn page's number is that plan page's number, while a matching block
    set is not a matching page — a page that split a paragraph at another line, or dropped a pull
    quote, holds the same indices and draws a different height. The height is filed under the
    identity's key (`candidate_key`), so the number finds the page and the identity decides.

    The second value is the field to name in the refusal: the one the closest plan page — the page
    holding these blocks — disagreed about. So a miss says whether the blocks, the fragments or
    the devices moved, which is the difference between re-probing and re-paginating.
    """
    # The pair is found by page number, and the identity decides what may be filed. Searching by
    # block set made the thing being checked into the key that found it: a page that drew another
    # item's ids found no pair at all and was reported as `blocks`, which reads like a verdict.
    page = stated.get(drawn.number)
    if page is None:
        return None, "page"
    disagreed = _disagrees(page, drawn)
    return (page, None) if disagreed is None else (None, disagreed)


def block_costs(drawn: Mapping[str, Any]) -> dict[int, float]:
    """What each source block costs, from the drawn page: the one reading of a DOM's heights.

    A block's cost is what every piece of it prints at. A paragraph the paginator continued prints
    in two pieces on two pages, and its whole cost is the sum of them (the first piece carries no
    closing gap, the last one does). Taking the last row instead would halve the block on the next
    pass and split it again — the witness writing the plan.

    **Two rows of a block are its pieces only when the page said so.** A plan whose ranges overlap
    draws the same block in full on two pages, and both rows carry no `part`: summing those counted
    one block's height twice, so the next pass charged pages for heights the browser never drew —
    every page holding two rows and 565px of charge (TASK-DK0306). The pieces are the rows that
    name themselves; a block drawn more than once without one is one drawing, and the tallest of
    them is what it costs.
    """
    rows: dict[int, float] = {}
    pieces: dict[int, dict[int, float]] = {}
    for page in drawn.get("pages") or ():
        for row in page.get("blocks") or ():
            if row.get("height") is None:
                continue
            block = row["block"]
            cost = float(row.get("cost", row.get("height")))
            part = row.get("part")
            if part is None:
                rows[block] = max(rows.get(block, 0.0), cost)
            else:
                pieces.setdefault(block, {})[int(part)] = cost
    for block, by_part in pieces.items():
        rows[block] = sum(by_part.values())
    return rows


def measured_from_dom(snapshot: str, material: Mapping[str, Any]) -> dict[str, dict]:
    """What the previous pass's DOM snapshots measured, per shape: the re-measure half.

    Four numbers come from one walk: each source block's height, what each display repeat
    costs the page it prints on, what the page's own words (kicker, head, deck, byline, jump)
    cost, and what each whole page drew. The first two feed the plan on the `--measured`
    channel block heights already use; the third is a *reserve*, which stays authored and is
    checked by the render; the fourth is keyed by `folding.candidate_key` over the identity of the
    plan page that holds what the page drew — its blocks, its fragments and its devices, because
    a matching block set is not a matching page.

    **The material is checked first, before any cost is collected.** Every one of those numbers is
    a cost of *this* material printed on *this* sheet: a block's height is the height of its words,
    and the page's furniture is the height of its head's words. A plan cut from other material — or
    one that records no material at all — contributes nothing, and that includes the block heights
    and the furniture: collecting them first is how an edited block in memory reached the next plan
    (Q61). The shape then says `unverified` and names the field, so the silence has a reason.
    """
    heights: dict[str, dict[int, float]] = {}
    devices: dict[str, dict[str, float]] = {}
    furniture: dict[str, dict[str, float]] = {}
    pages: dict[str, dict[str, float]] = {}
    unverified: dict[str, list[dict[str, Any]]] = {}
    for shape, width in (("a4", 1440), ("phone", 390)):
        path = OUT / snapshot / f"dom-{width}.json"
        if not path.exists():
            continue
        drawn = json.loads(path.read_text())
        plan = _named_plan(drawn)
        if plan is None:
            unverified.setdefault(shape, []).append(
                _unverified(None, "plan", "the DOM names no plan that still hashes to its digest")
            )
            continue
        refusal = plan_refusal(plan, material, shape)
        if refusal is not None:
            unverified.setdefault(shape, []).append(refusal)
            continue
        rows = block_costs(drawn)
        if rows:
            heights[shape] = rows
        costs = page_costs_from_dom(drawn)
        if costs["repeats"]:
            devices[shape] = costs["repeats"]
        if costs["furniture"]:
            furniture[shape] = costs["furniture"]
        # The producer's end of the seam. The identity of a page is stated from the plan, and the
        # height comes from the page the browser drew for it: a fold may then look up the
        # candidate `earn_pages` computes, because both ends hash one `PageIdentity`.
        stated = plan_identities(plan, material, shape)
        for page in drawn.get("pages") or ():
            if page.get("height") is None:
                continue
            read = drawn_page(page)
            if read.missing is not None:
                unverified.setdefault(shape, []).append(
                    _unverified(
                        page.get("id"),
                        read.missing,
                        "the snapshot does not carry it, so nothing can compare it",
                    )
                )
                continue
            identity, disagreed = _page_holding(stated, read)
            if identity is None:
                unverified.setdefault(shape, []).append(
                    _unverified(
                        page.get("id"),
                        disagreed or "blocks",
                        _miss(stated, read),
                    )
                )
                continue
            pages.setdefault(shape, {})[candidate_key(identity)] = float(page["height"])
    return {
        "heights": heights,
        "devices": devices,
        "furniture": furniture,
        "pages": pages,
        "unverified": unverified,
    }


#: A refused measured round is not a finding about a plan: it is the tool saying it cannot claim a
#: number. Its own exit code, so a script can tell "the paper is wrong" from "the evidence is gone".
MEASURED_REFUSED = 2

#: The two widths a DOM snapshot is drawn at, and the mobile flag `probe-dom.mjs` takes for each.
DOM_WIDTHS = (("a4", 1440, 0), ("phone", 390, 1))


def reprobe_command(snapshot: str, width: int, mobile: int) -> str:
    """The command that draws this shape's DOM again. Printed, never run (`TASK-DK0292`)."""
    return (
        "node scripts/slice/probe-dom.mjs "
        f'"http://127.0.0.1:9411/scripts/slice/surface/index.html'
        f'?plans=/harness-local/slice/out/{snapshot}" {width} '
        f"harness-local/slice/out/{snapshot}/dom-{width}.json {mobile}"
    )


def measure_coverage(drawn: Mapping[str, Any]) -> dict[str, int]:
    """What a DOM drew, and how much of it the binder could cost.

    Three numbers from the DOM's **own rows** — never the plan's page count, which is a different
    quantity and confusing the two is what bit `TASK-DK0306`: `drawn` is the distinct source
    blocks the browser printed, `bound` is how many of them `block_costs` could cost, and `rows`
    is every drawn row (a split paragraph prints twice for one block).
    """
    rows = [row for page in drawn.get("pages") or () for row in page.get("blocks") or ()]
    drawn_blocks = {row["block"] for row in rows if row.get("block") is not None}
    return {"drawn": len(drawn_blocks), "bound": len(block_costs(drawn)), "rows": len(rows)}


def measure_flags(snapshot: str, measured: Mapping[str, Any]) -> list[str]:
    """The shapes whose round bound fewer blocks than their DOM drew, named with both counts.

    A round that binds **none** of a shape refuses (`measured_refusals`): it would report estimate
    numbers under a measured label. A round that binds **part** of one is the same lie told
    quietly — the plan is half measured and half estimated, and every number drawn from it
    inherits a mixture nobody can see. So it is a named line, not silence, and the caller writes
    it into the record it files (`TASK-DK0318`).
    """
    rows: list[str] = []
    for shape, width, mobile in DOM_WIDTHS:
        path = OUT / snapshot / f"dom-{width}.json"
        if not path.exists():
            continue
        coverage = measure_coverage(json.loads(path.read_text()))
        if coverage["bound"] == 0 or coverage["bound"] >= coverage["drawn"]:
            continue
        rows.append(
            f"{snapshot} {shape}: partial measurement — {coverage['bound']} of {coverage['drawn']}"
            f" blocks costed from {coverage['rows']} drawn rows;"
            f" {coverage['drawn'] - coverage['bound']} block(s) keep the paginator's estimate."
            f" Re-probe:\n    {reprobe_command(snapshot, width, mobile)}"
        )
    return rows


def measured_refusals(snapshot: str, measured: Mapping[str, Any]) -> list[str]:
    """Why a `--measured` round cannot claim its numbers, one line per shape; empty when it can.

    A measured round is a promise about the numbers, not a mode. `measured_from_dom` already says
    per page which field could not be bound; this is the round-level answer: **no block height
    bound** or **an unverified page** means the round would report estimate-pass numbers under a
    measured label, so it refuses and names the command that fixes it. Both digests are printed —
    the plan the DOM drew and the plan file that stands now — because the pair that disagrees is
    what a reader checks before believing either (`TASK-DK0292`).
    """
    rows: list[str] = []
    for shape, width, mobile in DOM_WIDTHS:
        gaps = measured["unverified"].get(shape) or []
        bound = len(measured["heights"].get(shape) or {})
        if bound and not gaps:
            continue
        path = OUT / snapshot / f"dom-{width}.json"
        drawn = json.loads(path.read_text()) if path.exists() else {}
        named = str(drawn.get("plan_path") or "")
        plan_file = ROOT / named.lstrip("/") if named else OUT / snapshot / f"plan-{shape}.json"
        stands = (
            hashlib.sha256(plan_file.read_bytes()).hexdigest() if plan_file.is_file() else "none"
        )
        why = f"{gaps[0]['field']}: {gaps[0]['why']}" if gaps else "no block height was bound"
        rows.append(
            f"{snapshot} {shape}: --measured cannot bind {path.name if path.exists() else 'a DOM'}"
            f" — {why}. The DOM drew plan {str(drawn.get('plan_sha256') or 'none')[:12]} on surface"
            f" {str(drawn.get('surface_sha256') or 'none')[:12]}; {plan_file.name} stands at"
            f" {stands[:12]}. Re-probe:\n    {reprobe_command(snapshot, width, mobile)}"
        )
    return rows


def pass_label(snapshot: str, measured: Mapping[str, Any], use_measured: bool) -> str:
    """What kind of round this is, and — when measured — how much of each shape it costed."""
    if not use_measured:
        return (
            f"{snapshot}: estimate pass (no --measured): every height is the paginator's estimate"
        )
    counted = []
    for shape, width, _mobile in DOM_WIDTHS:
        path = OUT / snapshot / f"dom-{width}.json"
        if not path.exists():
            continue
        coverage = measure_coverage(json.loads(path.read_text()))
        counted.append(f"{coverage['bound']}/{coverage['drawn']} {shape}")
    return f"{snapshot}: measured pass — block heights bound from the DOM: {', '.join(counted)}"


#: The shape store's schema: a source URL names a picture, and its value is the intrinsic
#: `[width, height]` the browser reported. Bump when the *meaning* of a stored record changes, and
#: say what moved; the derivation below covers the method that produced the number.
SHAPE_SCHEMA = 2

#: The browser pass that measures a picture, in source: one of the two places a stored size is read
#: from, and therefore part of what a stored size means.
MEASURE_SCRIPT = "scripts/slice/measure-shapes.mjs"

#: The DOM reader's own answers on a fixed DOM, not only its source: a patched helper changes these
#: even when no file changed. `IDENTITY_VECTOR` recorded the lesson — hashing a wrapper's source
#: missed every edit to the rule it called — so the reader is asked, not only read.
#:
#: The vector repeats one picture at two sizes and pairs it with a `0x0`, so the reader's two
#: decisions are visible in the answer: the first size of an asset wins, and a zero is not a size.
SHAPE_DOM_VECTOR = {
    "pages": [
        {
            "pictures": [
                {"src": "https://cdn.example/a.png", "w": 1200, "h": 800},
                {"src": "https://cdn.example/zero.png", "w": 0, "h": 300},
            ]
        },
        {"pictures": [{"src": "https://cdn.example/a.png", "w": 640, "h": 480}]},
    ]
}


def _shape_derivation() -> str:
    """What a stored shape depends on: what measured it, and nothing else.

    The store maps a **source URL** to the size the browser reported for that picture. So the
    derivation hashes the URL-keyed schema and the measurement method — the browser pass that
    reads a picture's natural size, the DOM reader that takes the pair a probe recorded, and the
    reader's own answers on a fixed DOM — and **not** the identity rule.

    That narrowing is a measurement, not a preference. Every stored shape is keyed by URL, so the
    identity rule decides only which stored shape the *plan* asks by; it never decides which number
    is stored. Hashing the rule made an identity change refuse evidence it does not depend on: when
    ADR-0075 amendment 03 landed, all four snapshots' stores were refused, and the only copy of 15
    `long-read` and 17 `image-heavy` shapes left is
    `harness-local/slice/shapes-archive/20261110-2006/`, whose sponsor asset now answers 404 and
    cannot be measured again (Q53).

    A change to how a size is *measured* still refuses the store, because a measured pair then
    answers a question it was not taken for. The conversion of a stored pair into a page height is
    deliberately outside this: it happens at read time, at the plan's own column width
    (`content_w * h / w`), and it never changes a stored number. So is the identity the reader keys
    its answer by: the vector below is hashed by **size**, because a stored size must not depend on
    which identity the plan later asks by. Identity may change freely; a measurement may not.
    """
    digest = hashlib.sha256(str(SHAPE_SCHEMA).encode())
    digest.update(inspect.getsource(shape_evidence_from_dom).encode())
    digest.update((ROOT / MEASURE_SCRIPT).read_bytes())
    digest.update(
        json.dumps(
            sorted(shape_evidence_from_dom(SHAPE_DOM_VECTOR).values()), sort_keys=True
        ).encode()
    )
    return digest.hexdigest()[:16]


@dataclass(frozen=True)
class Shapes:
    """What the store and this pass's DOMs say about the material's pictures.

    `urls` is the per-source-URL truth, which is also the store's own key: a picture was measured
    or it was not, and it never inherits another picture's size. `evidence` is the same fact
    collapsed onto `asset_identity`, because that is the key the plan asks by; `conflicts` names
    the identities that two different pictures share with two different sizes, where a collapse
    would have to invent one.

    `refused` is why the stored shapes were not read, and `searched` names the DOM snapshots this
    pass added. A missing shape is not a small loss: a picture the plan excluded is absent from
    the DOM of the pass that excluded it, so the page cannot report its size.
    """

    urls: dict[str, list[int]]
    evidence: dict[str, list[int]]
    conflicts: tuple[str, ...]
    refused: str | None
    searched: tuple[str, ...]


def shape_targets(material: Mapping[str, Any]) -> tuple[str, ...]:
    """Every picture URL this material carries, in source order, once.

    Every one of them, including the pictures the plan excludes: a plan that excludes a picture
    never draws it, so the page's DOM cannot report its size, and a picture with no shape is a
    picture the sponsor rule cannot recognise.

    Keyed by the source URL, not by the collapsed identity. Completeness is a claim about what was
    *measured*, and identity is a lossy view of it: `?w=cat` and `?w=dog` land on one identity
    because a resize parameter is dropped by name, so an identity-keyed claim lets one picture
    answer for another. A picture whose own URL was never measured is unmeasured, whatever else
    happens to share its identity.
    """
    seen: dict[str, None] = {}
    for envelope in material.get("items") or ():
        for block in envelope.get("body") or ():
            if block.get("kind") == "image" and block.get("url"):
                seen.setdefault(str(block["url"]), None)
    return tuple(seen)


def _identity_evidence(
    shapes: Mapping[str, Sequence[int]],
) -> tuple[dict[str, list[int]], tuple[str, ...]]:
    """Collapse per-URL shapes onto the identities the plan asks by, refusing to guess.

    Two URLs can share one identity. Equal sizes are one picture under two addresses, and the
    collapse is *proved* by the measurement. Different sizes are two pictures wearing one key: the
    plan cannot say which one it means, so neither may borrow the other's dimensions and the
    identity is named instead — uncertainty preserves, and a borrowed size is worse than none.
    """
    by_identity: dict[str, list[int]] = {}
    conflicts: set[str] = set()
    for url, size in shapes.items():
        if len(size) != 2:
            continue
        key = asset_identity(url)
        found = [int(size[0]), int(size[1])]
        if key in by_identity and by_identity[key] != found:
            conflicts.add(key)
            continue
        by_identity.setdefault(key, found)
    evidence = {key: size for key, size in by_identity.items() if key not in conflicts}
    return evidence, tuple(sorted(conflicts))


def _completeness(
    material: Mapping[str, Any], shapes: Mapping[str, Sequence[int]], reasons: Mapping[str, str]
) -> dict[str, Any]:
    """What a store cannot say about this material. One rule, read by the writer and the check."""
    targets = shape_targets(material)
    missing = [url for url in targets if url not in shapes]
    evidence, conflicts = _identity_evidence(shapes)
    return {
        "pictures": len(targets),
        "missing": missing,
        "unmeasured": {url: str(reasons.get(url) or NO_SOURCE) for url in missing},
        "evidence": evidence,
        "conflicts": conflicts,
    }


def _report_verdict(snapshot: str, verdict: Mapping[str, Any]) -> None:
    """Say, once, what is missing and what cannot be attributed — named and counted."""
    missing: list[str] = list(verdict["missing"])
    conflicts: tuple[str, ...] = tuple(verdict["conflicts"])
    pictures: int = int(verdict["pictures"])
    if missing:
        print(
            f"{snapshot}: shape evidence incomplete: {len(missing)} of {pictures} picture(s) have "
            "no measured shape. The store is not verified and the sponsor rule cannot recognise "
            f"them. Run `node scripts/slice/measure-shapes.mjs {snapshot}`."
        )
        for url in missing:
            print(f"  unmeasured  {url}  {verdict['unmeasured'][url]}")
    if conflicts:
        print(
            f"{snapshot}: {len(conflicts)} identity(ies) carry two different measured shapes; the "
            "plan cannot be told which picture it means, so neither is used:"
        )
        for key in conflicts:
            print(f"  conflict    {key}")
    print(
        f"{snapshot}: {pictures} picture(s) in the material, {pictures - len(missing)} measured, "
        f"{len(missing)} unmeasured, {len(conflicts)} ambiguous; "
        f"verified={not missing and not conflicts}"
    )


def _kept_shapes(stored: Stored, targets: Sequence[str]) -> dict[str, list[int]]:
    """The stored shapes that speak for these source URLs, as two positive integers.

    One rule for three readers — the build, the shape pass's writer and the freeze gate — because a
    store holding a `0x0` or a one-number pair must be judged the same way wherever it is read.
    """
    wanted = set(targets)
    return {
        url: [int(size[0]), int(size[1])]
        for url, size in stored.shapes.items()
        if url in wanted and len(size) == 2 and int(size[0]) > 0 and int(size[1]) > 0
    }


def picture_shapes(material: Mapping[str, Any], snapshot: str) -> Shapes:
    """The cached shapes plus what this pass's DOMs add, per source URL.

    A DOM shape arrives keyed by identity (`report.shape_evidence_from_dom`), so it can be given
    to a source URL only when that identity belongs to exactly one URL in this material. When two
    URLs share it, the snapshot cannot say which picture it drew, and a borrowed size would let a
    picture answer for another.
    """
    store = OUT / snapshot / "image-shapes.json"
    stored = _read_store(store)
    targets = shape_targets(material)
    urls = _kept_shapes(stored, targets)
    searched = tuple(
        name for name in ("dom-1440.json", "dom-390.json") if (OUT / snapshot / name).exists()
    )
    drawn: dict[str, list[int]] = {}
    for name in searched:
        drawn.update(shape_evidence_from_dom(json.loads((OUT / snapshot / name).read_text())))
    carriers: dict[str, int] = {}
    for url in targets:
        carriers[asset_identity(url)] = carriers.get(asset_identity(url), 0) + 1
    for url in targets:
        key = asset_identity(url)
        size = drawn.get(key)
        if url not in urls and size and len(size) == 2 and carriers.get(key) == 1:
            urls[url] = [int(size[0]), int(size[1])]
    evidence, conflicts = _identity_evidence(urls)
    return Shapes(urls, evidence, conflicts, stored.refused, searched)


#: The reason recorded for a picture no source measured at all. Named, because a picture that
#: drops out of the store without one is the silent omission this pass exists to prevent.
NO_SOURCE = "no source measured it"


@dataclass(frozen=True)
class Stored:
    """What `image-shapes.json` holds: the shapes, why the rest have none, any refusal, and where
    it was adopted from.

    `adopted` is a fact about the record, not about a picture: it says one measurement was re-filed
    under this derivation instead of being taken again. The next writer carries it forward, because
    a store that lost it would read as freshly measured.
    """

    shapes: dict[str, list[int]]
    reasons: dict[str, str]
    refused: str | None
    adopted: dict[str, Any] | None = None


def _read_store(store: Path) -> Stored:
    """Read the store, refusing one written under another schema or another derivation.

    A refused store contributes neither shapes nor reasons: it speaks for keys that now mean
    something else, and a measured size is evidence while a refusal to load is not. The schema is
    checked first because a payload without it is not a store this module wrote, whatever its
    derivation says.
    """
    if not store.exists():
        return Stored({}, {}, None)
    try:
        payload = json.loads(store.read_text())
    except json.JSONDecodeError:
        return Stored({}, {}, "unreadable")
    if not isinstance(payload, dict) or "shapes" not in payload:
        return Stored({}, {}, "unversioned")
    if payload.get("schema") != SHAPE_SCHEMA:
        return Stored({}, {}, f"another schema: {payload.get('schema')!r}")
    if payload.get("derivation") != _shape_derivation():
        return Stored({}, {}, "another derivation")
    shapes = payload.get("shapes")
    reasons = payload.get("unmeasured")
    adopted = payload.get("adopted")
    return Stored(
        shapes if isinstance(shapes, dict) else {},
        {str(key): str(why) for key, why in (reasons if isinstance(reasons, dict) else {}).items()},
        None,
        adopted if isinstance(adopted, dict) else None,
    )


def _load_evidence(store: Path) -> tuple[dict[str, list[int]], str | None]:
    """The shapes alone, for callers that do not read the reasons."""
    found = _read_store(store)
    return found.shapes, found.refused


def shape_work(material: Mapping[str, Any], snapshot: str) -> dict[str, Any]:
    """The work order for the shape pass: what to measure, and under what rules.

    Handed to `scripts/slice/measure-shapes.mjs`, so the script re-types neither the key (a source
    URL, with its identity for the human reading the output) nor the derivation (this module's
    own) nor the column width (the page box's). Returns plain JSON-able data, because it crosses a
    process boundary.
    """
    return {
        "snapshot": snapshot,
        "store": str(OUT / snapshot / "image-shapes.json"),
        "derivation": _shape_derivation(),
        "width": box("a4").content_w,
        "pictures": [
            {"url": url, "identity": asset_identity(url)} for url in shape_targets(material)
        ],
    }


def record_shapes(
    snapshot: str,
    material: Mapping[str, Any],
    *,
    measured: Mapping[str, Sequence[int]],
    failed: Mapping[str, str],
    searched: Sequence[str],
    announce: bool = True,
) -> dict[str, Any]:
    """Write `image-shapes.json`: every picture it measured, and why the rest have no shape.

    `measured` and `failed` are keyed by **source URL**, the unit completeness is claimed in: a
    picture is measured or it is not, and it never answers with another picture's dimensions.

    One writer for the store, called by the shape pass and by every build that merges a DOM into
    it. That matters for the pictures the browser could not load: the reason is recorded, not
    dropped, and a later writer with no reason of its own carries the stored one forward instead of
    erasing the only explanation a reader would get. A failed *fetch* does not erase a shape this
    store already measured — the shape is a fact about the asset, the failure a fact about one
    request — so the next write starts from the store, never from the measurements alone.
    `verified` is then one rule: every source picture measured, and no identity carrying two
    different sizes.

    Shapes are `[naturalWidth, naturalHeight]`, the intrinsic size the browser reports: the
    portrait/landscape fact must not depend on how a page laid the picture out. A consumer turns
    that into a height at its own column width (`content_w * h / w`).
    """
    targets = shape_targets(material)
    store = OUT / snapshot / "image-shapes.json"
    summary: dict[str, Any] = {
        "snapshot": snapshot,
        "store": str(store),
        "derivation": _shape_derivation(),
        "searched": list(searched),
    }
    if not targets:
        if announce:
            print(f"{snapshot}: no pictures in the material; nothing to measure")
        return {
            **summary,
            "verified": True,
            "pictures": 0,
            "measured_count": 0,
            "unmeasured_count": 0,
            "missing": [],
            "conflicts": [],
        }

    previous = _read_store(store)
    wanted = set(targets)
    shapes = _kept_shapes(previous, targets)
    refused_load: dict[str, str] = {}
    for url, size in measured.items():
        if len(size) != 2 or int(size[0]) <= 0 or int(size[1]) <= 0:
            # An image that fires `load` with a zero size is a broken asset, not a 0x0 picture.
            refused_load[url] = "loaded with no intrinsic size"
            continue
        if url in wanted:
            shapes[url] = [int(size[0]), int(size[1])]
    verdict = _completeness(material, shapes, {**previous.reasons, **failed, **refused_load})
    verified = not verdict["missing"] and not verdict["conflicts"]
    written = {
        "schema": SHAPE_SCHEMA,
        "derivation": _shape_derivation(),
        "verified": verified,
        "missing": verdict["missing"],
        "unmeasured": verdict["unmeasured"],
        "conflicts": list(verdict["conflicts"]),
        "searched": list(searched),
        "shapes": shapes,
    }
    if previous.adopted is not None:
        # An adoption is carried forward like a reason is: this writer has no measurement of its
        # own to replace it with, and a store that forgot would read as freshly measured.
        written["adopted"] = previous.adopted
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps(written, indent=2, sort_keys=True) + "\n")
    if announce:
        _report_verdict(snapshot, verdict)
    return {
        **summary,
        "verified": verified,
        "pictures": verdict["pictures"],
        "measured_count": len(shapes),
        "unmeasured_count": len(verdict["missing"]),
        "missing": list(verdict["missing"]),
        "conflicts": list(verdict["conflicts"]),
    }


def shape_check(snapshots: Sequence[str]) -> int:
    """The freeze gate: exit non-zero while a picture in any snapshot has no measured shape.

    Read-only, and it reads the *store*, not the build's print: a picture that could not be
    measured is named with the reason it carries, counted, and blocking. It exits 1 on any
    incompleteness or ambiguity, so "the freeze is blocked" is a command's exit code rather than
    a sentence in a log nobody greps.
    """
    rows: list[dict[str, Any]] = []
    for snapshot in snapshots:
        material, _origin = material_for(snapshot)
        store = OUT / snapshot / "image-shapes.json"
        stored = _read_store(store)
        targets = shape_targets(material)
        reasons = dict(stored.reasons)
        if not store.exists():
            reasons = dict.fromkeys(targets, "no shape store: run measure-shapes.mjs")
        elif stored.refused:
            reasons = dict.fromkeys(targets, f"store refused ({stored.refused})")
        shapes = _kept_shapes(stored, targets)
        verdict = _completeness(material, shapes, reasons)
        _report_verdict(snapshot, verdict)
        rows.append(
            {
                "snapshot": snapshot,
                "verified": not verdict["missing"] and not verdict["conflicts"],
                "pictures": verdict["pictures"],
                "measured_count": len(shapes),
                "unmeasured": verdict["unmeasured"],
                "conflicts": list(verdict["conflicts"]),
            }
        )
    print(json.dumps(rows, indent=2))
    return 0 if all(row["verified"] for row in rows) else 1


def _is_url(key: str) -> bool:
    """Does this key name a source URL? The store's key, and the only thing it can re-stamp.

    An absolute URL names its own scheme: `https://…` is a picture on a host, and `data:…` is the
    picture itself, which `synthetic`'s invented material uses. A filename (`cover.jpg`) and a
    normalised identity (`cdn.example/a.png`) carry no scheme, so neither names an asset.
    """
    return bool(urlsplit(key).scheme)


def _positive_pair(size: Any) -> bool:
    """Two positive whole pixels: a measured size, not a `0x0`, a one-number pair or a string."""
    return (
        isinstance(size, list)
        and len(size) == 2
        and all(
            isinstance(value, int) and not isinstance(value, bool) and value > 0 for value in size
        )
    )


@dataclass(frozen=True)
class Adopted:
    """One archived store as this pass would write it, or why it was refused.

    `was` and `now` are the two derivations, named together because an adoption is exactly the
    claim that they describe one measurement: the store was taken under `was`, the method has not
    changed, and the record now speaks under `now`.
    """

    snapshot: str
    source: Path
    was: str
    now: str
    shapes: int
    payload: dict[str, Any] | None
    refused: str | None


def _archived(source: Path) -> list[tuple[str, Path, Any]]:
    """The stores an archive path holds: one file, or every store in a directory, by name."""
    paths = sorted(source.glob("*.json")) if source.is_dir() else [source]
    found: list[tuple[str, Path, Any]] = []
    for path in paths:
        try:
            payload = json.loads(path.read_text())
        except json.JSONDecodeError:
            found.append((path.stem, path, "unreadable"))
            continue
        if not isinstance(payload, dict) or "shapes" not in payload:
            # An archive may carry its own `INDEX.json`; a payload with no shapes is not a store.
            continue
        found.append((path.stem, path, payload))
    return found


def adopt_shapes(
    source: Path, *, out: Path | None = None, announce: bool = True
) -> tuple[Adopted, ...]:
    """Re-stamp an archived shape store under this pass's derivation. A person runs this, once.

    An archive holds shapes measured under a derivation this pass no longer writes, and the store
    they came from may be gone: `harness-local/slice/shapes-archive/20261110-2006/` is the only
    copy of 15 `long-read` and 17 `image-heavy` picture shapes, and the sponsor's asset now answers
    404, so it cannot be measured again (Q51, Q53). Adopting is not measuring, and it must not look
    like measuring: this is a command of its own, it never runs inside a build, the shape pass or
    the freeze gate, and it refuses the **whole** archive rather than adopting part of it, because
    a half-adopted archive reads as a complete one.

    What it checks before it re-stamps anything: the payload is a store this module wrote, every
    key is a source URL, and every size is two positive whole pixels. A key that is not a URL
    cannot be a picture, and a size that is not plausible is not one either. The reasons a picture
    has no shape travel with it, because a reason is a fact about a request.
    """
    target = out or OUT
    now = _shape_derivation()
    adopted: list[Adopted] = []
    for snapshot, path, payload in _archived(source):
        was = str(payload.get("derivation") or "none") if isinstance(payload, dict) else "none"
        refused: str | None = None
        shapes: dict[str, list[int]] = {}
        if not isinstance(payload, dict):
            refused = "not a store"
        else:
            for key, size in (payload.get("shapes") or {}).items():
                if not _is_url(str(key)):
                    refused = f"key is not a source URL: {key!r}"
                    break
                if not _positive_pair(size):
                    refused = f"size is not two positive whole pixels: {key} = {size!r}"
                    break
                shapes[str(key)] = [int(size[0]), int(size[1])]
            if refused is None and not shapes:
                refused = "no shapes to adopt"
        kept = payload if isinstance(payload, dict) else {}
        kept = {
            key: kept.get(key)
            for key in ("verified", "missing", "unmeasured", "conflicts", "searched")
        }
        written = {
            "schema": SHAPE_SCHEMA,
            "derivation": now,
            "verified": bool(kept["verified"]),
            "missing": list(kept["missing"] or ()),
            "unmeasured": dict(kept["unmeasured"] or {}),
            "conflicts": list(kept["conflicts"] or ()),
            "searched": list(kept["searched"] or ()),
            "adopted": {"from": str(path), "derivation": was},
            "shapes": shapes,
        }
        adopted.append(
            Adopted(snapshot, path, was, now, len(shapes), None if refused else written, refused)
        )
    if not adopted:
        return ()
    if any(row.refused for row in adopted):
        if announce:
            for row in adopted:
                if row.refused:
                    print(f"{row.snapshot}: refused: {row.refused}")
            print("nothing was adopted: an archive is adopted whole or not at all")
        return tuple(adopted)
    for row in adopted:
        store = target / row.snapshot / "image-shapes.json"
        store.parent.mkdir(parents=True, exist_ok=True)
        if row.payload is None:
            continue
        store.write_text(json.dumps(row.payload, indent=2, sort_keys=True) + "\n")
        if announce:
            print(
                f"{row.snapshot}: adopted {row.shapes} shape(s) from {row.source}\n"
                f"  derivation {row.was} -> {row.now}\n  store {store}"
            )
    return tuple(adopted)


def _shape_request(argv: Sequence[str]) -> tuple[dict[str, Any], str]:
    """The material and the snapshot name a `--shapes-*` request names.

    A snapshot name is read the way the build reads it (freeze, else fixture); `--material <path>`
    measures a material file that is not bound to a snapshot, and takes its name from the path.
    """
    args = list(argv)
    if "--material" in args:
        at = args.index("--material")
        path = Path(args[at + 1])
        del args[at : at + 2]
        snapshot = path.parent.name if path.name == "material.json" else path.stem
        return json.loads(path.read_text()), snapshot
    names = [row for row in args if not row.startswith("--")]
    snapshot = names[0] if names else "synthetic"
    material, _origin = material_for(snapshot)
    return material, snapshot


def _material_snapshot_name(resolved: Path, explicit: str | None = None) -> str:
    """The name a `--material` build writes under, and the guard that keeps it out of `freeze/`.

    The default name is the file's own path inside `harness-local/`, joined with dashes
    (`corpus/refetch/latest-7d/long-read`), which cannot collide with a snapshot name. That is
    deliberate: a live material once overwrote the frozen `long-read` plan because the name came
    from the directory and the directory was named after the case it was compared with. A derived
    name that cannot collide beats a flag the next person forgets.

    A name that a frozen case owns is refused either way: `harness-local/freeze/<name>/` holds the
    corpus the pagination rounds are measured against, and its derived outputs are not disposable.
    """
    if explicit:
        name = explicit.strip()
    elif resolved.is_relative_to(ROOT / "harness-local"):
        parts = resolved.relative_to(ROOT / "harness-local").parts[:-1]
        name = "-".join(parts) or resolved.parent.name
    else:
        name = resolved.parent.name
    if not name or "/" in name:
        raise SystemExit(f"--snapshot-name must be one path segment, not {name!r}")
    if (FREEZE / name / "material.json").exists():
        raise SystemExit(
            f"{name!r} is a frozen case: a --material build must not write into its outputs. "
            "Leave the name derived from the material's path, or pass another --snapshot-name."
        )
    return name


USAGE = "[-h|--help] [--shapes-plan FILE SNAPSHOT | --shapes-record FILE SNAPSHOT | ...]"


def main(argv: list[str]) -> int:
    # A flag that means "tell me what you do" must never do the thing: `--help` printed nothing and
    # ran the default synthetic build, rewriting ignored output (TASK-DK0352).
    if asked_for_help(argv):
        return say_help("build.py", USAGE)
    known = {
        "--shapes-plan", "--shapes-record", "--shapes-check", "--shapes-adopt",
        "--material", "--snapshot", "--shape", "--out", "--measured",
    }
    refusal = unknown(argv, known, name="build.py")
    if refusal is not None:
        return refusal
    if "--shapes-plan" in argv:
        material, snapshot = _shape_request(argv)
        print(json.dumps(shape_work(material, snapshot), indent=2))
        return 0
    if "--shapes-record" in argv:
        material, snapshot = _shape_request(argv)
        payload = json.load(sys.stdin)
        # Machine channel: the shape pass prints the measurement, this prints the store's verdict.
        # One report per command, so a caller can parse either without guessing where it starts.
        summary = record_shapes(
            snapshot,
            material,
            measured=payload.get("measured") or {},
            failed=payload.get("failed") or {},
            searched=("measure-shapes",),
            announce=False,
        )
        print(json.dumps(summary, indent=2))
        return 0
    if "--shapes-check" in argv:
        # The freeze gate. Not `--check`: that one judges a plan against its DOM, and a picture
        # nobody measured is not a plan defect, it is a missing witness.
        return shape_check(
            [row for row in argv if not row.startswith("--")]
            or ["long-read", "image-heavy", "sparse", "synthetic"]
        )
    if "--shapes-adopt" in argv:
        # A person, once. It re-stamps an archive under this pass's derivation after checking what
        # it holds; no build, pass or check ever calls it.
        at = argv.index("--shapes-adopt")
        if at + 1 >= len(argv):
            raise SystemExit("--shapes-adopt needs the path of an archived store or archive")
        adopted = adopt_shapes(Path(argv[at + 1]))
        if not adopted:
            print(f"{argv[at + 1]}: no shape store in that path")
            return 1
        return 0 if all(row.refused is None for row in adopted) else 1

    use_measured = "--measured" in argv
    check_only = "--check" in argv
    # `--material <path>` builds one material file that lives outside `freeze/` and the fixtures,
    # so a snapshot that must not join the calibration corpus (which reads that directory) can
    # still be planned and measured. Read-only: the path is read, never written.
    material_path: Path | None = None
    snapshot_name: str | None = None
    names = list(argv)
    if "--snapshot-name" in names:
        at = names.index("--snapshot-name")
        if at + 1 >= len(names):
            raise SystemExit("--snapshot-name needs a directory name")
        snapshot_name = names[at + 1]
        del names[at : at + 2]
    if "--material" in names:
        at = names.index("--material")
        if at + 1 >= len(names):
            raise SystemExit("--material needs the path of a material.json")
        material_path = Path(names[at + 1])
        del names[at : at + 2]
    snapshots = [row for row in names if not row.startswith("--")] or (
        [] if material_path is not None else ["synthetic"]
    )
    if material_path is not None and snapshots:
        raise SystemExit("--material builds one file; do not also name snapshots")
    jobs: list[tuple[str, dict[str, Any], str]] = []
    if material_path is not None:
        if not material_path.is_file():
            raise SystemExit(f"no material file {material_path}")
        resolved = material_path.resolve()
        snapshot = _material_snapshot_name(resolved, snapshot_name)
        origin = str(resolved.relative_to(ROOT)) if resolved.is_relative_to(ROOT) else str(resolved)
        jobs.append((snapshot, json.loads(resolved.read_text()), origin))
    else:
        jobs = [(snapshot, *material_for(snapshot)) for snapshot in snapshots]
    # A measured round is measured only if **every** snapshot's DOM names the plan it would be
    # built from. The check runs for the whole round before the first write: refusing half-way
    # through would leave a mix of fresh and untouched artifacts, which is the state this rule
    # exists to prevent (`TASK-DK0292`). The heights are read once and reused below.
    measured_by_snapshot: dict[str, dict[str, Any]] = {}
    if use_measured:
        refusals: list[str] = []
        for snapshot, material, _origin in jobs:
            measured_by_snapshot[snapshot] = measured_from_dom(snapshot, material)
            refusals.extend(measured_refusals(snapshot, measured_by_snapshot[snapshot]))
        if refusals:
            print("\n".join(refusals), file=sys.stderr)
            print(
                f"--measured refused before writing: {len(refusals)} shape(s) cannot bind a DOM "
                f"this round was drawn with. {OUT} is untouched.",
                file=sys.stderr,
            )
            return MEASURED_REFUSED

    reports = []
    for snapshot, material, origin in jobs:
        # One line, before anything is written: the mistake this guards against was invisible in
        # the log until the outputs it overwrote were opened.
        print(f"{snapshot}: writing {OUT / snapshot}", flush=True)
        # Picture-shape evidence is a cached artifact, not a per-pass guess: a pass that excludes
        # a picture stops drawing it, and measuring only what is drawn would lose the evidence
        # that justified the exclusion and readmit it on the next pass.
        found = picture_shapes(material, snapshot)
        if found.refused:
            print(
                f"{snapshot}: image-shapes cache refused ({found.refused}); searched "
                f"{', '.join(found.searched) or 'no DOM snapshot'} for the pictures they drew"
            )
        measured = measured_by_snapshot.get(snapshot) or measured_from_dom(snapshot, material)
        # The same writer the shape pass uses: what this pass's DOMs add is merged into the store
        # under one rule, and a reason recorded for a picture no page drew survives the merge.
        record_shapes(
            snapshot,
            material,
            measured=found.urls,
            failed={},
            searched=found.searched,
        )
        shapes = image_shapes_from_evidence(material, found.evidence)
        print(pass_label(snapshot, measured, use_measured))
        # A page height that was not filed is not a silent zero: it is a record naming the input
        # that could not be bound, printed before the report so a reader sees the reason and not
        # only the absence. Nothing else reads these yet — the finding belongs to the report.
        for shape, rows in measured["unverified"].items():
            for row in rows:
                where = f"page {row['page']}" if row["page"] is not None else "every page"
                print(f"{snapshot}: {shape} {where} not filed ({row['field']}: {row['why']})")
        report = slice_report(
            material,
            snapshot=snapshot,
            origin="",
            out_dir=OUT,
            surface_dir=SURFACE,
            heights=measured["heights"] if use_measured else None,
            image_shapes=shapes,
            device_heights=measured["devices"] if use_measured else None,
            rendered_pages=measured["pages"] if use_measured else None,
            write=not check_only,
        )
        report["origin"] = origin
        reports.append(report)
    print(json.dumps(reports, indent=2))
    # A recorded decision (a deferred picture, a thin page) is not a failure. A finding that
    # means the artifact is wrong — a page taller than its box, a block the ledger cannot
    # account for — is, and the exit code says so.
    return 0 if all(not blocking(row["findings"]) for row in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
