"""Hand-built page plans, facts and editions: one small world for a critic test.

A rule is proved by a plan that must fail and a plan that must pass, which means the
critic's tests build documents by hand instead of composing an edition and hoping. This
module is that material for every critic test: two tiny items' worth of facts, a
four-item editorial plan, a page and a plan around it, and pages honestly filled to the
foot so a rule's failure is the one thing wrong.

It holds no tests: `tests/curated_fixture/` is the corpus, and this is the probe.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import (
    Counts,
    EditorialPlan,
    Extent,
    Favourites,
    Feature,
    Inputs,
    Pairing,
    Preset,
    RundownGroup,
)
from app.curated.contracts.facts import BodyBlock, Creator, ItemFacts, Length
from app.curated.contracts.page_plan import (
    Page,
    PagePlan,
    Palette,
    Primitive,
    PrimitiveRole,
    Provenance,
    TextLine,
)
from app.curated.contracts.style import Style
from app.curated.critic import rules as critic
from app.curated.critic.geometry import inset_of
from app.curated.styles import load_style

#: The style under test. The magazine's, because the frame, the floor and the colour
#: option are what three rules read.
STYLE = load_style("magazine")

#: The A4 frame: 646 px of content in two 306 px columns, 912 px of flow below the head.
FRAME = next(frame for frame in STYLE.frames if frame.frame_id == "a4")

#: The content area in page coordinates, from the frame's margins.
LEFT, RIGHT = FRAME.margin_left_px, FRAME.width_px - FRAME.margin_right_px
TOP, BOTTOM = FRAME.margin_top_px, FRAME.height_px - FRAME.margin_bottom_px

#: The two columns' left edges, for a box that sits in one of them.
COLS = (LEFT, LEFT + FRAME.columns_px[0] + FRAME.gutter_px)

CUT = "newsreader-400-opsz16"


# --- the models, by hand -------------------------------------------------------------


def line(text: str = "one line", width: int = 80) -> TextLine:
    """One already-broken line."""
    return TextLine(text=text, width_px=width)


def text(
    x: int,
    y: int,
    w: int = 306,
    h: int = 24,
    *,
    role: PrimitiveRole = "body",
    size: int = 15,
    words: str = "one line",
    tone: str = "ink",
    **extra: Any,
) -> Primitive:
    """A one-line text primitive at `x`, `y`."""
    return Primitive(
        type="text",
        x_px=x,
        y_px=y,
        w_px=w,
        h_px=h,
        role=role,
        cut=CUT,
        size_px=size,
        line_px=h if h % 24 == 0 else 24,
        lines=[line(words, min(80, w))],
        tone=tone,  # type: ignore[arg-type]
        **extra,
    )


def picture(x: int, y: int, w: int, h: int, *, alt: str | None = None) -> Primitive:
    """A picture primitive, with the words that excuse a narrow one."""
    return Primitive(type="picture", x_px=x, y_px=y, w_px=w, h_px=h, role="picture", alt=alt)


def rule(x: int, y: int, w: int = 646, **extra: Any) -> Primitive:
    """A horizontal rule, one pixel tall."""
    return Primitive(type="rule", x_px=x, y_px=y, w_px=w, h_px=1, role="rule", **extra)


def page(
    n: int,
    primitives: list[Primitive] | None = None,
    *,
    role: str = "body",
    section: str = "",
    stock: bool = False,
    slack_px: int = 0,
    feats: list[str] | None = None,
    refs: dict[str, int] | None = None,
    air: bool = False,
    finding: Reason | None = None,
    continued_from: int | None = None,
    continued_on: int | None = None,
) -> Page:
    """One page of a hand-built plan."""
    return Page(
        n=n,
        role=role,  # type: ignore[arg-type]
        section=section,
        stock=stock,
        slack_px=slack_px,
        primitives=primitives or [],
        feats=feats or [],
        refs=refs or {},
        air=air,
        finding=finding,
        continued_from=continued_from,
        continued_on=continued_on,
    )


def plan_of(
    pages: list[Page], *, palette: Palette | None = None, print_palette: Palette | None = None
) -> PagePlan:
    """A plan around hand-built pages."""
    return PagePlan(
        schema_version="1",
        edition_id="probe",
        frame_id=FRAME.frame_id,
        provenance=provenance_of(),
        palette=palette or palette_of(),
        print_palette=print_palette or palette_of(),
        pages=pages,
    )


def provenance_of() -> Provenance:
    return Provenance(
        engine="curated",
        engine_version="1",
        style_name=STYLE.name,
        style_version=STYLE.version,
        contract_versions={"facts": "1", "editorial": "1", "style": "1", "page_plan": "1"},
    )


def palette_of(**overrides: str) -> Palette:
    colours = {
        "stock": "#ffffff",
        "accent": "#000000",
        "paper": "#ffffff",
        "ink": "#000000",
        "chalk": "#000000",
        "soft": "#000000",
    }
    colours.update(overrides)
    return Palette(**colours)


# --- the facts and the editorial plan, by hand ---------------------------------------


def facts_of(
    item_id: str = "a1",
    *,
    kind: str = "article",
    minutes: int | None = 12,
    body: list[BodyBlock] | None = None,
    title: str | None = None,
) -> ItemFacts:
    """One item, small enough to state in a line."""
    return ItemFacts(
        schema_version="1",
        item_id=item_id,
        version_id=f"{item_id}-v1",
        source_id="src",
        kind=kind,  # type: ignore[arg-type]
        title=title or f"The {item_id} title",
        creator=Creator(creator_id="c1", name="A Creator"),
        text_extent="full" if body else "none",
        language="en",
        length=None if minutes is None else Length(value=minutes, unit="read", source="stated"),
        body=body or [],
    )


def editorial_of(
    *,
    lead: str = "a1",
    features: dict[str, str] | None = None,
    pairings: list[tuple[str, list[str]]] | None = None,
    rundown: list[tuple[str, list[str]]] | None = None,
    coming_up: list[str] | None = None,
    read: int = 46,
    watch: int = 0,
    listen: int = 0,
) -> EditorialPlan:
    """A four-item edition: the lead, a row, a pairing and one item still to come."""
    modes = features or {lead: "full"}
    rows = rundown if rundown is not None else [("read", ["r1"])]
    pairs = pairings or []
    ahead = coming_up if coming_up is not None else []
    return EditorialPlan(
        schema_version="1",
        edition_id="probe",
        date=datetime(2026, 11, 15, tzinfo=UTC).date(),
        label="Morning",
        inputs=Inputs(
            preset=Preset(time="medium", lean="catch up", articles="auto", medium="screen"),
            favourites=Favourites(),
            reader_name="Reader",
            facts_version="1",
        ),
        lead=lead,
        features=[
            Feature(
                item_id=item_id,
                mode=mode,  # type: ignore[arg-type]
                weight=10,
                reasons=[Reason(kind="signal", code="favourite", params={"who": "A Creator"})],
            )
            for item_id, mode in modes.items()
        ],
        order=list(modes),
        pairings=[
            Pairing(
                feature_id=feature_id,
                heading_kind="creator",
                item_ids=item_ids,
            )
            for feature_id, item_ids in pairs
        ],
        rundown=[RundownGroup(group_id=group_id, item_ids=ids) for group_id, ids in rows],
        coming_up=ahead,
        extent=Extent(read=read, watch=watch, listen=listen),
        counts=Counts(
            features=len(modes),
            rundown=sum(len(ids) for _, ids in rows),
        ),
    )


def rundown_of(
    *,
    rundown: list[tuple[str, list[str]]] | None = None,
    coming_up: list[str] | None = None,
    read: int = 0,
    watch: int = 0,
    listen: int = 0,
) -> EditorialPlan:
    """A rundown edition: a day with nothing to feature (owner's decision, 16 November).

    No lead, no features, no pairings; the edition is a cover and rundown rows, and every
    item it prints is a row. `leadrepeat` has nothing to repeat and the feature count is 0.
    """
    rows = rundown if rundown is not None else [("read", ["r1"]), ("listen", ["s1"])]
    ahead = coming_up if coming_up is not None else []
    return EditorialPlan(
        schema_version="1",
        edition_id="rundown-probe",
        date=datetime(2026, 11, 15, tzinfo=UTC).date(),
        label="Morning",
        kind="rundown",
        inputs=Inputs(
            preset=Preset(time="medium", lean="catch up", articles="auto", medium="screen"),
            favourites=Favourites(),
            reader_name="Reader",
            facts_version="1",
        ),
        lead=None,
        features=[],
        order=[],
        pairings=[],
        rundown=[RundownGroup(group_id=group_id, item_ids=ids) for group_id, ids in rows],
        coming_up=ahead,
        extent=Extent(read=read, watch=watch, listen=listen),
        counts=Counts(features=0, rundown=sum(len(ids) for _, ids in rows)),
    )


def facts_document(
    editorial: EditorialPlan, **non_defaults: dict[str, Any]
) -> dict[str, ItemFacts]:
    """Every item the editorial plan names, with sensible facts."""
    pool: dict[str, ItemFacts] = {}
    named = [editorial.lead] if editorial.lead is not None else []
    named += [feature.item_id for feature in editorial.features]
    named += [item for pairing in editorial.pairings for item in pairing.item_ids]
    named += [item for group in editorial.rundown for item in group.item_ids]
    named += list(editorial.coming_up)
    for item_id in dict.fromkeys(named):
        pool[item_id] = facts_of(item_id, **non_defaults.get(item_id, {}))
    for item_id, kind in {"c1": "upcoming"}.items():
        if item_id in pool:
            pool[item_id] = facts_of(item_id, kind=kind, minutes=None)
    return pool


@dataclass
class World:
    """A plan, the edition it belongs to, and the rules that read them."""

    plan: PagePlan
    editorial: EditorialPlan
    facts: dict[str, ItemFacts]
    style: Style = STYLE

    def rows(self, rule: str) -> list[critic.RuleRow]:
        """One rule's findings on this world."""
        return critic.RULES[rule](self.context)

    @property
    def context(self) -> critic.Context:
        return critic.Context.of(self.plan, self.editorial, self.facts, self.style)

    def codes(self, rule: str) -> list[str]:
        """One rule's finding codes, so a test can name the failure it expects."""
        return [row.code for row in self.rows(rule)]


def world_of(
    pages: list[Page],
    *,
    editorial: EditorialPlan | None = None,
    facts: dict[str, ItemFacts] | None = None,
    style: Style | None = None,
    **kwargs: Any,
) -> World:
    """A probe world: hand-built pages over a four-item edition."""
    edition = editorial or editorial_of()
    return World(
        plan_of(pages, **kwargs), edition, facts or facts_document(edition), style or STYLE
    )


# --- the fill, so a page can be honestly full ----------------------------------------
def content(role: str = "body", section: str = "") -> tuple[int, int]:
    """The page's content box as (top, foot), by role: a cover and a back cover are taller."""
    return inset_of(FRAME, role, section)


def filled(n: int, *, left: int | None = None, right: int | None = None, **kwargs: Any) -> Page:
    """A page whose columns both reach the depth given, in whole lines.

    The foot defaults to the page's own content foot: a cover and a back cover print no
    running head, so their box reaches lower than a body page's (page kit §2, §7.6). The
    first line still starts at `TOP`, the flow's top, because that is where words print.
    """
    _, foot = content(kwargs.get("role", "body"), kwargs.get("section", ""))
    left = foot if left is None else left
    right = foot if right is None else right
    primitives: list[Primitive] = []
    for column, bottom in enumerate((left, right)):
        y = TOP
        while y + FRAME.line_px <= bottom:
            primitives.append(text(COLS[column], y, w=FRAME.columns_px[column]))
            y += FRAME.line_px
    deepest = max([primitive.y_px + primitive.h_px for primitive in primitives] or [TOP])
    return page(n, primitives, slack_px=foot - deepest, **kwargs)


def plenty(n: int, **kwargs: Any) -> Page:
    """A page the pour filled: both columns reach the foot."""
    return filled(n, **kwargs)


PLENTY = [plenty(1), plenty(2)]


# --- one rule a test: what must fail, and what must pass -----------------------------
