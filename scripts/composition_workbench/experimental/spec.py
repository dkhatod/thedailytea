"""One description of what a region prints: the ladder, the roles, the type CSS.

The bench had three opinions about one fact — how big a headline is, where a
brief's copy sits, what a picture costs. The plan named a ladder step; the
measurer resolved that name through a table that could shadow the ladder (the
production `brief` role is 13 px while the ladder's brief is 17 px); the drawing
built CSS from a third, hand-written set of rules. Every "charge what draws"
defect this bench has fixed was that disagreement wearing a different coat:

* a brief charged at 13 px and printed at 16 px set two lines nobody paid for;
* a display headline over a picture was charged nought, because the picture's
  cap was applied to head-plus-picture;
* a picture printed at fourteen rows where eight were charged.

So the ladder lives here, the role for a step is derived here, and the CSS the
drawing uses is generated from the same table. A size cannot be decided twice
because there is only one place that decides it.

Nothing in this module composes. It answers "how big is this type" and "what CSS
prints it", which keeps a new step or a new page shape a data change.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from app.composition.measure import ROLES, Role

from .plan import TypeStep

#: The experimental ladder. It has more steps than the production page, because a
#: newspaper page ranks its headlines: a display, a lead, a feature, a story, a
#: brief, a rail line. Every step is charged by the measurer, so a bigger headline
#: really costs the rows it prints.
LADDER: dict[str, TypeStep] = {
    "display": TypeStep(px=54, leading=0.94),
    "lead": TypeStep(px=38, leading=1.04),
    "feature": TypeStep(px=30, leading=1.06),
    "story": TypeStep(px=22, leading=1.12),
    "brief": TypeStep(px=17, leading=1.2),
    "rail": TypeStep(px=13, leading=1.2),
}

#: The step a region prints at when the plan names none.
DEFAULT_STEP = "story"


def step_of(name: str | None) -> TypeStep:
    """The ladder step for a name. An unknown name is a story, never a crash."""
    return LADDER.get(name or DEFAULT_STEP, LADDER[DEFAULT_STEP])


def role_for(step: str | None) -> Role:
    """The measuring role for a ladder step: the ladder's size, the role's furniture.

    The size always comes from the ladder. A production role may still say what
    *furniture* a step prints — a kicker, a deck, a byline, a plate aspect — but it
    no longer decides the headline's pixels. That shadowing is what charged a
    17 px brief at 13 px and made the drawing and the plan disagree.
    """
    name = step or DEFAULT_STEP
    value = step_of(name)
    base = ROLES.get(name)
    if base is None:
        return Role(name="story", title_px=value.px, title_leading=value.leading)
    return replace(base, title_px=value.px, title_leading=value.leading)


@dataclass(frozen=True, slots=True)
class BriefNode:
    """One thing a brief prints, in order. Data, so the charge and the drawing
    cannot decide on different sets of blocks."""

    kind: str
    """`title`, `text`, `picture`, or `caption`."""
    text: str = ""
    url: str = ""
    caption: str = ""
    alt: str = ""
    """The picture's own alt text from the source, kept so a screen reader hears the
    description the publisher wrote rather than the item's headline."""
    items: tuple[str, ...] = ()
    """A list block's entries. `text` is empty for a list: the schema stores a
    list as `items`, and a brief that checked only `text` silently dropped it."""


@dataclass(frozen=True, slots=True)
class BriefStyle:
    """Every number a brief prints with, in one place.

    The charge and the CSS are two readings of this table, which is why a brief can
    no longer be charged for furniture it never prints, or print a caption its
    charge never counted. A look may override the whole table later; today there is
    one, and it is the paper's.

    Units: `px` for type sizes and gaps, `rows` where the grid decides.
    """

    text_px: int = 17
    text_leading: float = 1.2
    title_gap_px: int = 4
    picture_rows: int = 6
    picture_gap_px: int = 6
    caption_px: int = 11
    caption_leading_px: int = 14
    caption_gap_px: int = 6
    list_indent_px: int = 18
    list_gap_px: int = 0

    @property
    def text_leading_px(self) -> int:
        return round(self.text_px * self.text_leading)


BRIEF = BriefStyle()
"""The brief table. `Measure.brief_height` and `spec.type_css` both read it."""

BRIEF_PICTURE_ROWS = BRIEF.picture_rows
"""A brief's picture is a strip, not a plate: six rows at the top of a short entry."""

_TEXT_KINDS = frozenset({"paragraph", "heading", "quote", "list"})


def brief_nodes(item: Any, start: int = 0, end: int | None = None) -> tuple[BriefNode, ...]:
    """What a brief prints: a headline, then every block of its part.

    This used to exist twice and disagree. The drawing printed one paragraph and
    the plan recorded the whole item as printed, so the rest of a short entry
    vanished; a picture-first entry printed its headline and nothing else. Now the
    node list is the plan of the brief, and both the drawing and the charge read it.
    """
    last = len(item.body) - 1 if end is None else end
    nodes: list[BriefNode] = [BriefNode("title", text=str(item.title))]
    for index in range(start, last + 1):
        block = item.body[index]
        kind = block.get("kind")
        if kind == "image":
            nodes.append(
                BriefNode(
                    "picture",
                    url=str(block.get("url") or item.image or ""),
                    caption=str(block.get("caption") or ""),
                    alt=str(block.get("alt") or item.title or ""),
                )
            )
            if block.get("caption"):
                nodes.append(BriefNode("caption", caption=str(block["caption"])))
            continue
        if kind == "list":
            items = tuple(str(entry) for entry in block.get("items") or () if str(entry).strip())
            if items:
                nodes.append(BriefNode("list", items=items))
            continue
        if kind in _TEXT_KINDS and str(block.get("text", "")).strip():
            nodes.append(BriefNode("text", text=str(block["text"])))
    return tuple(nodes)


def type_css() -> str:
    """The type rules the drawing prints, generated from the ladder and the brief table.

    A region sets `--step-size` and `--step-leading` for its own step; a brief is
    the one element that prints at a fixed step whatever its region says, so it
    takes the ladder's brief size directly. The gaps here are `BriefStyle`'s, so a
    caption's rows and a caption's print are the same number.
    """
    return f"""
.region.brief h3{{font-family:'Source Serif 4',Georgia,serif;font-weight:700;
  font-size:var(--step-brief);line-height:var(--step-lead-brief);
  margin:0 0 {BRIEF.title_gap_px}px}}
.region.brief p{{font-family:'Source Serif 4',Georgia,serif;
  font-size:var(--step-brief);line-height:var(--step-lead-brief);margin:0;
  color:var(--muted)}}
.region.brief figure{{margin:0 0 {BRIEF.picture_gap_px}px;overflow:hidden;
  height:{BRIEF.picture_rows * LADDER["brief"].leading_px}px}}
.region.brief figure img{{width:100%;height:100%;object-fit:cover;display:block}}
.region.brief ul{{margin:0 0 {BRIEF.list_gap_px}px;padding-left:{BRIEF.list_indent_px}px;
  font-family:'Source Serif 4',Georgia,serif;font-size:var(--step-brief);
  line-height:var(--step-lead-brief);color:var(--muted)}}
.region.brief p.brief-caption{{font-size:{BRIEF.caption_px}px;
  line-height:{BRIEF.caption_leading_px}px;color:var(--muted);
  margin:0 0 {BRIEF.caption_gap_px}px}}
"""


__all__ = [
    "BRIEF",
    "BRIEF_PICTURE_ROWS",
    "DEFAULT_STEP",
    "LADDER",
    "BriefNode",
    "BriefStyle",
    "brief_nodes",
    "role_for",
    "step_of",
    "type_css",
]
