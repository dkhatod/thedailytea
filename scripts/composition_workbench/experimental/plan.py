"""The page plan: the one artifact between composition and drawing.

A plan is a page list, and each page is a device with regions. A region names
the source block range it prints, the type it prints at, and the grid box it
occupies. A hand-authored target and a generated edition are the same kind of
object, so the comparison is honest and the drawing has one input.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .figures import Figure


@dataclass(frozen=True, slots=True)
class Part:
    """A range of one item's original body blocks. Indices are original."""

    item_id: str
    start: int
    end: int

    def blocks(self) -> int:
        return self.end - self.start + 1


@dataclass(frozen=True, slots=True)
class Region:
    """One placement: a slot of a device, filled by one part."""

    slot: str
    role: str
    """How it prints: `lead`, `story`, `brief`, `continuation`, `plate`."""
    layout: str
    """The device's drawing treatment. The drawing owns the vocabulary."""
    span: int
    row: int
    rows: int
    part: Part
    col: int = 0
    type_role: str = "story"
    """The ladder step this region prints at: `display`, `lead`, `feature`,
    `story`, `brief`, `rail`. Hierarchy is a measured choice, not a CSS class."""
    drop_cap: bool = False
    """The region opens with a drop cap, and `rows` already pays for it."""
    pull_quote: str | None = None
    """The sentence set large inside the region, and `rows` already pays for it."""
    caption: str | None = None
    """The picture's caption, printed at small size. `rows` already pays for it."""
    figure: Figure | None = None
    """The number panel this region prints, and the figure it quotes."""
    bleed: str | None = None
    """`left` or `right`: the picture runs into the paper's margin on that side."""
    margin_note: str | None = None
    """A credit set vertically in the outer margin. It costs no rows."""
    jump: bool = False
    """The part continues and its one-row jump line was charged and is printed."""

    @property
    def bottom(self) -> int:
        return self.row + self.rows

    @property
    def right(self) -> int:
        return self.col + self.span


@dataclass(frozen=True, slots=True)
class Label:
    """A department label printed inside a page, above the next section's material.

    A section that ends a sheet short shares it (docs/paper-page-design.md,
    ADR-0018). The label is the rule that says a new department started, and it
    costs its own rows; it is not a region, because it prints no item.
    """

    section: str
    row: int
    rows: int = 2
    kind: str = "department"
    """`department` prints as a band with a rule; `panel` is a panel's header."""


@dataclass(frozen=True, slots=True)
class PagePlan:
    number: int
    section: str
    device: str
    regions: tuple[Region, ...]
    labels: tuple[Label, ...] = ()
    """Departments that start inside this page, in reading order."""
    role: str = ""
    """What the page is for in the edition: `arrival`, `immersion`, `contrast`,
    `quiet`, `second-moment` or `close`. Earned from material, not assigned by hand."""
    role_reason: dict[str, object] | None = None
    """The structured reason the role was earned, in the same shape as every other
    decision the composer records."""

    @property
    def used_rows(self) -> int:
        """Rows the page prints, furniture included. A colophon is not free air."""
        return (
            max(
                (region.bottom for region in self.regions),
                default=0,
            )
            if not self.labels
            else max(
                max((region.bottom for region in self.regions), default=0),
                max(label.row + label.rows for label in self.labels),
            )
        )


@dataclass(frozen=True, slots=True)
class TypeStep:
    """One step of the experimental ladder: a headline size and its leading."""

    px: int
    leading: float

    @property
    def leading_px(self) -> int:
        return round(self.px * self.leading)


@dataclass(frozen=True, slots=True)
class Tokens:
    """The geometry and type the drawing must obey, taken from the measurer.

    The drawing reads these instead of keeping its own copy. A pixel size that
    exists in two places is a defect: the composer would plan rows for one and
    the browser would draw the other.
    """

    columns: int
    gutter_px: int
    content_width_px: int
    content_height_px: int
    leading_px: int
    rows_per_page: int
    masthead_rows: int
    band_rows: int
    title_px: dict[str, int]
    title_leading: dict[str, float]
    ladder: dict[str, TypeStep]
    body_px: int
    body_leading_px: int
    block_gap_px: int
    heading_gap_px: int
    kicker_px: int
    kicker_gap_px: int
    deck_px: int
    deck_leading_px: int
    byline_px: int
    furniture_gap_px: int
    page_margin_px: int
    quote_px: int
    quote_leading_px: int
    quote_rule_px: int
    cap_width_px: int
    numeral_px: int
    numeral_leading_px: int
    figure_label_px: int
    figure_label_leading_px: int
    palette: dict[str, str] = field(default_factory=dict)

    def css(self) -> str:
        """CSS custom properties for the drawing, in one place."""
        steps = "".join(
            f"--step-{name}:{step.px}px;--step-lead-{name}:{step.leading_px}px;"
            for name, step in self.ladder.items()
        )
        return (
            f"--columns:{self.columns};--gutter:{self.gutter_px}px;"
            f"--content-width:{self.content_width_px}px;"
            f"--content-height:{self.content_height_px}px;"
            f"--leading:{self.leading_px}px;--rows:{self.rows_per_page};"
            f"--masthead-rows:{self.masthead_rows};--band-rows:{self.band_rows};"
            f"{steps}"
            f"--body:{self.body_px}px;--body-leading:{self.body_leading_px}px;"
            f"--block-gap:{self.block_gap_px}px;--heading-gap:{self.heading_gap_px}px;"
            f"--kicker:{self.kicker_px}px;--kicker-gap:{self.kicker_gap_px}px;"
            f"--deck:{self.deck_px}px;--deck-leading:{self.deck_leading_px}px;"
            f"--byline:{self.byline_px}px;--furniture-gap:{self.furniture_gap_px}px;"
            f"--margin:{self.page_margin_px}px;"
            f"--quote:{self.quote_px}px;--quote-leading:{self.quote_leading_px}px;"
            f"--quote-rule:{self.quote_rule_px}px;--cap-width:{self.cap_width_px}px;"
            f"--numeral:{self.numeral_px}px;--numeral-leading:{self.numeral_leading_px}px;"
            f"--figure-label:{self.figure_label_px}px;"
            f"--figure-label-leading:{self.figure_label_leading_px}px;"
            + "".join(f"--{role}:{ink};" for role, ink in sorted(self.palette.items()))
        )


@dataclass(frozen=True, slots=True)
class EditionPlan:
    name: str
    label: str
    caveat: str
    tokens: Tokens
    pages: tuple[PagePlan, ...]
    decisions: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    meta: dict[str, Any] = field(default_factory=dict)

    def devices(self) -> list[str]:
        return [page.device for page in self.pages]

    def coverage(self) -> set[str]:
        """Every source block the plan prints, as `item:index` keys."""
        printed: set[str] = set()
        for page in self.pages:
            for region in page.regions:
                for index in range(region.part.start, region.part.end + 1):
                    printed.add(f"{region.part.item_id}:{index}")
        return printed


def _part_json(part: Part) -> dict[str, Any]:
    return {"item": part.item_id, "start": part.start, "end": part.end}


def plan_json(plan: EditionPlan) -> dict[str, Any]:
    """The plan as data, so a target can be stored, diffed and replayed."""
    return {
        "name": plan.name,
        "label": plan.label,
        "caveat": plan.caveat,
        "tokens": {
            "columns": plan.tokens.columns,
            "gutter_px": plan.tokens.gutter_px,
            "content_width_px": plan.tokens.content_width_px,
            "content_height_px": plan.tokens.content_height_px,
            "leading_px": plan.tokens.leading_px,
            "rows_per_page": plan.tokens.rows_per_page,
            "masthead_rows": plan.tokens.masthead_rows,
            "band_rows": plan.tokens.band_rows,
            "title_px": dict(plan.tokens.title_px),
            "title_leading": dict(plan.tokens.title_leading),
            "ladder": {
                name: {"px": step.px, "leading": step.leading}
                for name, step in plan.tokens.ladder.items()
            },
            "body_px": plan.tokens.body_px,
            "body_leading_px": plan.tokens.body_leading_px,
            "block_gap_px": plan.tokens.block_gap_px,
            "heading_gap_px": plan.tokens.heading_gap_px,
            "kicker_px": plan.tokens.kicker_px,
            "kicker_gap_px": plan.tokens.kicker_gap_px,
            "deck_px": plan.tokens.deck_px,
            "deck_leading_px": plan.tokens.deck_leading_px,
            "byline_px": plan.tokens.byline_px,
            "furniture_gap_px": plan.tokens.furniture_gap_px,
            "page_margin_px": plan.tokens.page_margin_px,
            "quote_px": plan.tokens.quote_px,
            "quote_leading_px": plan.tokens.quote_leading_px,
            "quote_rule_px": plan.tokens.quote_rule_px,
            "cap_width_px": plan.tokens.cap_width_px,
            "numeral_px": plan.tokens.numeral_px,
            "numeral_leading_px": plan.tokens.numeral_leading_px,
            "figure_label_px": plan.tokens.figure_label_px,
            "figure_label_leading_px": plan.tokens.figure_label_leading_px,
            "palette": dict(plan.tokens.palette),
        },
        "pages": [
            {
                "number": page.number,
                "section": page.section,
                "device": page.device,
                "regions": [
                    {
                        "slot": region.slot,
                        "role": region.role,
                        "layout": region.layout,
                        "span": region.span,
                        "row": region.row,
                        "rows": region.rows,
                        "col": region.col,
                        "type_role": region.type_role,
                        "drop_cap": region.drop_cap,
                        "pull_quote": region.pull_quote,
                        "caption": region.caption,
                        "figure": region.figure.to_json() if region.figure else None,
                        "bleed": region.bleed,
                        "margin_note": region.margin_note,
                        "jump": region.jump,
                        "part": _part_json(region.part),
                    }
                    for region in page.regions
                ],
                "labels": [
                    {"section": label.section, "row": label.row, "rows": label.rows}
                    for label in page.labels
                ],
                "role": page.role,
                "role_reason": page.role_reason,
            }
            for page in plan.pages
        ],
        "decisions": list(plan.decisions),
        "notes": list(plan.notes),
        "meta": plan.meta,
    }


def plan_from_json(raw: dict[str, Any]) -> EditionPlan:
    tokens = raw["tokens"]
    return EditionPlan(
        name=raw["name"],
        label=raw["label"],
        caveat=raw["caveat"],
        tokens=Tokens(
            columns=int(tokens["columns"]),
            gutter_px=int(tokens["gutter_px"]),
            content_width_px=int(tokens["content_width_px"]),
            content_height_px=int(tokens["content_height_px"]),
            leading_px=int(tokens["leading_px"]),
            rows_per_page=int(tokens["rows_per_page"]),
            masthead_rows=int(tokens["masthead_rows"]),
            band_rows=int(tokens["band_rows"]),
            title_px={str(k): int(v) for k, v in tokens["title_px"].items()},
            title_leading={str(k): float(v) for k, v in tokens["title_leading"].items()},
            ladder={
                str(name): TypeStep(px=int(step["px"]), leading=float(step["leading"]))
                for name, step in tokens["ladder"].items()
            },
            body_px=int(tokens["body_px"]),
            body_leading_px=int(tokens["body_leading_px"]),
            block_gap_px=int(tokens["block_gap_px"]),
            heading_gap_px=int(tokens["heading_gap_px"]),
            kicker_px=int(tokens["kicker_px"]),
            kicker_gap_px=int(tokens["kicker_gap_px"]),
            deck_px=int(tokens["deck_px"]),
            deck_leading_px=int(tokens["deck_leading_px"]),
            byline_px=int(tokens["byline_px"]),
            furniture_gap_px=int(tokens["furniture_gap_px"]),
            page_margin_px=int(tokens["page_margin_px"]),
            quote_px=int(tokens["quote_px"]),
            quote_leading_px=int(tokens["quote_leading_px"]),
            quote_rule_px=int(tokens["quote_rule_px"]),
            cap_width_px=int(tokens["cap_width_px"]),
            numeral_px=int(tokens["numeral_px"]),
            numeral_leading_px=int(tokens["numeral_leading_px"]),
            figure_label_px=int(tokens["figure_label_px"]),
            figure_label_leading_px=int(tokens["figure_label_leading_px"]),
            palette={str(k): str(v) for k, v in (tokens.get("palette") or {}).items()},
        ),
        pages=tuple(
            PagePlan(
                number=int(page["number"]),
                section=str(page["section"]),
                device=str(page["device"]),
                regions=tuple(
                    Region(
                        slot=str(region["slot"]),
                        role=str(region["role"]),
                        layout=str(region["layout"]),
                        span=int(region["span"]),
                        row=int(region["row"]),
                        rows=int(region["rows"]),
                        part=Part(
                            item_id=str(region["part"]["item"]),
                            start=int(region["part"]["start"]),
                            end=int(region["part"]["end"]),
                        ),
                        col=int(region.get("col", 0)),
                        type_role=str(region.get("type_role", "story")),
                        drop_cap=bool(region.get("drop_cap", False)),
                        pull_quote=(
                            str(region["pull_quote"]) if region.get("pull_quote") else None
                        ),
                        caption=(str(region["caption"]) if region.get("caption") else None),
                        figure=(
                            Figure.from_json(region["figure"]) if region.get("figure") else None
                        ),
                        bleed=(str(region["bleed"]) if region.get("bleed") else None),
                        margin_note=(
                            str(region["margin_note"]) if region.get("margin_note") else None
                        ),
                        jump=bool(region.get("jump", False)),
                    )
                    for region in page["regions"]
                ),
                labels=tuple(
                    Label(
                        section=str(label["section"]),
                        row=int(label["row"]),
                        rows=int(label.get("rows", 2)),
                    )
                    for label in page.get("labels", ())
                ),
                role=str(page.get("role", "")),
                role_reason=(dict(page["role_reason"]) if page.get("role_reason") else None),
            )
            for page in raw["pages"]
        ),
        decisions=tuple(raw.get("decisions", ())),
        notes=tuple(raw.get("notes", ())),
        meta=dict(raw.get("meta") or {}),
    )


__all__ = [
    "EditionPlan",
    "PagePlan",
    "Part",
    "Region",
    "Tokens",
    "plan_from_json",
    "plan_json",
]
