"""The drawn page's own reconciliation: what a reader receives, proved against the source.

`ledger.py` reconciles the plan and the drawn page against the source, and most of its checks are
one function serving both scopes because the question is the same. Five questions are not: they
exist only for the page the browser drew, and one of them had no check at all until it was named
in the register. They live here, so the plan's reconciliation keeps one responsibility and the
drawn pass keeps its own.

The direction of the import is one way: this module reads `ledger`'s ledger type and its two
readers, and `ledger.reconcile` imports this module inside the function, when both exist.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from app.composition.intent.ledger import (
    PROSE_KINDS,
    REPEAT_LABEL,
    Ledger,
    _rows_by_page,
    _source_text,
)
from app.composition.intent.terms import Finding, page_number

#: What a drawn row may be called and still be reconciled. `unsupported` is the marker the plan
#: writes for a source block no policy covers: the browser draws the marker, so it is a stated
#: kind. A row drawn with any other name is a block whose content the ledger has no reading for,
#: and `ledger.drawn.unsupported-kind` exists to say so instead of passing it by.
DRAWN_KINDS: Final[frozenset[str]] = PROSE_KINDS | {"list", "image", "unsupported"}


def _compare_drawn_identity(ledger: Ledger, drawn: Mapping[str, Any]) -> list[Finding]:
    """The running head the page prints must name the piece its first body block belongs to.

    The plan check below reads the plan's `running_title`. That proves the field was written, not
    what a reader reads: the renderer draws `page.running_title || page.role || ""` in one node, so
    a plan that names a page correctly still leaves the reader with another story's head if the
    renderer picks the role instead. This reads the drawn string, from the one field the probe
    states it in (`cues.head_fit.running_text`).

    An absent `cues`, or an absent `running_text`, means the snapshot cannot state the head — a
    snapshot taken before the probe read one of them. That is not a page that printed nothing. An
    empty string *is* stated, and it is a finding.
    """
    findings: list[Finding] = []
    wanted = {row.number: row for row in ledger.pages}
    for page in drawn.get("pages") or ():
        identity = wanted.get(page_number(page.get("id")))
        if identity is None:
            continue
        cues = page.get("cues")
        head = cues.get("head_fit") if isinstance(cues, Mapping) else None
        if not isinstance(head, Mapping) or "running_text" not in head:
            continue
        printed = str(head.get("running_text") or "")
        if printed == identity.title:
            continue
        blocks = [
            row.get("block") for row in page.get("blocks") or () if row.get("block") is not None
        ]
        findings.append(
            Finding(
                "ledger.drawn.identity",
                {
                    "page": identity.number,
                    "running_title": printed,
                    "expected_title": identity.title,
                    "first_block": identity.first_block,
                    "drawn_first_block": blocks[0] if blocks else None,
                    "why": "the running head the page draws is not the name of the piece its "
                    "first block belongs to",
                },
            )
        )
    return findings


def _compare_drawn_omissions(ledger: Ledger, drawn: Mapping[str, Any]) -> list[Finding]:
    """A story the paper held back must be on the held list the close page prints.

    `_compare_omissions` asks the plan whether it names the held title. The reader's question is
    whether the drawn page prints it, and the drawn page states its held list as the rows of
    `.held-list` (`page.held`), each row one concatenation of the title and its cost. So the title
    is looked for **inside** a row, not compared with it: the row also carries the blocks and the
    reason, and requiring an exact match would refuse every real held row.

    No page stating `held` at all means the snapshot says nothing about the close page; that is a
    capability gap, not a silent omission. An empty list is stated, and then every omission is
    unstated.
    """
    stated = False
    rows: list[str] = []
    for page in drawn.get("pages") or ():
        held = page.get("held")
        if held is None:
            continue
        stated = True
        rows.extend(str(row) for row in held)
    if not stated:
        return []
    printed = " ".join(rows)
    return [
        Finding(
            "ledger.drawn.omission-unstated",
            {
                "item": omission.item,
                "title": omission.title,
                "held_rows": len(rows),
                "why": "the paper held this story back and the close page does not name it",
            },
        )
        for omission in ledger.omissions
        if str(omission.title) not in printed
    ]


def _compare_drawn_kinds(drawn: Mapping[str, Any]) -> list[Finding]:
    """A drawn row whose kind the ledger has no policy for is named, not stepped around.

    `_accountable` drops the plan's own `unsupported` marker before comparing, which is right: the
    marker is the plan saying it cannot account for the block, and `ledger.unsupported-kind`
    already reports that. A **drawn** row of any other kind is a second fact: the browser held
    something in the body whose text, rows and pictures no check reads, so the page can print it
    and reconcile clean. This names the row by page, block and kind.

    A row drawn with no `kind` states nothing to classify (the probe did not read `data-kind`),
    which is a snapshot capability gap and not this code.
    """
    findings: list[Finding] = []
    for page, row in _rows_by_page(drawn, page_key="id"):
        kind = row.get("kind")
        if kind is None or str(kind) in DRAWN_KINDS:
            continue
        findings.append(
            Finding(
                "ledger.drawn.unsupported-kind",
                {
                    "block": row.get("block"),
                    "kind": str(kind),
                    "page": page,
                    "why": "the page drew a block of a kind the ledger has no reading for",
                },
            )
        )
    return findings


def _compare_drawn_repeat_sources(ledger: Ledger, drawn: Mapping[str, Any]) -> list[Finding]:
    """A repeat the page prints must be words its cited source block carries.

    `_repeat_findings` proves that about the ledger's own record, and `_compare_drawn_repeats`
    proves that the page agrees with that record. Neither proves the drawn words are the
    **source's**: a record can be right and the drawing wrong in the same direction only if both
    were invented, and then the reader is shown a quotation the story never said. This reads the
    drawn repeat against the source block the ledger cites for that device, and names the words.

    A device the ledger holds no repeat for is `ledger.drawn.repeat-extra`, not this: there is no
    block to cite.
    """
    findings: list[Finding] = []
    wanted = {repeat.device: repeat for repeat in ledger.repeats}
    for page in drawn.get("pages") or ():
        for entry in page.get("repeats") or ():
            device = str(entry.get("device"))
            repeat = wanted.get(device)
            if repeat is None:
                continue
            source = _source_text(ledger, repeat.block)
            if source is None:
                continue
            printed = str(entry.get("clause") if device == "figure" else entry.get("text") or "")
            if printed and printed not in source:
                findings.append(
                    Finding(
                        "ledger.drawn.repeat-not-in-source",
                        {
                            "device": device,
                            "block": repeat.block,
                            "drawn": printed[:60],
                            "why": "the page prints an emphasised line that the source block it "
                            "cites does not carry",
                        },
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


def drawn_findings(ledger: Any, drawn: Mapping[str, Any]) -> list[Finding]:
    """Every reason the drawn page stops accounting for the ledger. Empty means clean."""
    return [
        *_compare_drawn_repeats(ledger, drawn),
        *_compare_drawn_identity(ledger, drawn),
        *_compare_drawn_omissions(ledger, drawn),
        *_compare_drawn_kinds(drawn),
        *_compare_drawn_repeat_sources(ledger, drawn),
    ]
