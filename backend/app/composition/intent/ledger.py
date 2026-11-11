"""The emission ledger: what a page actually rendered, reconciled.

`check_contract` proves that the *declared* ranges map to the source. That is not
enough: it passed while every picture was missing and every passage was empty, because
it never looked at what the renderer was told to draw. This module closes that gap.

The ledger is built from the contract, then reconciled twice:

1. against the plan (`surface_plan`), i.e. what the renderer was asked to draw;
2. against a *current* drawn document (the DOM snapshot `scripts/slice/probe-dom.mjs`
   writes, bound to a plan hash and a surface hash by `dom_check`).

It accounts, per item and in reading order, for:

* source body text printed as reading content (each block's full text, exactly once);
* list rows and quote blocks, by their own identity, not as prose;
* repeated emphasis text, which is allowed but must be labelled a repeat — and must be
  text the cited source block actually carries;
* images by *occurrence index* and by *asset identity*: two occurrences of one URL are
  two pictures, and a swapped URL is a finding, not a coincidence;
* justified omissions (an item held out of the slice), under the existing policy;
* every source block kind it cannot render, as an explicit `unresolved` entry: silence
  is not allowed.

What this module does not prove: that a block is visible, unclipped, or read in the
order a human perceives. It reconciles text and identity. Visibility is measured
separately by the DOM probe and labelled as its own claim.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from app.composition.intent.contract import Contract, Figure, Sentence
from app.composition.intent.segments import own_title
from app.composition.intent.terms import Finding, Reason, asset_identity, page_number

# Kinds with a defined rendering and accounting policy. Anything else is unresolved.
PROSE_KINDS: Final[frozenset[str]] = frozenset({"paragraph", "heading", "quote"})

# The one wording a repeat must carry. A repeat without its label is a substitute.
REPEAT_LABEL: Final[str] = "repeated from the text"


# One normalisation rule for asset identity: the same asset behind a resize prefix or a
# size token counts as one identity. Decode percent-encoding, drop query and fragment,
# keep the last path segment, lower-case it, and strip resize tokens
# (`w_1456`, `h_900`, `c_limit`, `-1100x100-`). Anything else must match exactly.
@dataclass(frozen=True)
class Emission:
    """One thing the renderer must draw, identified by where it came from."""

    item: str
    block: int
    kind: str
    text: str | None = None
    items: tuple[str, ...] | None = None
    url: str | None = None
    occurrence: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "item": self.item,
            "block": self.block,
            "kind": self.kind,
            "text": self.text,
            "items": list(self.items) if self.items is not None else None,
            "url": self.url,
            "occurrence": self.occurrence,
        }


@dataclass(frozen=True)
class Unresolved:
    """A source block the engine cannot render. It is named, never skipped."""

    item: str
    block: int
    kind: str

    def as_dict(self) -> dict[str, Any]:
        return {"item": self.item, "block": self.block, "kind": self.kind}


@dataclass(frozen=True)
class Repeat:
    """Emphasis text that repeats a sentence already printed in the reading flow."""

    item: str
    block: int
    device: str
    text: str
    value: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "item": self.item,
            "block": self.block,
            "device": self.device,
            "text": self.text,
            "value": self.value,
        }


@dataclass(frozen=True)
class Omission:
    """An item held out of the slice, with the reason it was held."""

    item: str
    title: str
    reason: Reason

    def as_dict(self) -> dict[str, Any]:
        return {"item": self.item, "title": self.title, "reason": self.reason.as_dict()}


@dataclass(frozen=True)
class PageIdentity:
    """What a page must print as its running title: the name of the piece it opens with.

    The ledger carries it so the plan cannot name a page after material that is not its
    first body block. A witness may not write the plan; it may refuse it.
    """

    number: int
    first_block: int
    title: str

    def as_dict(self) -> dict[str, Any]:
        return {"number": self.number, "first_block": self.first_block, "title": self.title}


@dataclass(frozen=True)
class Ledger:
    item: str
    reading: tuple[Emission, ...]
    repeats: tuple[Repeat, ...]
    omissions: tuple[Omission, ...]
    unresolved: tuple[Unresolved, ...] = ()
    excluded: tuple[Emission, ...] = ()
    pages: tuple[PageIdentity, ...] = ()

    @property
    def pictures(self) -> tuple[Emission, ...]:
        return tuple(row for row in self.reading if row.kind == "image")

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": 1,
            "item": self.item,
            "reading": [row.as_dict() for row in self.reading],
            "pictures": [row.as_dict() for row in self.pictures],
            "repeats": [row.as_dict() for row in self.repeats],
            "omissions": [row.as_dict() for row in self.omissions],
            "unresolved": [row.as_dict() for row in self.unresolved],
            "excluded": [row.as_dict() for row in self.excluded],
            "pages": [row.as_dict() for row in self.pages],
        }

def _body(contract: Contract, item: str | None = None) -> Sequence[Mapping[str, Any]]:
    """One item's body: the one a page's indices index. No item means the lead."""
    rows = contract.source["items"]
    return [*next(r["body"] for r in rows if str(r["id"]) == (item or contract.lead.item))]


def emission_ledger(contract: Contract, item: str | None = None) -> Ledger:
    """Account for every source block the pages claim, plus the repeats on top.

    The ledger walks the **source** in source order and asks the pages only which blocks
    print. Walking the pages would make the ledger's idea of order the paginator's idea of
    order, so a page that reordered its own material would be compared with itself and agree.
    """
    wanted = item or contract.lead.item
    body = _body(contract, wanted)
    pages = tuple(p for p in contract.pages if (p.item or contract.lead.item) == wanted)
    printed = {
        index for page in pages for span in page.ranges for index in range(span.start, span.end)
    }
    reading: list[Emission] = []
    unresolved: list[Unresolved] = []
    seen_images = 0

    for index, block in enumerate(body):
        if index in printed:
            kind = str(block.get("kind") or "")
            if kind in PROSE_KINDS and block.get("text"):
                reading.append(Emission(wanted, index, kind, text=str(block["text"])))
            elif kind == "list" and block.get("items"):
                reading.append(
                    Emission(
                        wanted,
                        index,
                        "list",
                        items=tuple(str(row) for row in block["items"]),
                    )
                )
            elif kind == "image" and block.get("url"):
                reading.append(
                    Emission(
                        wanted,
                        index,
                        "image",
                        url=str(block["url"]),
                        occurrence=seen_images,
                    )
                )
                seen_images += 1
            else:
                unresolved.append(Unresolved(wanted, index, kind or "unknown"))

    repeats: list[Repeat] = []
    for name in ("pull_quote", "figure"):
        device = contract.devices_of(wanted).get(name)
        payload = device.payload if device else None
        if device is None or not device.used or payload is None:
            continue
        value: str | None = None
        if isinstance(payload, Figure):
            text = payload.clause
            value = payload.value
        elif isinstance(payload, Sentence):
            text = payload.text
        else:  # pragma: no cover - the payload union is closed
            continue
        repeats.append(Repeat(wanted, payload.range.start, name, text, value))

    held = [r for r in contract.held if item in (None, r.item)]
    omissions = tuple(Omission(r.item, r.title, r.reason) for r in held)
    excluded = tuple(
        Emission(
            wanted,
            index,
            str(body[index].get("kind") or "unknown"),
            text=str(body[index]["text"]) if body[index].get("text") else None,
            url=str(body[index]["url"]) if body[index].get("url") else None,
        )
        for row in contract.exclusions
        if (row.item or contract.lead.item) == wanted
        for index in range(row.start, min(row.end, len(body)))
    )
    return Ledger(
        wanted,
        tuple(reading),
        tuple(repeats),
        omissions,
        tuple(unresolved),
        excluded,
        tuple(
            PageIdentity(
                page.number,
                page.identity_block if page.identity_block is not None else page.ranges[0].start,
                own_title(page.segment),
            )
            for page in pages
            if page.ranges
        ),
    )


def _plan_rows(plan: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    rows: list[Mapping[str, Any]] = []
    for page in plan.get("pages") or ():
        for region in page.get("regions") or ():
            rows.extend(region.get("blocks", {}).get("body") or ())
    return rows


def _accountable(rows: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Rows that carry source identity. An unsupported marker is named, not counted."""
    return [row for row in rows if row.get("kind") != "unsupported"]


def _deferred(rows: Sequence[Mapping[str, Any]]) -> frozenset[int]:
    """Blocks that print on a later page than their source position, with a recorded reason.

    A picture that cannot print at or above its legibility floor on the page it arrived at
    defers to the next page, and the text takes the room it left (`pagination.picture-deferred`).
    That is a deliberate departure from reading order, so the position test steps around it —
    and only around it. The block is still required to print exactly once, and every other
    block is still compared in order.
    """
    return frozenset(
        int(row["block"])
        for row in rows
        if row.get("deferred_from_page") or row.get("deferred_from")
    )


def part_index(row: Mapping[str, Any]) -> int | None:
    """Which piece of a continued paragraph this row is, in either artifact's spelling.
    The plan states the piece as a record (`{"index": 2, "of": 2, ...}`); the drawn page states
    it as the number the renderer wrote (`data-part="2"`). One reader for both, so the join
    cannot work on one artifact and silently not on the other.
    """
    part = row.get("part")
    if isinstance(part, Mapping):
        index = part.get("index")
        return int(index) if index is not None else None
    return int(part) if part is not None else None


def _join_continued(rows: Sequence[Mapping[str, Any]], *, drawn: bool) -> list[Mapping[str, Any]]:
    """Two rows that are one block: a paragraph the paginator continued.

    The renderer marks each half with `part` and both rows carry the same block id, so the pair
    reads as one block here — which is what lets the ledger compare a continued paragraph with
    its source in one piece instead of reporting a count, an extra and a duplicate. A split the
    plan does not name arrives as two unmarked rows and stays three findings: the exemption is
    the record, not the shape of the page.

    The two rows need not be adjacent in the artifact: the join pairs a second half with the
    first half of the same block wherever it came, and the block keeps the first half's place in
    the reading order. That is a statement about *counting* one block, not a licence to separate
    the halves on the page: `_compare_continuity` reads the drawn order and refuses a block
    printed between them. Two checks, two questions, each with one home.

    The two artifacts carry different things, so the join reads them differently. The plan states
    one text per block — the source's own words — on both pieces, because the cut is a line the
    page has room for, not a number of characters the planner may guess: its join keeps that one
    text. The drawn page carries the two halves the renderer actually cut, and only their join can
    be compared with the source word for word.
    """
    joined: list[Mapping[str, Any]] = []
    heads: dict[Any, int] = {}
    for row in rows:
        index = part_index(row)
        block = row.get("block")
        if index == 1:
            # The first half keeps the block's place in the reading order.
            heads[block] = len(joined)
            joined.append(dict(row))
            continue
        if index == 2 and block in heads:
            at = heads.pop(block)
            head = joined[at]
            joined[at] = {
                **head,
                # The plan states one text for the block; the drawn page carries the two halves
                # the renderer cut. Joining them adds nothing: each piece is a slice of the
                # source at the offset the renderer states, so the concatenation *is* the
                # source. A space inserted here would hide the whitespace this check proves.
                "text": (
                    f"{head.get('text') or ''}{row.get('text') or ''}"
                    if drawn
                    else head.get("text")
                ),
                "part": None,
                "joined": drawn,
            }
            continue
        joined.append(dict(row))
    return joined


def _compare_reading(
    ledger: Ledger, rows: Sequence[Mapping[str, Any]], *, drawn: bool
) -> list[Finding]:
    """Every block once, in order, with its full text: the ledger against what is drawn."""
    findings: list[Finding] = []
    scope = "ledger.drawn" if drawn else "ledger"
    all_rows = _accountable(_join_continued(rows, drawn=drawn))
    deferred = _deferred(all_rows)
    # Removed from both sides, so the misalignment a deferral creates does not re-pair every
    # block after it. What moved is named by its own record; what did not must still line up.
    expected = [row for row in ledger.reading if row.block not in deferred]
    got = [row for row in all_rows if int(row.get("block") or -1) not in deferred]

    if len(got) != len(expected):
        findings.append(Finding(f"{scope}.count", {"expected": len(expected), "drawn": len(got)}))

    for position, row in enumerate(got):
        block = row.get("block")
        wanted = expected[position] if position < len(expected) else None
        if wanted is None:
            findings.append(Finding(f"{scope}.extra", {"block": block, "position": position}))
            continue
        if block != wanted.block:
            findings.append(
                Finding(
                    f"{scope}.order",
                    {"position": position, "expected_block": wanted.block, "drawn_block": block},
                )
            )
        if wanted.kind == "image":
            continue
        if wanted.kind == "list":
            got_items = tuple(str(item) for item in row.get("items") or ())
            if not got_items:
                findings.append(Finding(f"{scope}.items-missing", {"block": wanted.block}))
            elif got_items != wanted.items:
                findings.append(
                    Finding(
                        f"{scope}.items-mismatch",
                        {
                            "block": wanted.block,
                            "expected": list(wanted.items or ()),
                            "drawn": list(got_items),
                        },
                    )
                )
            continue
        text = row.get("text")
        wanted_text = str(wanted.text)
        if not text:
            findings.append(
                Finding(f"{scope}.text-missing", {"block": wanted.block, "position": position})
            )
        elif text != wanted_text:
            code = (
                f"{scope}.text-truncated"
                if wanted_text.startswith(str(text))
                else f"{scope}.text-mismatch"
            )
            findings.append(
                Finding(
                    code,
                    {
                        "block": wanted.block,
                        "source_chars": len(str(wanted.text)),
                        "drawn_chars": len(str(text)),
                    },
                )
            )

    seen = [row.get("block") for row in all_rows]
    for wanted in expected:
        if wanted.block not in seen:
            findings.append(
                Finding(f"{scope}.missing", {"block": wanted.block, "kind": wanted.kind})
            )
    duplicates = sorted({block for block in seen if seen.count(block) > 1 and block is not None})
    if duplicates:
        findings.append(Finding(f"{scope}.duplicated", {"blocks": duplicates}))
    return findings


def cut_in_characters(text: str, offset: int) -> int | None:
    """The character index the renderer's `offset` names, or None if it names no position.

    The renderer cuts a paragraph at a word boundary found with a JavaScript string index, so the
    offset it states counts **UTF-16 code units**: `"\U0001F600".length` is 2 there and
    `len("\U0001F600")` is 1 here. One conversion, in this one place, where the number changes
    language. An offset that falls inside a surrogate pair names no character in the source, so it
    is refused rather than rounded to a neighbour the renderer never cut at.
    """
    if offset < 0:
        return None
    encoded = text.encode("utf-16-le")
    if 2 * offset > len(encoded):
        return None
    try:
        return len(encoded[: 2 * offset].decode("utf-16-le"))
    except UnicodeDecodeError:
        return None


def _compare_split(drawn: Mapping[str, Any], ledger: Ledger) -> list[Finding]:
    """Each half of a continued paragraph is its own slice of the source, unchanged.

    The renderer cuts at a line boundary and states the source offset it cut at in UTF-16 code
    units, so the two halves are `source[:cut]` and `source[cut:]` at the character index that
    offset names. Comparing that pair catches what a normalised comparison cannot: an NBSP
    flattened to a space, a double space collapsed, a curly quote straightened. Each half is
    compared **without normalising whitespace**, because the whitespace is part of what the source
    said.
    """
    findings: list[Finding] = []
    source_text = {row.block: str(row.text) for row in ledger.reading if row.kind in PROSE_KINDS}
    halves: dict[int, dict[int, Mapping[str, Any]]] = {}
    for _, row in _rows_by_page(drawn, page_key="id"):
        index = part_index(row)
        if index is None or row.get("block") is None:
            continue
        halves.setdefault(int(row["block"]), {})[index] = row
    for block, pieces in halves.items():
        wanted = source_text.get(block)
        if wanted is None:
            continue
        named = False
        for index, row in sorted(pieces.items()):
            offset = row.get("split_offset_utf16")
            if offset is None:
                findings.append(
                    Finding(
                        "ledger.drawn.split-offset-unstated",
                        {
                            "block": block,
                            "part": index,
                            "why": "a half of a continued paragraph must state where it was cut, "
                            "or nothing can tell a faithful split from a re-joined one",
                        },
                    )
                )
                continue
            cut = cut_in_characters(wanted, int(offset))
            if cut is None:
                # One fact, one finding: both halves state the same offset.
                if named:
                    continue
                named = True
                findings.append(
                    Finding(
                        "ledger.drawn.split-unit-boundary",
                        {
                            "block": block,
                            "offset_utf16": int(offset),
                            "source_units": len(wanted.encode("utf-16-le")) // 2,
                            "why": "the stated offset falls inside a surrogate pair: it names no "
                            "character, so it is not a place the source was cut",
                        },
                    )
                )
                continue
            wanted_slice = wanted[:cut] if index == 1 else wanted[cut:]
            drawn_text = "" if row.get("text") is None else str(row.get("text"))
            if drawn_text != wanted_slice:
                findings.append(
                    Finding(
                        "ledger.drawn.split-mismatch",
                        {
                            "block": block,
                            "part": index,
                            "offset_utf16": int(offset),
                            "cut_chars": cut,
                            "source_chars": len(wanted_slice),
                            "drawn_chars": len(drawn_text),
                            "why": "a half must be the source's own characters on its side of "
                            "the cut, compared without normalising whitespace",
                        },
                    )
                )
    return findings


def _compare_pictures(
    ledger: Ledger, rows: Sequence[Mapping[str, Any]], *, drawn: bool
) -> list[Finding]:
    """Pictures are occurrences *and* identities: the number alone proves nothing."""
    findings: list[Finding] = []
    scope = "ledger.drawn" if drawn else "ledger"
    field = "src" if drawn else "url"
    wanted = {row.occurrence: row for row in ledger.pictures}
    got = [row for row in _accountable(rows) if row.get("kind") == "image"]
    drawn_occurrences = [row.get("occurrence") for row in got]

    for occurrence, row in wanted.items():
        if occurrence not in drawn_occurrences:
            findings.append(
                Finding(
                    f"{scope}.picture-missing",
                    {"occurrence": occurrence, "block": row.block, "url": row.url},
                )
            )
            continue
        actual = next(item for item in got if item.get("occurrence") == occurrence)
        actual_url = actual.get(field) or actual.get("url")
        if actual_url is None:
            findings.append(
                Finding(
                    f"{scope}.picture-identity-unstated",
                    {"occurrence": occurrence, "block": row.block},
                )
            )
        elif asset_identity(str(actual_url)) != asset_identity(str(row.url or "")):
            findings.append(
                Finding(
                    f"{scope}.picture-{'src' if drawn else 'url'}-mismatch",
                    {
                        "occurrence": occurrence,
                        "block": row.block,
                        "expected": row.url,
                        "drawn": actual_url,
                    },
                )
            )
    for occurrence in drawn_occurrences:
        if occurrence is not None and occurrence not in wanted:
            findings.append(Finding(f"{scope}.picture-extra", {"occurrence": occurrence}))
    counts = {
        occurrence: drawn_occurrences.count(occurrence) for occurrence in set(drawn_occurrences)
    }
    for occurrence, count in counts.items():
        if occurrence is not None and count > 1:
            findings.append(
                Finding(f"{scope}.picture-duplicated", {"occurrence": occurrence, "draws": count})
            )
    return findings


def _source_text(ledger: Ledger, block: int) -> str | None:
    for row in ledger.reading:
        if row.block == block and row.kind in PROSE_KINDS:
            return row.text
    return None


def _repeat_findings(ledger: Ledger) -> list[Finding]:
    """The repeat must be text its cited source block actually carries."""
    findings: list[Finding] = []
    for repeat in ledger.repeats:
        source = _source_text(ledger, repeat.block)
        if source is None:
            findings.append(
                Finding(
                    "ledger.repeat-not-in-source",
                    {"device": repeat.device, "block": repeat.block, "why": "no-source-block"},
                )
            )
        elif repeat.text not in source:
            findings.append(
                Finding(
                    "ledger.repeat-not-in-source",
                    {"device": repeat.device, "block": repeat.block, "text": repeat.text[:60]},
                )
            )
        elif repeat.value is not None and repeat.value not in repeat.text:
            findings.append(
                Finding(
                    "ledger.repeat-not-in-source",
                    {"device": repeat.device, "block": repeat.block, "value": repeat.value},
                )
            )
    return findings


def _compare_repeats(ledger: Ledger, plan: Mapping[str, Any]) -> list[Finding]:
    """The plan's repeats must be labelled, and must be the ledger's repeated text."""
    findings: list[Finding] = []
    wanted = {repeat.device: repeat for repeat in ledger.repeats}
    printed: dict[str, list[str]] = {}

    for page in plan.get("pages") or ():
        for region in page.get("regions") or ():
            if region.get("pull_quote"):
                printed.setdefault("pull_quote", []).append(str(region["pull_quote"]))
                if region.get("repeat") is not True:
                    findings.append(
                        Finding(
                            "ledger.repeat-unlabelled",
                            {"device": "pull_quote", "page": page.get("number")},
                        )
                    )
            if region.get("role") == "stat":
                printed.setdefault("figure", []).append(str(region.get("clause") or ""))
                if region.get("repeat") is not True:
                    findings.append(
                        Finding(
                            "ledger.repeat-unlabelled",
                            {"device": "figure", "page": page.get("number")},
                        )
                    )
                if (
                    printed["figure"]
                    and wanted.get("figure")
                    and str(region.get("clause") or "") not in wanted["figure"].text
                ):
                    findings.append(
                        Finding(
                            "ledger.repeat-not-in-source",
                            {"device": "figure", "clause": str(region.get("clause") or "")[:60]},
                        )
                    )

    for device, repeat in wanted.items():
        if device not in printed:
            findings.append(
                Finding("ledger.repeat-missing", {"device": device, "block": repeat.block})
            )
            continue
        for text in printed[device]:
            if text != repeat.text:
                findings.append(
                    Finding(
                        "ledger.repeat-not-in-source",
                        {"device": device, "block": repeat.block, "text": text[:60]},
                    )
                )
    return findings


def _compare_drawn_repeats(ledger: Ledger, drawn: Mapping[str, Any]) -> list[Finding]:
    """The rendered repeat is checked for text and label, not for the plan's flag."""
    findings: list[Finding] = []
    wanted = {repeat.device: repeat for repeat in ledger.repeats}
    shown: dict[str, list[Mapping[str, Any]]] = {}
    for page in drawn.get("pages") or ():
        for repeat in page.get("repeats") or ():
            shown.setdefault(str(repeat.get("device")), []).append(repeat)

    for device, repeat in wanted.items():
        entries = shown.get(device, [])
        if not entries:
            findings.append(Finding("ledger.drawn.repeat-missing", {"device": device}))
            continue
        for entry in entries:
            text = str(entry.get("clause") if device == "figure" else entry.get("text") or "")
            if text != repeat.text:
                findings.append(
                    Finding(
                        "ledger.drawn.repeat-mismatch",
                        {"device": device, "block": repeat.block, "drawn": text[:60]},
                    )
                )
            if device == "figure" and repeat.value is not None:
                drawn_value = str(entry.get("value") or "")
                if drawn_value != repeat.value:
                    findings.append(
                        Finding(
                            "ledger.drawn.repeat-value-mismatch",
                            {"device": device, "expected": repeat.value, "drawn": drawn_value},
                        )
                    )
            if str(entry.get("label") or "").strip().lower() != REPEAT_LABEL:
                findings.append(
                    Finding(
                        "ledger.drawn.repeat-unlabelled",
                        {"device": device, "label": entry.get("label")},
                    )
                )
    for device in shown:
        if device not in wanted:
            findings.append(Finding("ledger.drawn.repeat-extra", {"device": device}))
    return findings


def _compare_omissions(ledger: Ledger, plan: Mapping[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    named = [row.get("title") for page in plan.get("pages") or () for row in page.get("list") or ()]
    for rows in plan.get("held_omitted") or ():
        named.extend(rows)
    for omission in ledger.omissions:
        if omission.title not in named:
            findings.append(Finding("ledger.omission-unstated", {"item": omission.item}))
    return findings


def _unsupported_findings(ledger: Ledger) -> list[Finding]:
    return [
        Finding("ledger.unsupported-kind", {"block": row.block, "kind": row.kind, "item": row.item})
        for row in ledger.unresolved
    ]


def _rows_by_page(
    document: Mapping[str, Any], *, page_key: str
) -> list[tuple[int, Mapping[str, Any]]]:
    """Every drawn body row with the page it is drawn on, in drawn order.

    The plan numbers its pages `number`; the probe numbers them `id`. The key is passed in by
    the caller that already knows which artifact it holds, and its absence is an error rather
    than an empty list: reading the wrong key silently is how `manifest.page_balance` measured
    nothing on all 84 rows.
    """
    rows: list[tuple[int, Mapping[str, Any]]] = []
    for page in document.get("pages") or ():
        if page_key not in page:
            raise KeyError(f"page {page!r} has no {page_key!r}: its blocks cannot be placed")
        number = page_number(page[page_key])
        for region in page.get("regions") or ():
            rows.extend((number, row) for row in region.get("blocks", {}).get("body") or ())
        rows.extend((number, row) for row in page.get("blocks") or ())
    return rows


def _compare_continuity(
    document: Mapping[str, Any], *, page_key: str, scope: str
) -> list[Finding]:
    """The two halves of a continued paragraph are neighbours in the drawn order.

    A paragraph the paginator continued is one sentence cut in two, and the reader meets the
    second piece next or not at all: `long-read`'s phone front ended mid-block 5 while page 2
    opened with the deferred lead photograph and printed the rest of block 5 underneath it, so
    the sentence ran behind a picture. Nothing refused it — `_join_continued` *pairs* the halves
    wherever they came, which is how the ledger reconciled that page as clean. The join answers
    "one block, how much text"; this answers "did anything print between the halves", and names
    the block, both pages and the block that interrupted it.
    """
    findings: list[Finding] = []
    rows = _rows_by_page(document, page_key=page_key)
    for position, (page, row) in enumerate(rows):
        if part_index(row) != 1 or row.get("block") is None:
            continue
        block = int(row["block"])
        if position + 1 >= len(rows):
            findings.append(Finding(f"{scope}.continued-cut", {"block": block, "page": page}))
            continue
        next_page, next_row = rows[position + 1]
        following = next_row.get("block")
        if (following is not None and int(following) == block) and part_index(next_row) == 2:
            continue
        findings.append(
            Finding(
                f"{scope}.continued-interrupted",
                {
                    "block": block,
                    "from_page": page,
                    "to_page": next_page,
                    "interrupted_by": following,
                    "interrupted_kind": next_row.get("kind"),
                    "why": "a continued paragraph's halves must print one after the other, "
                    "with nothing drawn between them",
                },
            )
        )
    return findings


def _compare_source_order(
    document: Mapping[str, Any], *, page_key: str, scope: str
) -> list[Finding]:
    """Source order across a page break: a heading may not print above the divider it follows.

    `long-read` A4 printed block 35, the next story's title, on page 6, while block 24, the
    cube divider that precedes it in the ledger, waited on page 7. The paginator deferred the
    picture to the next page and kept filling the page it left, so a reader met the new story's
    title before the divider that ends the old one. Nothing reported it: `_compare_reading`
    steps around deferred blocks by design, so the pair was never compared at all.

    A recorded move may push material **later**; it may never pull material earlier. A picture
    is the one thing that moves later on purpose, in two recorded shapes: it waits on the front
    for the reader's start (`reserved_px` in the deferral record names the room it left), and on
    any page it prints behind the tail of the paragraph it could not sit beside, because the two
    halves of a continued paragraph keep nothing between them. Those two states are not a
    reorder; everything else is, and it names both blocks and both pages.
    """
    findings: list[Finding] = []
    highest: tuple[int, int] | None = None
    previous: Mapping[str, Any] | None = None
    for page, row in _rows_by_page(document, page_key=page_key):
        if row.get("kind") == "unsupported" or row.get("block") is None:
            continue
        block = int(row["block"])
        if highest is not None and block < highest[0]:
            waited = row.get("deferred_from_page") or row.get("deferred_from")
            # The front's reader's start, or a continued paragraph's second half, is what a
            # deferred picture may print behind. `part_index` is the drawn spelling and the
            # plan's, so the exemption cannot hold on one artifact and not the other.
            behind_tail = previous is not None and part_index(previous) == 2
            if not (waited and (int(waited) == 1 or behind_tail)):
                findings.append(
                    Finding(
                        f"{scope}.order-across-pages",
                        {
                            "block": block,
                            "page": page,
                            "before_block": highest[0],
                            "before_page": highest[1],
                            "why": "a block printed after a later-numbered block, which is "
                            "material pulled earlier than its source position",
                        },
                    )
                )
        if highest is None or block > highest[0]:
            highest = (block, page)
        previous = row
    return findings


def _compare_identity(ledger: Ledger, plan: Mapping[str, Any]) -> list[Finding]:
    """A page's running title must be the name of the piece its first body block belongs to.

    `long-read` A4 page 6 printed "The OpenAI Saudi spy caper" over the previous story's
    tail. Nothing refused it, because the ledger reconciled blocks and pictures and never the
    one word a reader reads first. This is that refusal: the title is compared with the block
    it sits above, and a page named for material that starts later is a finding.
    """
    findings: list[Finding] = []
    wanted = {row.number: row for row in ledger.pages}
    for page in plan.get("pages") or ():
        blocks = [
            row.get("block")
            for region in page.get("regions") or ()
            for row in region.get("blocks", {}).get("body") or ()
            if row.get("block") is not None
        ]
        if not blocks:
            continue
        identity = wanted.get(int(page.get("number") or 0))
        if identity is None:
            continue
        printed = str(page.get("running_title") or "")
        if printed != identity.title:
            findings.append(
                Finding(
                    "ledger.identity",
                    {
                        "page": identity.number,
                        "running_title": printed,
                        "expected_title": identity.title,
                        "first_block": identity.first_block,
                        "drawn_first_block": blocks[0],
                    },
                )
            )
    return findings


def reconcile(
    ledger: Ledger,
    *,
    plan: Mapping[str, Any] | None = None,
    drawn: Mapping[str, Any] | None = None,
) -> list[Finding]:
    """Every way the rendered pages stop accounting for the ledger. Empty means clean."""
    if plan is None and drawn is None:
        raise ValueError("reconcile needs a plan or a drawn document")

    findings: list[Finding] = list(_unsupported_findings(ledger)) + _repeat_findings(ledger)
    if plan is not None:
        rows = _plan_rows(plan)
        findings.extend(_compare_reading(ledger, rows, drawn=False))
        findings.extend(_compare_pictures(ledger, rows, drawn=False))
        findings.extend(_compare_repeats(ledger, plan))
        findings.extend(_compare_omissions(ledger, plan))
        findings.extend(_compare_identity(ledger, plan))
        findings.extend(_compare_source_order(plan, page_key="number", scope="ledger"))
        findings.extend(_compare_continuity(plan, page_key="number", scope="ledger"))
    if drawn is not None:
        rows = [row for page in drawn.get("pages") or () for row in page.get("blocks") or ()]
        findings.extend(_compare_source_order(drawn, page_key="id", scope="ledger.drawn"))
        findings.extend(_compare_continuity(drawn, page_key="id", scope="ledger.drawn"))
        findings.extend(_compare_reading(ledger, rows, drawn=True))
        findings.extend(_compare_pictures(ledger, rows, drawn=True))
        findings.extend(_compare_split(drawn, ledger))
        findings.extend(_compare_drawn_repeats(ledger, drawn))
    return findings


def dom_check(
    ledger: Ledger,
    drawn: Mapping[str, Any],
    *,
    plan_sha256: str,
    surface_sha256: str,
) -> tuple[str, list[Finding]]:
    """Reconcile the DOM only when it is bound to this plan and this renderer.

    A snapshot with no binding, or one taken from an older plan or an older renderer,
    is not evidence for or against the current page: it is not checked. Reporting it as
    "zero findings" would claim evidence that does not exist.
    """
    if not drawn.get("plan_sha256") or not drawn.get("surface_sha256"):
        return "missing-binding", []
    if drawn["plan_sha256"] != plan_sha256:
        return "stale-plan", []
    if drawn["surface_sha256"] != surface_sha256:
        return "stale-surface", []
    return "current", reconcile(ledger, drawn=drawn)
