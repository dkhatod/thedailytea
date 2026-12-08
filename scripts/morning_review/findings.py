"""The judge's findings, read for the morning review: what the art law saw on each page.

The judge (`backend/app/curated/critic/art/`) states its findings in the plan the composer
writes, so one morning's bundle already carries them (`ORDER.md` C2). This module is only a
reading: it lifts the art findings of the A4 frame, puts each one on its page, and gives it the
paper's own words through `reason_words`. It decides nothing and measures nothing.

A finding states one rule (`code` = `<rule>.<what>`), one page, and one `severity` from
`styles/magazine/art.json`. A rule with no public sentence still prints: the code and its
numbers are the instrument's, and hiding them would make an unwritten rule invisible.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from reason_words import render  # pyrefly: ignore[missing-import]

#: The paper the review reads: the A4 frame's plan is the edition the reader gets.
FRAME = "a4"

#: Loudest first, so a page's one error is never buried under its warnings.
SEVERITY_ORDER = ("error", "warn", "note")


@dataclass(frozen=True)
class Finding:
    """One rule's statement about one page, in the shape the page renders."""

    page: int
    code: str
    severity: str
    params: Mapping[str, Any]
    sentence: str | None

    @property
    def rule(self) -> str:
        """The rule a finding belongs to: the code's first segment."""
        return self.code.split(".", 1)[0]


def of(bundle: Mapping[str, Any], words: Mapping[str, Any]) -> tuple[Finding, ...]:
    """Every art finding the A4 frame states, per page, deduplicated, loudest first."""
    frame = next(
        (row for row in bundle.get("frames") or [] if _frame_id(row) == FRAME),
        None,
    )
    found: dict[tuple[int, str], Finding] = {}
    for row in (frame or {}).get("findings") or []:
        if row.get("kind") != "art":
            continue
        params = row.get("params") or {}
        page = int(params.get("page") or row.get("page_n") or 0)
        code = str(row.get("code") or "")
        if not code:
            continue
        key = (page, code)
        if key in found:
            continue
        found[key] = Finding(
            page=page,
            code=code,
            severity=str(params.get("severity") or "note"),
            params=params,
            sentence=render(code, params, words),
        )
    return tuple(sorted(found.values(), key=lambda one: (one.page, _rank(one.severity), one.code)))


def _frame_id(row: Mapping[str, Any]) -> str:
    """The frame a bundle row states, or an empty name for a row that states none."""
    frame = row.get("frame")
    return str(frame.get("frame_id") or "") if isinstance(frame, Mapping) else ""


def _rank(severity: str) -> int:
    """Where a severity sits in the order; an unstated one ranks last."""
    return SEVERITY_ORDER.index(severity) if severity in SEVERITY_ORDER else len(SEVERITY_ORDER)


def on_page(rows: Iterable[Finding], page: int) -> tuple[Finding, ...]:
    """The findings about one page, in the order they print."""
    return tuple(row for row in rows if row.page == page)


def line(finding: Finding) -> str:
    """One finding as one line: its rule, its loudness, and the paper's own sentence."""
    stated = f"{finding.code} · {finding.severity}"
    if finding.sentence:
        return f"{stated} — {finding.sentence}"
    numbers = ", ".join(
        f"{key} {value}"
        for key, value in sorted(finding.params.items())
        if key not in {"severity", "page", "item"}
    )
    return f"{stated} — {numbers}" if numbers else stated


def page_lines(rows: Iterable[Finding], page: int) -> tuple[str, ...]:
    """The lines a page prints beside its image."""
    return tuple(line(finding) for finding in on_page(rows, page))


def summary(rows: Iterable[Finding]) -> str:
    """One line for the edition: how many findings, and which rules made them."""
    counted = tuple(rows)
    if not counted:
        return "The judge: no finding on this edition."
    on_pages = tuple(finding for finding in counted if finding.page)
    by_rule = Counter(finding.rule for finding in on_pages or counted)
    rules = " · ".join(f"{rule} {count}" for rule, count in sorted(by_rule.items()))
    pages = len({finding.page for finding in on_pages})
    loud = Counter(finding.severity for finding in counted)
    worst = ", ".join(f"{count} {name}" for name, count in loud.most_common())
    edition = tuple(finding for finding in counted if not finding.page)
    line = f"The judge: {len(counted)} finding(s) on {pages} page(s) — {rules} ({worst})."
    if edition:
        line += " About the edition: " + " ".join(
            finding.sentence or finding.code for finding in edition
        )
    return line


__all__ = ["FRAME", "SEVERITY_ORDER", "Finding", "line", "of", "on_page", "page_lines", "summary"]
