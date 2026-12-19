"""Compile one style-owned page recipe into the body of a composed paper.

This is the second door's inner seam: a form route no longer replaces the whole
paper after More was counted. It contributes pages while the book is composed,
so cover, contents, More and the colophon keep their places. No department is
named here: the route states the recipe, the recipe states the ownership and the
predicates, and this module only compiles them onto pages the composer already
knows how to draw.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.common import Box, Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.form_recipe import FormRecipe
from app.curated.contracts.form_route import (
    RouteSelection,
    passes_predicate,
    resolve_fact,
)
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, TextLine
from app.curated.contracts.picture_facts import content_size, of
from app.curated.contracts.plates import body_pictures, printed_picture
from app.curated.contracts.shots import ShotRules, kept_share
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.type_ground import visible_share
from app.curated.typeset import Cut

from .errors import FlowError
from .furniture.closing import panel_reserve
from .plan import Edition
from .pour import pour
from .section_types import Section


@dataclass(frozen=True)
class RecipeResult:
    """The body pages a recipe contributed, the ones it owns and its reasons."""

    pages: list[Page] = field(default_factory=list)
    owned: frozenset[int] = frozenset()
    lead: int | None = None
    findings: list[Reason] = field(default_factory=list)


def recipe_admitted(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    recipe: FormRecipe,
) -> bool:
    """Whether this recipe's typed predicates hold on the items the plan prints."""
    ids = dict.fromkeys(
        [
            *editorial.order,
            *(feature.item_id for feature in editorial.features),
            *(item_id for pair in editorial.pairings for item_id in pair.item_ids),
            *(item_id for group in editorial.rundown for item_id in group.item_ids),
            *editorial.coming_up,
        ]
    )
    items = [facts[item_id] for item_id in ids if item_id in facts]
    return all(
        any(
            passes_predicate(predicate, resolve_fact(predicate.path, [item], tuple(item.entries)))
            for item in items
        )
        for predicate in recipe.requires
    )


def selected_recipe(
    editorial: EditorialPlan,
    style: Style,
    facts: Mapping[str, ItemFacts],
    *,
    drawer: str | None = None,
    route: RouteSelection | None = None,
) -> tuple[RouteSelection, FormDirection, FormRecipe] | None:
    """The selected route's recipe, or one a judge trial draws, when its rules hold.

    `route` names the desk whose recipe to read; absent, the edition's incumbent. One desk's
    record per call is what lets a paper of several departments draw each in its own shape.
    """
    art = editorial.art
    route = route if route is not None else art.route
    named = drawer if drawer is not None else (route.drawer if route is not None else None)
    if route is None or named is None:
        return None
    # A judge trial may draw only a recipe owned by this route's plane. The style's
    # form_routes already state each drawer's plane; a mismatch is not a candidate.
    if (
        drawer is not None
        and drawer != route.drawer
        and not any(
            row.drawer == named and row.grammar.plane == route.plane_token
            for row in style.form_routes
        )
    ):
        return None
    recipe = style.form_recipes.get(named)
    if recipe is None or not art.forms:
        return None
    # A fact that is not on the paper cannot admit a form.
    if not recipe_admitted(editorial, facts, recipe):
        return None
    direction = next((form for form in art.forms if form.route_id == route.route_id), None)
    if direction is None:
        return None
    return route, direction, recipe


def compose_recipe(
    *,
    built: Sequence[Section],
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    cuts: Mapping[str, Cut],
    frame: Frame,
    edition: Edition,
    offset: int,
    reserve_px: int,
    route: RouteSelection,
    direction: FormDirection,
    recipe: FormRecipe,
) -> RecipeResult:
    """Pour each route-owned feature onto its own page and keep the other sections.

    The pour is the composer's own: this module chooses page ownership, never a
    primitive size or a type cut. A recipe whose page bound cannot hold a story
    falls back to the composer's own bound and states why, so no article is cut
    short to satisfy a style number.
    """
    # The main pour already ran these sections: a page-format department's PageFiller is a
    # stateful object (remaining/printed/page), so re-pouring the same one would find it
    # spent and silently drop its pages. Each recipe pour gets a fresh filler over the same ids.
    built = [
        replace(section, pages=replace(section.pages)) if section.pages is not None else section
        for section in built
    ]
    feature_ids = [
        feature.item_id
        for feature in editorial.features
        if (item := facts.get(feature.item_id)) is not None and item.shape == route.shape
    ]
    if not feature_ids:
        return RecipeResult()
    owned = {
        item_id
        for item_id in feature_ids
        if any(
            feature.item_id == item_id and feature.cut is not None and feature.mode == "full"
            for feature in editorial.features
        )
    }
    findings = [
        Reason(
            kind="layout",
            code="form.recipe_page",
            params={"shape": str(route.shape), "form": route.form},
        )
    ]
    pages: list[Page] = []
    owned_pages: list[Page] = []
    lead_page: int | None = None
    cursor = offset + 1
    rest: list[Section] = []
    for section in built:
        section_ids = [item_id for item_id in section.features if item_id in feature_ids]
        if not section_ids or not all(item_id in owned for item_id in section_ids):
            rest.append(section)
            continue
        limit = (
            recipe.lead_max_pages if section_ids[0] == editorial.lead else recipe.feature_max_pages
        )
        poured = _pour_section(
            (section,),
            limit=limit,
            style=style,
            cuts=cuts,
            frame=frame,
            edition=edition,
            offset=cursor - 1,
        )
        if poured.too_tall:
            findings.append(
                Reason(
                    kind="limit",
                    code="form.next_best_shape_after_photo",
                    params={"form": route.form},
                )
            )
        pages.extend(poured.pages)
        owned_pages.extend(poured.pages)
        if section_ids[0] == editorial.lead and poured.pages:
            lead_page = poured.pages[0].n
        cursor += len(poured.pages)
    if rest:
        tail = pour(
            rest,
            style=style,
            frame=frame,
            cuts=cuts,
            edition=edition,
            offset=cursor - 1,
            reserve_px=reserve_px,
        )
        pages.extend(tail.pages)
    if not any(primitive.type == "picture" for page in pages for primitive in page.primitives):
        findings.append(
            Reason(kind="limit", code="art.no_art", params={"source": direction.fill.source})
        )
    return RecipeResult(
        pages=pages,
        owned=frozenset(page.n for page in owned_pages),
        lead=lead_page,
        findings=findings,
    )


@dataclass(frozen=True)
class RecipePass:
    """The book's one hook into a routed form, from body pages to final marks."""

    chosen: tuple[RouteSelection, FormDirection, FormRecipe] | None = None
    body: RecipeResult | None = None

    @classmethod
    def start(
        cls,
        editorial: EditorialPlan,
        style: Style,
        facts: Mapping[str, ItemFacts],
        built: Sequence[Section],
        cuts: Mapping[str, Cut],
        frame: Frame,
        edition: Edition,
        offset: int,
        drawer: str | None = None,
    ) -> RecipePass:
        chosen = selected_recipe(editorial, style, facts, drawer=drawer)
        if chosen is None:
            return cls()
        route, direction, recipe = chosen
        if recipe.composition is not None:
            # A named composition draws the whole department after furniture;
            # it does not pour a second body beneath the cover.
            return cls()
        return cls(
            chosen,
            compose_recipe(
                built=built,
                editorial=editorial,
                facts=facts,
                style=style,
                cuts=cuts,
                frame=frame,
                edition=edition,
                offset=offset,
                reserve_px=panel_reserve(style, editorial, facts, cuts, frame),
                route=route,
                direction=direction,
                recipe=recipe,
            ),
        )

    @property
    def findings(self) -> list[Reason]:
        return self.body.findings if self.body is not None else []

    def stamp(
        self, composed: PagePlan, facts: Mapping[str, ItemFacts], style: Style
    ) -> PagePlan | None:
        if self.chosen is None or self.body is None or not self.body.owned:
            return None
        route, direction, recipe = self.chosen
        return stamp_recipe(
            composed,
            owned=self.body.owned,
            lead=self.body.lead,
            route=route,
            direction=direction,
            recipe=recipe,
            facts=facts,
            findings=self.body.findings,
            style=style,
        )


@dataclass(frozen=True)
class _Poured:
    pages: list[Page]
    too_tall: bool = False


def _pour_section(
    sections: Sequence[Section],
    *,
    limit: int,
    style: Style,
    cuts: Mapping[str, Cut],
    frame: Frame,
    edition: Edition,
    offset: int,
) -> _Poured:
    """One feature at a time, at the recipe's page bound when it fits."""
    try:
        return _Poured(
            list(
                pour(
                    sections,
                    style=style,
                    frame=frame,
                    cuts=cuts,
                    edition=edition,
                    offset=offset,
                    max_pages=limit,
                ).pages
            )
        )
    except FlowError:
        return _Poured(
            list(
                pour(
                    sections,
                    style=style,
                    frame=frame,
                    cuts=cuts,
                    edition=edition,
                    offset=offset,
                ).pages
            ),
            too_tall=True,
        )


def _target_ratio(aspect: str | None) -> float | None:
    if aspect is None:
        return None
    wide, _, tall = aspect.partition(":")
    try:
        return float(wide) / float(tall)
    except (ValueError, ZeroDivisionError):
        return None


def _give_back_crops(
    pages: Sequence[Page],
    recipe: FormRecipe,
    facts: Mapping[str, ItemFacts],
    route: RouteSelection,
    findings: list[Reason],
) -> None:
    """Keep the whole still when a target crop would cut a source that states no rect.

    The owner closed detector work: a focus point is not a keep-whole box. A shape
    that needs a crop gives the frame back and names the reason once per route.
    """
    target = _target_ratio(recipe.crop_target_aspect)
    if target is None:
        return
    gave_back = False
    for page in pages:
        primitives = list(page.primitives)
        for index, primitive in enumerate(primitives):
            if primitive.type != "picture":
                continue
            item = facts.get(primitive.picture_item_id or primitive.item_id or "")
            # The plate's own picture, by the address it draws: a panel that prints a body
            # picture is given back ITS aspect, never its item's lead (`contracts.plates`).
            picture: Picture | None = (
                printed_picture(primitive.src, item.picture, body_pictures(item))
                if item is not None
                else None
            )
            capacity = of(picture).capacity if picture is not None else None
            # The picture's own proportion is its content's: a short is portrait inside a 16:9 file.
            width_px, height_px = content_size(capacity) if capacity is not None else (None, None)
            if picture is None or width_px is None or height_px is None:
                continue
            native = width_px / height_px
            if abs(native - target) < 0.01:
                continue
            width = min(primitive.w_px, int(primitive.h_px * native))
            height = min(primitive.h_px, int(primitive.w_px / native))
            subject = capacity.subject if capacity is not None else None
            if subject is not None and picture is not None:
                # The give-back must not trade one cut for another (ADR-0116 §2): a box that
                # would keep less of the measured subject than the shot rules allow is left as
                # the plate measured it.
                window = visible_share(
                    picture, Box(primitive.x_px, primitive.y_px, max(1, width), max(1, height))
                )
                if kept_share(subject.box, window) < ShotRules().keep_share:
                    continue
            primitives[index] = primitive.model_copy(
                update={"w_px": max(1, width), "h_px": max(1, height)}
            )
            gave_back = True
        page.primitives[:] = primitives
    if gave_back:
        findings.append(
            Reason(
                kind="layout",
                code="crop.gave_back",
                params={"shape": str(route.shape), "form": route.form},
            )
        )


def stamp_recipe(
    plan: PagePlan,
    *,
    owned: frozenset[int],
    lead: int | None,
    route: RouteSelection,
    direction: FormDirection,
    recipe: FormRecipe,
    facts: Mapping[str, ItemFacts],
    findings: list[Reason],
    style: Style,
) -> PagePlan:
    """Put the editor's kicker, one monumental and one fill on the final plan.

    The book stamps after furniture has stated the page's numbers. A form mark
    must survive the last page rewrite, not sit on a draft the reader never sees.
    """
    pages = [page for page in plan.pages if page.n in owned]
    if not pages:
        return plan
    opener = pages[0].n
    filled = False
    _give_back_crops(plan.pages, recipe, facts, route, findings)
    label = style.labels.get(f"form.kicker.{direction.kicker.code}")
    if label is None:
        label = next(
            (
                value.labels.get(direction.kicker.code)
                for value in style.tokens.form.root.values()
                if direction.kicker.code in value.labels
            ),
            None,
        )
    stamped: list[Page] = []
    for page in plan.pages:
        primitives = list(page.primitives)
        if page.n not in owned:
            stamped.append(page)
            continue
        kicked = False
        for index, primitive in enumerate(primitives):
            group = primitive.group_id or ""
            if (
                not kicked
                and primitive.role == "label"
                and (group.endswith("head:page") or group.startswith("desk:"))
                and label is not None
            ):
                primitives[index] = primitive.model_copy(
                    update={
                        "lines": [
                            TextLine(text=label, width_px=min(primitive.w_px, len(label) * 11))
                        ]
                    }
                )
                primitives[index] = _mark(
                    primitives[index], route, direction, kicker=direction.kicker.code
                )
                kicked = True
        if page.n == opener:
            first = next((p for p in primitives if p.role == "title"), None)
            if first is not None:
                index = primitives.index(first)
                primitives[index] = _mark(first, route, direction, monumental=True)
        if not filled:
            art = next((p for p in primitives if p.type in ("picture", "rule")), None)
            if art is not None:
                index = primitives.index(art)
                values = (
                    {"fill_src": direction.fill.source}
                    if art.type == "picture"
                    else {"fill_fallback": direction.fill.fallback}
                )
                primitives[index] = _mark(art, route, direction, **values)
                filled = True
        ground = {"stock": recipe.lead_stock} if page.n == lead else {}
        stamped.append(page.model_copy(update={"primitives": primitives, **ground}))
    return plan.model_copy(update={"pages": stamped})


def _mark(
    primitive: Primitive, route: RouteSelection, direction: FormDirection, **values: object
) -> Primitive:
    """Add one decision to a primitive's mark, without replacing decisions already there."""
    mark = primitive.form or FormMarks(route_id=route.route_id, form=direction.form)
    return primitive.model_copy(update={"form": mark.model_copy(update=values)})
