"""Shared vocabulary and helpers for the canonical layout invariants."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from app.curated.contracts.page_plan import Primitive

from .printed_policy import group_of
from .rules.rule_finding import RuleRow

BLIND_INTERIOR_GAP_SHARE = 0.25
BLIND_TRAILING_SHARE = 0.35
BLIND_COLUMN_HOLE_SHARE = 0.40
BLIND_COLUMN_BALANCE_RATIO = 2.5

DISPLAY_WIDOW_PX = 20.0

REPEAT_MIN_WORDS = 6

STORY_FAMILIES = frozenset({"body", "tail", "pull", "card", "exhibit", "feature"})
FLOW_FAMILIES = frozenset({"body", "tail"})

INVARIANT_CODES = (
    "edition.item_once",
    "edition.picture_once",
    "edition.text_repeat",
    "continuation.chain",
    "band.story_boundary",
    "title.complete_words",
    "title.widow_policy",
    "text.extent_in_box",
    "space.fill",
    "gallery.cell_floor",
    "contents.truth",
    "colophon.truth",
    "furniture.labels",
    "edition.order",
    "frames.parity",
)

FURNITURE_PAGE_SECTIONS = frozenset({"more", "contents", "cover"})
MORE_SECTION = "more"

REUSE_FAMILIES = frozenset(
    {
        "more",
        "preview",
        "band",
        "cover",
        "contents",
        "head",
        "tail",
        "continuation",
        "colophon",
        "note",
        "numbers",
    }
)

ELLIPSIS = ("\u2026", "...")
QUARTERS = {"\u00bc": 0.25, "\u00bd": 0.5, "\u00be": 0.75}
MINUTE = re.compile(r"(?P<whole>\d+(?:\.\d+)?)?(?P<frac>[\u00bc\u00bd\u00be])?\s*min\b")


@dataclass(frozen=True)
class InvariantFinding:
    """One layout invariant failure: canonical code, page/frame, measurement, threshold."""

    code: str
    page: int | None
    frame: str
    value: Any = None
    threshold: Any = None
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "page": self.page,
            "frame": self.frame,
            "value": self.value,
            "threshold": self.threshold,
            "blocker": True,
            "params": _jsonable(self.params),
        }


@dataclass(frozen=True)
class InvariantOutcome:
    """One frame's invariant reading: findings, measured classes and honest absences."""

    frame: str
    pages: int
    findings: tuple[InvariantFinding, ...]
    unmeasured: dict[str, str] = field(default_factory=dict)

    @property
    def verdict(self) -> str:
        return "blocked" if self.findings else "pass"

    def to_dict(self) -> dict[str, Any]:
        measured = [code for code in INVARIANT_CODES if code not in self.unmeasured]
        return {
            "frame": self.frame,
            "pages": self.pages,
            "measured": measured,
            "unmeasured": dict(sorted(self.unmeasured.items())),
            "findings": [one.to_dict() for one in self.findings],
            "verdict": self.verdict,
        }


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _finding(
    code: str,
    page: int | None,
    frame: str,
    *,
    value: Any = None,
    threshold: Any = None,
    check: str = "",
    **params: Any,
) -> InvariantFinding:
    if check:
        params["check"] = check
    return InvariantFinding(code, page, frame, value, threshold, params)


def _text_of(primitive: Primitive) -> str:
    return " ".join(line.text for line in primitive.lines)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", text.lower())).strip()


def _short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def _minutes(text: str) -> float | None:
    match = MINUTE.search(text.lower())
    if match is None:
        return None
    if match.group("whole") is None and match.group("frac") is None:
        return None
    whole = float(match.group("whole") or 0)
    frac = QUARTERS.get(match.group("frac") or "", 0.0)
    return whole + frac


def _story_ids(primitives: Sequence[Primitive]) -> set[str]:
    out: set[str] = set()
    for primitive in primitives:
        opened = primitive.open_item_id
        if isinstance(opened, str) and opened:
            out.add(opened)
        if (
            isinstance(primitive.item_id, str)
            and primitive.item_id
            and group_of(primitive) in STORY_FAMILIES
        ):
            out.add(primitive.item_id)
    return out


def _continues_story(previous: Sequence[Primitive], primitive: Primitive) -> bool:
    item = primitive.item_id
    if not isinstance(item, str) or not item:
        return False
    if item not in _story_ids(previous):
        return False
    family = group_of(primitive)
    if family in FLOW_FAMILIES:
        return True
    if family != "card":
        return False
    return not any(part.item_id == item and group_of(part) in FLOW_FAMILIES for part in previous)


def _map_rows(
    findings: list[InvariantFinding],
    code: str,
    frame: str,
    rows: Sequence[RuleRow],
    *,
    check: str,
) -> None:
    for row in rows:
        params = dict(row.params)
        params.setdefault("source_rule", row.code)
        findings.append(
            _finding(
                code,
                row.page,
                frame,
                value=params.get("count", params.get("measured", params.get("slack_px"))),
                threshold=params.get("limit_px", params.get("floor_px")),
                check=check,
                **params,
            )
        )
