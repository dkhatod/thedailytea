"""Deterministic synthetic corpus for the canonical layout-invariant harness.

No item prose is committed here: every fixture is built from the critic's hand-built
plans and numbered row text, with fixed copy chosen to satisfy the clean cases and to
re-create each known defect class in one witness. The harness runs the clean corpus to
prove pass paths and the witness corpus to prove every check still fires.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.curated.contracts.common import FitCode
from app.curated.contracts.page_geometry import measured_slack, page_content
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from tests.curated_critic_fixture import (
    COLS,
    FRAME,
    LEFT,
    STYLE,
    TOP,
    World,
    editorial_of,
    facts_document,
    filled,
    page,
    picture,
    plan_of,
    plenty,
    rule,
    rundown_of,
    text,
)

CUT = "newsreader-400-opsz16"


@dataclass(frozen=True)
class Scenario:
    """One synthetic world: its name and the plan/edition/facts/style it reads."""

    name: str
    world: World
    expected: str = ""
    check: str = ""


def _frame(frame_id: str):
    return next(one for one in STYLE.frames if one.frame_id == frame_id)


def _filled_for(frame_id: str, n: int, **kwargs: Any) -> Page:
    """A page honestly filled to its frame's content foot, for any declared frame."""
    frame = _frame(frame_id)
    temp = page(n, [], role=kwargs.get("role", "body"), section=kwargs.get("section", ""))
    box = page_content(frame, temp)
    top = max(TOP if frame_id == "a4" else box.y, box.y)
    primitives: list[Primitive] = []
    left = frame.margin_left_px
    for column, width in enumerate(frame.columns_px):
        x = left + sum(frame.columns_px[:column]) + frame.gutter_px * column
        y = top
        while y + 24 <= box.bottom:
            primitives.append(text(x, y, w=width, h=24, words="one line"))
            y += 24
    deepest = max((one.y_px + one.h_px for one in primitives), default=top)
    return page(n, primitives, slack_px=box.bottom - deepest, **kwargs)


def _empty_editorial():
    return rundown_of(rundown=[("read", ["r1"])], coming_up=[])


def _empty_world(pages: list[Page], frame_id: str = "a4") -> World:
    first = pages[0]
    if "r1" not in first.rids:
        pages = [first.model_copy(update={"rids": ["r1", *first.rids]}), *pages[1:]]
    plan = plan_of(pages).model_copy(update={"frame_id": frame_id})
    return World(plan, _empty_editorial(), {})


def _last_page_fit(page_obj: Page, frame_id: str = "a4") -> Page:
    frame = _frame(frame_id)
    measured = measured_slack(frame, page_obj)
    fit = [FitCode(step=5, code="fit.colophon_page", params={"field_px": measured})]
    return page_obj.model_copy(update={"slack_px": measured, "fit": fit})


def _set_primitive(page_obj: Page, index: int, primitive: Primitive) -> Page:
    primitives = list(page_obj.primitives)
    primitives[index] = primitive
    return page_obj.model_copy(update={"primitives": primitives})


def _body_item_world(
    title: str = "Clean morning headline",
    printed: str | None = None,
    *,
    frame_id: str = "a4",
    lines: list[str] | None = None,
    size_px: int = 15,
    item_pages: int = 1,
    marker: str | None = None,
) -> World:
    edition = editorial_of(lead="a1", features={"a1": "full"}, rundown=[])
    facts = facts_document(edition, a1={"title": title})
    pages = [_filled_for(frame_id, n) for n in range(1, max(2, item_pages + 1))]
    pages = [_last_page_fit(one, frame_id) if one.n == len(pages) else one for one in pages]
    frame = _frame(frame_id)
    width = frame.columns_px[0]
    first = pages[0].primitives[0]
    if lines is not None:
        built = Primitive(
            type="text",
            x_px=first.x_px,
            y_px=first.y_px,
            w_px=width,
            h_px=round(30 * len(lines)) if size_px >= 20 else 24,
            role="title",
            cut=CUT,
            size_px=size_px,
            line_px=30 if size_px >= 20 else 24,
            lines=[TextLine(text=one, width_px=min(80, width)) for one in lines],
            item_id="a1",
            group_id="body:0",
        )
    else:
        built = text(
            first.x_px,
            first.y_px,
            w=width,
            h=24,
            words=printed if printed is not None else title,
            role="title",
            size=size_px,
            item_id="a1",
            group_id="body:0",
        )
    pages[0] = pages[0].model_copy(
        update={"feats": ["a1"], "primitives": [built, *pages[0].primitives[1:]]}
    )
    for index in range(1, item_pages):
        page_obj = pages[index]
        replacement = text(
            page_obj.primitives[0].x_px,
            page_obj.primitives[0].y_px,
            w=page_obj.primitives[0].w_px,
            h=24,
            words="a continuing paragraph of the same story",
            role="body",
            item_id="a1",
            group_id="body:0",
        )
        page_obj = _set_primitive(page_obj, 0, replacement)
        if index == item_pages - 1 and marker is not None:
            line = page_obj.primitives[1]
            page_obj = _set_primitive(
                page_obj,
                1,
                text(
                    line.x_px,
                    line.y_px,
                    w=line.w_px,
                    h=24,
                    words=marker,
                    role="label",
                    group_id="continuation:mark",
                ),
            )
        pages[index] = page_obj
    return World(plan_of(pages).model_copy(update={"frame_id": frame_id}), edition, facts)


def clean_scenarios() -> list[Scenario]:
    """Clean worlds that must pass every invariant, across frames and property variants."""
    out: list[Scenario] = []
    for frame_id in ("a4", "phone"):
        out.append(
            Scenario(
                f"clean-{frame_id}-filled",
                _empty_world(
                    [_filled_for(frame_id, 1), _last_page_fit(_filled_for(frame_id, 2), frame_id)],
                    frame_id,
                ),
            )
        )
    for index, title in enumerate(
        ("Clean morning headline", "A short title", "A longer morning paper headline")
    ):
        out.append(Scenario(f"clean-item-{index}", _body_item_world(title)))
    for words in (2, 4, 8, 12):
        title = " ".join(f"word{index}" for index in range(words))
        out.append(Scenario(f"clean-property-title-{words}", _body_item_world(title)))
    for count in (2, 3, 4):
        pages = [_filled_for("a4", n) for n in range(1, count + 1)]
        pages[-1] = _last_page_fit(pages[-1])
        out.append(Scenario(f"clean-property-pages-{count}", _empty_world(pages)))
    out.append(
        Scenario("clean-phone-item", _body_item_world("Phone morning headline", frame_id="phone"))
    )
    out.append(
        Scenario(
            "clean-title-ellipsis",
            _body_item_world("Building a better morning", printed="Building a better\u2026"),
        )
    )
    second = _empty_world(
        [
            _filled_for("a4", 1).model_copy(update={"section": "exchange"}),
            _last_page_fit(_filled_for("a4", 2), "a4"),
        ]
    )
    out.append(Scenario("clean-second-section", second))
    out.append(Scenario("clean-truth", _contents_world()))
    out.append(Scenario("clean-colophon", _colophon_world()))
    out.append(Scenario("clean-gallery", _gallery_world()))
    return out


def witness_scenarios() -> list[Scenario]:
    """Known old defect classes, one witness each; every expected code must fire."""
    out: list[Scenario] = []
    edition = editorial_of(lead="a1", features={"a1": "full"}, rundown=[])
    facts = facts_document(edition, a1={"title": "Clean morning headline"})
    pages = [_filled_for("a4", 1), _last_page_fit(_filled_for("a4", 2), "a4")]
    first_page = pages[0]
    first_replacement = text(
        first_page.primitives[0].x_px,
        first_page.primitives[0].y_px,
        w=first_page.primitives[0].w_px,
        h=24,
        words="a story printed as a feature",
        role="body",
        item_id="a1",
        group_id="body:0",
    )
    pages[0] = first_page.model_copy(
        update={"feats": ["a1"], "primitives": [first_replacement, *first_page.primitives[1:]]}
    )
    second_page = pages[1]
    second_replacement = text(
        second_page.primitives[0].x_px,
        second_page.primitives[0].y_px,
        w=second_page.primitives[0].w_px,
        h=24,
        words="the same story repeated in a row",
        role="body",
        item_id="a1",
        group_id="rundown:read",
    )
    pages[1] = _set_primitive(second_page, 0, second_replacement)
    out.append(
        Scenario(
            "witness-item-twice",
            World(plan_of(pages), edition, facts),
            "edition.item_once",
        )
    )
    pages = [_filled_for("a4", 1), _last_page_fit(_filled_for("a4", 2), "a4")]
    for index in (0, 1):
        page_obj = pages[index]
        page_obj = page_obj.model_copy(
            update={
                "primitives": [
                    *page_obj.primitives,
                    picture(LEFT, TOP + 100, 120, 80).model_copy(
                        update={
                            "src": "https://example.test/same-picture-640x480.jpg",
                            "group_id": f"picture:{index}",
                        }
                    ),
                ]
            }
        )
        pages[index] = page_obj
    out.append(Scenario("witness-picture-twice", _empty_world(pages), "edition.picture_once"))

    pages = [_filled_for("a4", 1), _last_page_fit(_filled_for("a4", 2), "a4")]
    sentence = "The morning light fell across the quiet river bank."
    for index in (0, 1):
        replacement = text(
            pages[index].primitives[0].x_px,
            pages[index].primitives[0].y_px,
            w=pages[index].primitives[0].w_px,
            h=24,
            words=sentence,
            role="body",
            group_id="body:0",
        )
        pages[index] = _set_primitive(pages[index], 0, replacement)
    out.append(Scenario("witness-sentence-repeat", _empty_world(pages), "edition.text_repeat"))

    pages = [_filled_for("a4", 1), _last_page_fit(_filled_for("a4", 2), "a4")]
    deck = "A quiet morning by the river"
    for index in (0, 1):
        replacement = text(
            pages[index].primitives[0].x_px,
            pages[index].primitives[0].y_px,
            w=pages[index].primitives[0].w_px,
            h=24,
            words=deck,
            role="deck",
            group_id="body:0",
        )
        pages[index] = _set_primitive(pages[index], 0, replacement)
    out.append(Scenario("witness-standfirst-repeat", _empty_world(pages), "edition.text_repeat"))

    out.append(
        Scenario("witness-marker-missing", _body_item_world(item_pages=2), "continuation.chain")
    )
    out.append(
        Scenario(
            "witness-marker-fixed",
            _body_item_world(item_pages=2, marker="Continued from page 1"),
            "",
        )
    )
    out.append(
        Scenario(
            "witness-marker-text",
            _body_item_world(item_pages=2, marker="Continued from page 9"),
            "continuation.chain",
        )
    )
    pages = [_filled_for("a4", 1), _last_page_fit(_filled_for("a4", 2), "a4")]
    mark = text(
        pages[0].primitives[0].x_px,
        pages[0].primitives[0].y_px,
        w=pages[0].primitives[0].w_px,
        h=24,
        words="Continued from page 0",
        role="label",
        group_id="continuation:mark",
    )
    pages[0] = _set_primitive(pages[0], 0, mark)
    out.append(Scenario("witness-marker-extra", _empty_world(pages), "continuation.chain"))

    band_world = _body_item_world(item_pages=2, marker="Continued from page 1")
    band_plan = band_world.plan
    first_page = band_plan.pages[0]
    band = rule(LEFT, TOP + 200, w=200, group_id="band:a1")
    first_page = first_page.model_copy(update={"primitives": [*first_page.primitives, band]})
    pages = [first_page, *band_plan.pages[1:]]
    out.append(
        Scenario(
            "witness-band-mid-story",
            World(
                band_plan.model_copy(update={"pages": pages}),
                band_world.editorial,
                band_world.facts,
            ),
            "band.story_boundary",
        )
    )

    out.append(
        Scenario(
            "witness-title-mid-word",
            _body_item_world("Building a better morning", printed="Buildi"),
            "title.complete_words",
        )
    )
    out.append(
        Scenario(
            "witness-title-ellipsis-missing",
            _body_item_world("Building a better morning", printed="Building a better"),
            "title.complete_words",
        )
    )
    out.append(
        Scenario(
            "witness-title-widow",
            _body_item_world("Morning headline", lines=["Morning", "headline"], size_px=28),
            "title.widow_policy",
        )
    )

    pages = [_filled_for("a4", 1), _last_page_fit(_filled_for("a4", 2), "a4")]
    overlap = text(
        pages[0].primitives[0].x_px,
        pages[0].primitives[0].y_px,
        w=pages[0].primitives[0].w_px,
        h=24,
        words="overlapping words on the page",
        role="body",
        group_id="body:0",
    )
    pages[0] = _set_primitive(pages[0], 1, overlap)
    out.append(Scenario("witness-text-overlap", _empty_world(pages), "text.extent_in_box"))

    pages = [_filled_for("a4", 1), _last_page_fit(_filled_for("a4", 2), "a4")]
    short = text(
        pages[0].primitives[0].x_px,
        pages[0].primitives[0].y_px,
        w=pages[0].primitives[0].w_px,
        h=10,
        words="a short box for the line",
        role="body",
        group_id="body:0",
    )
    pages[0] = _set_primitive(pages[0], 0, short)
    out.append(Scenario("witness-box-height-short", _empty_world(pages), "text.extent_in_box"))

    shallow = filled(1, left=TOP + 24 * 25, right=TOP + 24 * 25)
    out.append(Scenario("witness-space-fill", _empty_world([shallow, plenty(2)]), "space.fill"))

    stack = [text(LEFT, TOP, h=24, words="the top of the left column")]
    stack += [text(LEFT, TOP + 24 * n, h=24, words="one line") for n in range(30, 37)]
    stack += [text(COLS[1], TOP + 24 * n, h=24, words="one line") for n in range(0, 37)]
    unbalanced = page(1, stack)
    unbalanced = unbalanced.model_copy(update={"slack_px": measured_slack(FRAME, unbalanced)})
    out.append(
        Scenario("witness-column-balance", _empty_world([unbalanced, plenty(2)]), "space.fill")
    )

    out.append(
        Scenario(
            "witness-gallery-floor",
            _gallery_world(picture_size=(40, 40)),
            "gallery.cell_floor",
        )
    )
    out.append(
        Scenario(
            "witness-gallery-title-missing",
            _gallery_world(omit_title=True),
            "gallery.cell_floor",
        )
    )
    out.append(
        Scenario(
            "witness-gallery-kicker-missing",
            _gallery_world(omit_kicker=True),
            "gallery.cell_floor",
        )
    )

    out.append(Scenario("witness-contents-ref", _contents_world(page_ref=2), "contents.truth"))
    out.append(
        Scenario("witness-contents-weights", _contents_world(weight="10 min"), "contents.truth")
    )
    out.append(Scenario("witness-colophon-count", _colophon_world(claim="2"), "colophon.truth"))
    out.append(Scenario("witness-colophon-tiles", _colophon_world(tiles=2), "colophon.truth"))
    out.append(
        Scenario(
            "witness-colophon-chart",
            _colophon_world(chart="Pages by desk: News 2"),
            "colophon.truth",
        )
    )
    out.append(Scenario("witness-furniture-label", _furniture_world(), "furniture.labels"))
    out.append(Scenario("witness-order-pages", _order_world([1, 3]), "edition.order"))
    out.append(
        Scenario(
            "witness-order-desks",
            _order_world([1, 2, 3], desks=["news", "world", "news"]),
            "edition.order",
        )
    )
    return out


def _contents_world(*, page_ref: int = 1, weight: str = "12 min") -> World:
    edition = editorial_of(lead="a1", features={"a1": "full"}, rundown=[])
    facts = facts_document(edition)
    primitives = [
        text(
            LEFT,
            TOP,
            w=600,
            h=24,
            words="1 desk \u00b7 12 min to read",
            role="body",
            group_id="contents:head",
        ),
        text(LEFT, TOP + 30, w=200, h=24, words="News", role="body", group_id="contents:weight"),
        text(
            LEFT + 300,
            TOP + 30,
            w=120,
            h=24,
            words=weight,
            role="label",
            group_id="contents:weight",
        ),
        text(
            LEFT,
            TOP + 60,
            w=400,
            h=24,
            words="The a1 title",
            role="label",
            group_id="contents:list",
            item_id="a1",
            page_ref=page_ref,
        ),
        text(
            LEFT,
            TOP + 90,
            w=300,
            h=24,
            words="a printed story line",
            role="body",
            group_id="body:0",
            item_id="a1",
        ),
    ]
    built = page(1, primitives, role="contents", section="contents", refs={"a1": 1})
    built = _last_page_fit(built)
    return World(plan_of([built]), edition, facts)


def _colophon_world(*, claim: str = "1", tiles: int = 1, chart: str | None = None) -> World:
    rects = "".join("<rect x='0' y='0' width='1' height='1'/>" for _ in range(3 * tiles))
    svg = "data:image/svg+xml;charset=utf-8," + urllib_quote(f"<svg>{rects}</svg>")
    primitives = [
        text(LEFT, TOP, w=80, h=24, words=claim, role="numeral", group_id="colophon:numbers"),
        text(
            LEFT,
            TOP + 30,
            w=300,
            h=24,
            words="pages in this frame",
            role="body",
            group_id="colophon:numbers",
        ),
        picture(LEFT, TOP + 70, 200, 100, alt="Every page of this edition").model_copy(
            update={"role": "ground", "src": svg}
        ),
    ]
    if chart is not None:
        primitives.append(
            picture(LEFT, TOP + 190, 200, 100, alt=chart).model_copy(
                update={"role": "ground", "src": svg}
            )
        )
    built = page(1, primitives, role="body", section="colophon").model_copy(update={"rids": ["r1"]})
    built = _last_page_fit(built)
    return World(plan_of([built]), _empty_editorial(), {})


def urllib_quote(text: str) -> str:
    from urllib.parse import quote

    return quote(text)


def _gallery_world(
    *,
    picture_size: tuple[int, int] = (320, 180),
    omit_title: bool = False,
    omit_kicker: bool = False,
) -> World:
    w, h = picture_size
    primitives: list[Primitive] = [
        picture(LEFT, TOP, w, h).model_copy(
            update={
                "src": "https://example.test/wall-640x480.jpg",
                "group_id": "wall:s1",
            }
        ),
    ]
    y = TOP + max(h, 80) + 10
    if not omit_kicker:
        primitives.append(
            text(
                LEFT, y, w=200, h=24, words="CH 01 \u00b7 CHANNEL", role="label", group_id="wall:s1"
            )
        )
        y += 30
    if not omit_title:
        primitives.append(
            text(
                LEFT,
                y,
                w=200,
                h=24,
                words="A clean wall screen",
                role="title",
                size=15,
                group_id="wall:s1",
            )
        )
    built = page(1, primitives, role="body").model_copy(update={"desk": "youtube", "rids": ["r1"]})
    built = _last_page_fit(built)
    return World(plan_of([built]), _empty_editorial(), {})


def _furniture_world() -> World:
    primitives = [
        text(LEFT, TOP, w=300, h=24, words="World", role="label", group_id="head:page"),
        text(LEFT + 100, TOP + 40, w=120, h=24, words="1", role="folio", group_id="folio"),
        text(LEFT + 220, TOP + 40, w=200, h=24, words="News", role="folio", group_id="folio"),
    ]
    built = page(1, primitives, role="body").model_copy(update={"desk": "news", "rids": ["r1"]})
    built = _last_page_fit(built)
    return World(plan_of([built]), _empty_editorial(), {})


def _order_world(numbers: list[int], *, desks: list[str] | None = None) -> World:
    pages = []
    for index, number in enumerate(numbers):
        desk = desks[index] if desks is not None and index < len(desks) else ""
        built = filled(max(1, number))
        if desk:
            built = built.model_copy(update={"desk": desk})
        if index == len(numbers) - 1:
            built = _last_page_fit(built.model_copy(update={"n": number}))
        else:
            built = built.model_copy(update={"n": number})
        if index == 0:
            built = built.model_copy(update={"rids": ["r1", *built.rids]})
        pages.append(built)
    temp = [one.model_copy(update={"n": position}) for position, one in enumerate(pages, start=1)]
    plan = plan_of(temp)
    if numbers != list(range(1, len(numbers) + 1)):
        plan = plan.model_copy(update={"pages": pages})
    return World(plan, _empty_editorial(), {})
