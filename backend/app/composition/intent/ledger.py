"""The emission ledger: what a page actually rendered, reconciled.

`check_contract` proves that the *declared* ranges map to the source. That is not
enough: it passed while every picture was missing and every passage was empty, because
it never looked at what the renderer was told to draw. This module closes that gap.

The ledger is built from the contract, then reconciled twice:

1. against the plan (`surface_plan`), i.e. what the renderer was asked to draw;
2. against the drawn document (the DOM snapshot `harness-local/slice/probe-dom.mjs`
   writes), i.e. what the renderer actually drew.

It accounts, per item and in reading order, for:

* source body text printed as reading content (each block's full text, exactly once);
* repeated emphasis text, which is allowed but must be labelled a repeat;
* images by *occurrence index*, not by URL: two occurrences of one URL are two
  pictures, and one of them going missing is a finding;
* justified omissions (an item held out of the slice), under the existing policy;
* the final reading order itself.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from app.composition.intent.contract import (
    Contract,
    Figure,
    Finding,
    Reason,
    Sentence,
)

TEXT_KINDS: Final[frozenset[str]] = frozenset({"paragraph", "heading"})


@dataclass(frozen=True)
class Emission:
    """One thing the renderer must draw, identified by where it came from."""

    item: str
    block: int
    kind: str
    text: str | None = None
    url: str | None = None
    occurrence: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "item": self.item,
            "block": self.block,
            "kind": self.kind,
            "text": self.text,
            "url": self.url,
            "occurrence": self.occurrence,
        }


@dataclass(frozen=True)
class Repeat:
    """Emphasis text that repeats a sentence already printed in the reading flow."""

    item: str
    block: int
    device: str
    text: str

    def as_dict(self) -> dict[str, Any]:
        return {"item": self.item, "block": self.block, "device": self.device, "text": self.text}


@dataclass(frozen=True)
class Omission:
    """An item held out of the slice, with the reason it was held."""

    item: str
    title: str
    reason: Reason

    def as_dict(self) -> dict[str, Any]:
        return {"item": self.item, "title": self.title, "reason": self.reason.as_dict()}


@dataclass(frozen=True)
class Ledger:
    item: str
    reading: tuple[Emission, ...]
    repeats: tuple[Repeat, ...]
    omissions: tuple[Omission, ...]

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
        }


def _body(contract: Contract) -> Sequence[Mapping[str, Any]]:
    envelope = next(i for i in contract.source["items"] if i["id"] == contract.lead.item)
    return list(envelope.get("body") or ())


def emission_ledger(contract: Contract) -> Ledger:
    """Account for every source block the pages claim, plus the repeats on top."""
    body = _body(contract)
    reading: list[Emission] = []
    seen_images = 0

    for page in contract.pages:
        for span in page.ranges:
            for index in range(span.start, span.end):
                block = body[index]
                kind = str(block.get("kind") or "")
                if kind in TEXT_KINDS and block.get("text"):
                    reading.append(
                        Emission(contract.lead.item, index, kind, text=str(block["text"]))
                    )
                elif kind == "image" and block.get("url"):
                    reading.append(
                        Emission(
                            contract.lead.item,
                            index,
                            "image",
                            url=str(block["url"]),
                            occurrence=seen_images,
                        )
                    )
                    seen_images += 1

    repeats: list[Repeat] = []
    for name in ("pull_quote", "figure"):
        device = contract.devices.get(name)
        payload = device.payload if device else None
        if device is None or not device.used or payload is None:
            continue
        if isinstance(payload, Figure):
            text = payload.clause
        elif isinstance(payload, Sentence):
            text = payload.text
        else:  # pragma: no cover - the payload union is closed
            continue
        repeats.append(Repeat(contract.lead.item, payload.range.start, name, text))

    omissions = tuple(Omission(row.item, row.title, row.reason) for row in contract.held)
    return Ledger(contract.lead.item, tuple(reading), tuple(repeats), omissions)


def _plan_rows(plan: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    rows: list[Mapping[str, Any]] = []
    for page in plan.get("pages") or ():
        for region in page.get("regions") or ():
            rows.extend(region.get("blocks", {}).get("body") or ())
    return rows


def _compare_reading(
    ledger: Ledger, rows: Sequence[Mapping[str, Any]], *, drawn: bool
) -> list[Finding]:
    """Every block once, in order, with its full text: the ledger against what is drawn."""
    findings: list[Finding] = []
    scope = "ledger.drawn" if drawn else "ledger"
    expected = list(ledger.reading)
    got = list(rows)

    if len(got) != len(expected):
        findings.append(
            Finding(
                f"{scope}.count",
                {"expected": len(expected), "drawn": len(got)},
            )
        )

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
        text = row.get("text")
        if wanted.kind == "image":
            continue
        if not text:
            findings.append(
                Finding(f"{scope}.text-missing", {"block": wanted.block, "position": position})
            )
        elif text != wanted.text:
            code = (
                f"{scope}.text-truncated"
                if str(wanted.text).startswith(str(text))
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

    seen = [row.get("block") for row in got]
    for wanted in expected:
        if wanted.block not in seen:
            findings.append(
                Finding(f"{scope}.missing", {"block": wanted.block, "kind": wanted.kind})
            )
    duplicates = sorted({block for block in seen if seen.count(block) > 1 and block is not None})
    if duplicates:
        findings.append(Finding(f"{scope}.duplicated", {"blocks": duplicates}))
    return findings


def _compare_pictures(
    ledger: Ledger, rows: Sequence[Mapping[str, Any]], *, drawn: bool
) -> list[Finding]:
    """Pictures are occurrences, not URLs: one URL may be two pictures."""
    findings: list[Finding] = []
    scope = "ledger.drawn" if drawn else "ledger"
    wanted = {row.occurrence: row for row in ledger.pictures}
    got = [row for row in rows if row.get("kind") == "image"]

    drawn_occurrences = [row.get("occurrence") for row in got]
    for occurrence, row in wanted.items():
        if occurrence not in drawn_occurrences:
            findings.append(
                Finding(
                    f"{scope}.picture-missing",
                    {"occurrence": occurrence, "block": row.block, "url": row.url},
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


def _compare_repeats(ledger: Ledger, plan: Mapping[str, Any]) -> list[Finding]:
    """Emphasis text is a labelled repeat; it may not stand in for source text."""
    findings: list[Finding] = []
    wanted = {repeat.device: repeat for repeat in ledger.repeats}
    printed: set[str] = set()

    for page in plan.get("pages") or ():
        for region in page.get("regions") or ():
            if region.get("pull_quote"):
                printed.add("pull_quote")
                if region.get("repeat") is not True:
                    findings.append(
                        Finding(
                            "ledger.repeat-unlabelled",
                            {"device": "pull_quote", "page": page.get("number")},
                        )
                    )
            if region.get("role") == "stat":
                printed.add("figure")
                if region.get("repeat") is not True:
                    findings.append(
                        Finding(
                            "ledger.repeat-unlabelled",
                            {"device": "figure", "page": page.get("number")},
                        )
                    )
                clause = str(region.get("clause") or "")
                repeat = wanted.get("figure")
                if repeat and clause and clause not in repeat.text:
                    findings.append(
                        Finding(
                            "ledger.repeat-not-in-source",
                            {"device": "figure", "clause": clause[:60]},
                        )
                    )
    for device, repeat in wanted.items():
        if device not in printed:
            findings.append(
                Finding("ledger.repeat-missing", {"device": device, "block": repeat.block})
            )
    return findings


def _compare_omissions(ledger: Ledger, plan: Mapping[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    named = [row.get("title") for page in plan.get("pages") or () for row in page.get("list") or ()]
    for omission in ledger.omissions:
        if omission.title not in named:
            findings.append(Finding("ledger.omission-unstated", {"item": omission.item}))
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

    findings: list[Finding] = []
    if plan is not None:
        rows = _plan_rows(plan)
        findings.extend(_compare_reading(ledger, rows, drawn=False))
        findings.extend(_compare_pictures(ledger, rows, drawn=False))
        findings.extend(_compare_repeats(ledger, plan))
        findings.extend(_compare_omissions(ledger, plan))
    if drawn is not None:
        rows = [row for page in drawn.get("pages") or () for row in page.get("blocks") or ()]
        findings.extend(_compare_reading(ledger, rows, drawn=True))
        findings.extend(_compare_pictures(ledger, rows, drawn=True))
    return findings
