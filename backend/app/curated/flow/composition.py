"""Compose a named block composition into the pages the reader draws.

The department's geometry lives in style data: `blocks.json` names the layers and
effects, `tokens.json` states the floors, and `forms.json` names which block draws
the lead, a follower and a wall. This module is the one interpreter: it resolves
typed facts and writes existing plan fields. Fact words, measured text, layer
placement, wall sheets and accessibility checks each own one small module.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_recipe import FormRecipe
from app.curated.contracts.form_route import (
    RouteSelection,
    RungSpec,
    ShapeRule,
    passes_predicate,
    resolve_fact,
)
from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRef
from app.curated.contracts.style import Frame, Style

from .composition_checks import with_furniture
from .composition_facts import entries_for, items_for, token_for, values_for
from .composition_types import Scene, Slots, item_scene_for, item_values, scene_for
from .errors import FlowError
from .form_compose import selected_recipe
from .form_marks import compile_form_marks, validate_form_marks
from .form_method import Arrangement, arrange, house_night
from .form_primitives import _desk, _floors, _groups, band_height
from .plan import desk_of_group, palette_for_look
from .shape_layout import ShapeResult


def compose_named(name: str, scene: Scene, findings: list[Reason] | None = None) -> list[Primitive]:
    """A named page shape's page: a `regions` block is solved into plan primitives.

    A shape's own reasons (a type run moved to its ground, a crop refused) join the
    edition's record through `findings`; nothing is dropped between the shape and the plan.
    """
    return shape_named(name, scene, findings).primitives


def shape_named(name: str, scene: Scene, findings: list[Reason] | None = None) -> ShapeResult:
    """One named page shape, measured: its primitives, its rows, or its refusal."""
    block = scene.style.blocks.get(name)
    if block is None:
        raise FlowError(f"the style has no composition `{name}`")
    if block.primitives[0].type != "regions":
        raise FlowError(f"`{name}` is not a page shape")
    from .book import cuts_for
    from .shape_layout import render_shape

    def values_for(index: int) -> Slots:
        if scene.items:
            return item_values(scene.items[min(index, len(scene.items) - 1)])
        rows = scene.rows[min(index, len(scene.rows) - 1) :][:1] or scene.rows[:1]
        return values_for_rows(rows, scene)

    result = render_shape(scene, block, cuts_for(scene.style), values_for)
    if findings is not None:
        findings.extend(result.findings)
    return result


def composed_shape(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    *,
    drawer: str | None = None,
) -> tuple[str, ShapeResult]:
    """The page shape a route draws on this frame, with its solved rows."""
    from .book import cuts_for
    from .shape_layout import render_shape

    chosen = selected_recipe(editorial, style, facts, drawer=drawer)
    if chosen is not None:
        route, direction, recipe = chosen
        frame = next((one for one in style.frames if one.frame_id == frame_id), None)
        name = route.composition or recipe.composition
        items = items_for(editorial, facts, route) if route.count_from == "facts" else []
        if frame is not None and name is not None and items:
            return name, shape_named(name, item_scene_for(style, direction, route, frame, items))
    admitted = admitted_composition(editorial, facts, style, frame_id, drawer=drawer)
    if admitted is None:
        raise FlowError("no composed route on this frame")
    route, direction, recipe, frame = admitted
    name = route.composition or recipe.composition
    if name is None:
        raise FlowError("the route names no composition")
    block = style.blocks[name]
    if block.primitives[0].type != "regions":
        raise FlowError(f"`{name}` is not a page shape")
    groups = _groups(route, entries_for(editorial, facts, route))
    floors = _floors(direction, route)
    choice = arrange(groups, frame, floors)
    rows = [row for _, band_rows in groups[: choice.lead_bands] for row in band_rows] or groups[0][
        1
    ]
    scene = scene_for(
        style, direction, route, frame, rows, groups[0][0], floors, len(groups), frame.height_px
    )

    def values_for_entry(index: int) -> Slots:
        one = rows[min(index, len(rows) - 1) :][:1] or rows[:1]
        return values_for(one, style, direction, route, len(groups))

    result: ShapeResult = render_shape(scene, block, cuts_for(style), values_for_entry)
    return name, result


def values_for_rows(rows: Sequence[Entry], scene: Scene) -> Slots:
    """The words one row's entries print, from the same resolver every band uses.

    The desk line counts the PAGE's shows and their aired episodes, not the one row's:
    a five-show page never states "1 episode".
    """
    total = scene.total or len(scene.rows)
    values = dict(values_for(rows, scene.style, scene.direction, scene.route, total))
    # A repeat's `requires` reads the slots: `entries` states the scene's own rows, so a
    # bands repeat that bills the followers passes exactly when the scene carries any.
    values["entries"] = str(len(scene.rows) or len(rows))
    values["route.desk"] = _desk(
        scene.rows, total, route=scene.route, style=scene.style, episodes=scene.episodes
    )
    return values


def admitted_composition(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    *,
    drawer: str | None = None,
    route: RouteSelection | None = None,
) -> tuple[RouteSelection, FormDirection, FormRecipe, Frame] | None:
    """The one admission rule: a named composition, a frame and real entries."""
    chosen = selected_recipe(editorial, style, facts, drawer=drawer, route=route)
    if chosen is None:
        return None
    route, direction, recipe = chosen
    if recipe.composition is None:
        return None
    frame = next((one for one in style.frames if one.frame_id == frame_id), None)
    if frame is None or not entries_for(editorial, facts, route):
        return None
    return route, direction, recipe, frame


def will_render_composition(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    *,
    drawer: str | None = None,
) -> bool:
    """Whether a block composition, not a hand-drawn drawer, owns this route."""
    return admitted_composition(editorial, facts, style, frame_id, drawer=drawer) is not None


def render_composition(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    *,
    drawer: str | None = None,
) -> PagePlan:
    """Draw every desk's own pages from its route's named blocks, once, before the reader.

    One desk is one department: the route that names a composition draws that desk's pages
    and keeps every other page of the paper (EXTENSIBILITY-GAPS G17). A paper of several
    departments therefore prints each desk in its own shape, and the judge's trial `drawer`
    still names the incumbent's recipe.
    """
    drawn = plan
    for admitted in _admissions(editorial, facts, style, plan.frame_id, drawer=drawer):
        drawn = _draw_desk(drawn, admitted, editorial, facts, style)
    return drawn


def _admissions(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    *,
    drawer: str | None = None,
) -> list[tuple[RouteSelection, FormDirection, FormRecipe, Frame]]:
    """Every desk's admitted composition, the incumbent's first, each once.

    `art.routes` is one record per desk the editor selected a route for; a plan written
    before that field existed states its one route and keeps one form.
    """
    art = editorial.art
    routes = art.routes or ((art.route,) if art.route is not None else ())
    incumbent = art.route.route_id if art.route is not None else None
    admitted: list[tuple[RouteSelection, FormDirection, FormRecipe, Frame]] = []
    for route in routes:
        found = admitted_composition(
            editorial,
            facts,
            style,
            frame_id,
            drawer=drawer if route.route_id == incumbent else None,
            route=route,
        )
        if found is not None:
            admitted.append(found)
    return admitted


def _draw_desk(
    plan: PagePlan,
    admitted: tuple[RouteSelection, FormDirection, FormRecipe, Frame],
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> PagePlan:
    """One desk's sheets, on the pages it owns: the rest of the paper is untouched.

    The desk tries its route's rungs in the style's own order. A shape whose measured ink
    leaves its box refuses itself before it is drawn, and the material falls to the next
    rung that names a shape, with one stated reason. A route whose rungs all refuse keeps
    the pour's own pages, and the paper states that too: the desk is never half-drawn and
    nothing it prints ever leaves the paper.
    """
    route, direction, recipe, frame = admitted
    entries = entries_for(editorial, facts, route)
    groups = _groups(route, entries)
    ladder = _shape_ladder(route, style, groups)
    refusals: list[Reason] = []
    drawn: _Sheets | None = None
    drawn_route = route
    chosen_reason: Reason | None = None
    for index, (candidate, reason) in enumerate(ladder):
        found = _desk_sheets(candidate, direction, recipe, frame, style, groups)
        if found.refused is None:
            drawn, drawn_route, chosen_reason = found, candidate, reason
            break
        later = ladder[index + 1][0] if index + 1 < len(ladder) else None
        refusals.append(_refusal(found.refused, candidate, later, grammar=found))
    if drawn is None:
        return _kept(plan, route, [*refusals, *(r for _c, r in ladder if r is not None)])
    route, choice, floors = drawn_route, drawn.choice, drawn.floors
    # Every rung that refused states its reason on the page that replaced it, and the
    # drawn shape states the fact that chose it (or that no fact separated the rows).
    sheets, shape_findings = (
        drawn.sheets,
        [
            *([chosen_reason] if chosen_reason is not None else []),
            *refusals,
            *drawn.findings,
        ],
    )
    if choice is None:
        raise FlowError("a drawn desk states how its bands were arranged")
    template = plan.pages[0]
    total = max(1, len(sheets))
    pages: list[Page] = []
    sheets = sheets or [("lead", [])]
    # The desk's page is its own row: stock, Look palette and section id (amendment 35).
    record = style.desk_row(route.desk_id)
    look = style.look(record.look) if record is not None and record.look else None
    palette = palette_for_look(style, look) if look is not None else None
    for number, (_kind, primitives) in enumerate(sheets, start=1):
        primitives = with_furniture(primitives, style, route, frame, number, total, entries, floors)
        pages.append(
            Page(
                n=number,
                role="body",
                section=(record.section if record is not None else None) or template.section,
                stock=(record.stock if record is not None else False) or template.stock,
                palette=palette,
                slack_px=template.slack_px,
                primitives=primitives,
                air=number == 1,
                finding=choice.reason if number == 1 else template.finding,
            )
        )
    marked = []
    for page, (kind, _primitives) in zip(pages, sheets, strict=True):
        # Only the hero page carries the one crossing numeral; a koma wall's panels do not.
        primitives = compile_form_marks(
            direction,
            page.primitives,
            facts,
            ground=plan.palette.paper,
            cross=kind == "lead",
            night=house_night(style),
        )
        validate_form_marks(primitives)
        marked.append(page.model_copy(update={"primitives": primitives, "desk": route.desk_id}))
    # A route whose entries are stated batches (a franchise's aired episodes) prints one band
    # for them: the band carries no per-item primitive, so the page states the source item
    # ids it represents. The critic's once rule and the contents read those ids.
    represented = [
        item_id
        for entry in entries
        if entry.batch is not None
        for item_id in entry.batch.item_ids
    ]
    if represented and marked:
        planned = {
            *(feature.item_id for feature in editorial.features),
            *editorial.order,
            *(line.item_id for feature in editorial.features for line in feature.also),
            *(item for pair in editorial.pairings for item in pair.item_ids),
            *(item for group in editorial.rundown for item in group.item_ids),
            *editorial.coming_up,
            *(item for more in editorial.rundown_more for item in more.item_ids),
            *(item for desk in editorial.desks for item in desk.item_ids),
        }
        ids = [one for one in dict.fromkeys(represented) if one in planned]
        feature_ids = {feature.item_id for feature in editorial.features}
        marked[0] = marked[0].model_copy(
            update={
                "feats": [one for one in ids if one in feature_ids],
                "rids": [one for one in ids if one not in feature_ids],
            }
        )
    return _replaced(plan, marked, desk=route.desk_id, findings=shape_findings)


@dataclass(frozen=True)
class _Sheets:
    """One rung's drawn sheets: what it printed, the rows it could not, and its reasons."""

    sheets: list[tuple[str, list[Primitive]]] = field(default_factory=list)
    findings: list[Reason] = field(default_factory=list)
    floors: Mapping[str, int] = field(default_factory=dict)
    choice: Arrangement | None = None
    refused: Reason | None = None
    """The shape's own `fit.shape_refused`, or None when every sheet fitted its box."""


def _desk_sheets(
    route: RouteSelection,
    direction: FormDirection,
    recipe: FormRecipe,
    frame: Frame,
    style: Style,
    groups: Sequence[tuple[str, list[Entry]]],
) -> _Sheets:
    """One rung's sheets, measured: the page shape, its follower bands and its walls."""
    floors = _floors(direction, route)
    choice = arrange(groups, frame, floors)
    narrow = frame.width_px < 500
    token = token_for(style, route)
    if token.lead_height_share is None:
        raise FlowError(f"{route.plane_token} states no lead height share")
    room = (
        frame.height_px
        - frame.folio_bottom_px
        - max(floors["folio_room_px"], floors.get("credit_room_px", floors["folio_room_px"]))
    )
    wanted = floors.get("phone_banner", floors.get("band", 0))
    if not narrow:
        wanted = floors.get("banner", wanted)
    if len(groups) == 1:
        lead_h = room
    elif narrow:
        lead_h = room - floors.get("follower_phone", floors.get("band", 0))
    else:
        lead_h = min(int(room * token.lead_height_share), wanted)
    on_lead, rest = groups[: choice.lead_bands], groups[choice.lead_bands :]
    sheets: list[tuple[str, list[Primitive]]] = []
    findings: list[Reason] = []
    day_episodes = sum(1 for _, band_rows in groups for row in band_rows if row.episode is not None)
    if on_lead:
        follower_room = max(0, room - lead_h)
        count = max(1, len(on_lead) - 1)
        key, _rows = on_lead[0]
        name = route.composition or recipe.composition or ""
        first = shape_named(
            name,
            scene_for(
                style,
                direction,
                route,
                frame,
                [
                    row
                    for _, band_rows in (groups if not route.followers else on_lead)
                    for row in band_rows
                ],
                key,
                floors,
                len(groups),
                lead_h,
                episodes=day_episodes,
            ),
            findings=findings,
        )
        if first.refused is not None:
            return _Sheets(findings=findings, floors=floors, choice=choice, refused=first.refused)
        if not route.followers:
            rest = []
        lead_is_shape = style.blocks[name].primitives[0].type == "regions"
        # A page shape draws its own bands (a `repeat` over the entries), so the follower
        # stamp must not draw a second copy of the same shows.
        bands = () if lead_is_shape else (on_lead[1:] if route.followers else ())
        primitives = list(first.primitives)
        for index, (franchise, band_rows) in enumerate(bands):
            follower_h = (
                min(follower_room // count, band_height(band_rows, floors, narrow=narrow))
                if follower_room
                else 0
            )
            primitives.extend(
                compose_named(
                    recipe.follow_composition or "",
                    scene_for(
                        style,
                        direction,
                        route,
                        frame,
                        band_rows,
                        franchise,
                        floors,
                        len(groups),
                        follower_h,
                        episodes=day_episodes,
                        y=lead_h + index * follower_h,
                        slot="follower",
                        right=index % 2 == 1 and not narrow,
                        studio=True,
                    ),
                    findings=findings,
                )
            )
        sheets.append(("lead", primitives))
    for start in range(0, len(rest), choice.wall_size):
        wall = rest[start : start + choice.wall_size]
        entries_wall = [(rows[0].series_id or key, rows[0]) for key, rows in wall]
        wall_scene = scene_for(
            style,
            direction,
            route,
            frame,
            [entry for _, entry in entries_wall],
            "",
            floors,
            len(entries_wall),
            0,
            slot="index",
        )
        if not recipe.wall_composition:
            # The wall's shape is the recipe's row, never a name in code: a desk that
            # prints more shows than its lead sheet holds states its wall block.
            raise FlowError(
                f"the recipe `{recipe.recipe_id}` states no wall_composition for its rest"
            )
        walled = shape_named(recipe.wall_composition, wall_scene, findings=findings)
        if walled.refused is not None:
            return _Sheets(findings=findings, floors=floors, choice=choice, refused=walled.refused)
        sheets.append(("wall", walled.primitives))
    return _Sheets(sheets=sheets, findings=findings, floors=floors, choice=choice)


def _shape_ladder(
    route: RouteSelection,
    style: Style,
    groups: Sequence[tuple[str, list[Entry]]],
) -> list[tuple[RouteSelection, Reason | None]]:
    """The rung's shape, then the route's own later rungs that name a page shape.

    A rung may state several shapes and the fact that earns each one (`RungSpec.shapes`,
    D34). The chooser runs FIRST, on measured row facts, so a shape that no fact earns is
    never drawn: equality is a claim, not a fallback. The chosen shape walks the fit law
    like any other, and the rung's own shape follows it — the material falls to the equal
    diptych and states why (D43: fall back, never fail the edition).

    A rung that names no shape is drawn by the legacy drawer, so the walk stops there: the
    fallback is the style's own next SHAPE, never a shape invented for one desk.
    """
    record = next((one for one in style.form_routes if one.route_id == route.route_id), None)
    if record is None:
        return [(route, None)]
    rung = record.rungs[route.rung]
    ladder: list[tuple[RouteSelection, Reason | None]] = []
    chosen = _chosen_shape(rung, groups)
    if chosen is not None:
        turned, reason, band = chosen
        ladder.append((_with_bands(route, turned, band), reason))
    ladder.append((route, _equality_reason(rung, groups) if _states_equality(rung) else None))
    for index, later in enumerate(record.rungs[route.rung + 1 :], start=route.rung + 1):
        if later.composition is None:
            break
        ladder.append(
            (
                route.model_copy(
                    update={
                        "rung": index,
                        "form": later.form,
                        "min_entries": later.min_entries,
                        "max_entries": later.max_entries,
                        "composition": later.composition,
                        "followers": later.followers,
                        "floor_px": dict(later.floor_px),
                        "band_sort": later.band_sort or route.band_sort,
                    }
                ),
                None,
            )
        )
    return ladder


def _row_values(rule: ShapeRule, rows: Sequence[Entry]) -> list[dict[str, object]]:
    """The values each band's rows state for the rule's predicates, nothing resolved twice."""
    out: list[dict[str, object]] = []
    for entry in rows:
        stated: dict[str, object] = {}
        held = True
        for predicate in rule.when:
            value = resolve_fact(predicate.path, [], [entry])
            stated[predicate.path] = value[0] if isinstance(value, list) and value else value
            held = held and passes_predicate(predicate, value)
        if held:
            out.append(stated)
    return out


def _chosen_shape(
    rung: RungSpec, groups: Sequence[tuple[str, list[Entry]]]
) -> tuple[ShapeRule, Reason, str] | None:
    """The first shape rule one band earns alone, and the fact that states it.

    A band earns a shape when ANY of its rows states the fact (a show that premiered this
    window is a premiere wherever its band starts). Exactly one band must earn it: a fact
    two bands share separates nothing.
    """
    for rule in rung.shapes:
        earned = [(key, _row_values(rule, rows)) for key, rows in groups if _row_values(rule, rows)]
        if len(earned) != 1:
            continue
        key, stated = earned[0]
        first = stated[0]
        return (
            rule,
            Reason(
                kind="art",
                code="shape.chosen",
                params={
                    "composition": rule.composition,
                    "fact": str(next(iter(first))),
                    "value": first[next(iter(first))],  # type: ignore[dict-item]
                    "band": key,
                },
            ),
            key,
        )
    return None


def _states_equality(rung: RungSpec) -> bool:
    """Whether this rung says what its bands are equal in: a rule's fact, or its own."""
    return bool(rung.shapes) or rung.equal_fact is not None


def _equality_reason(rung: RungSpec, groups: Sequence[tuple[str, list[Entry]]]) -> Reason:
    """Why the equal shape prints: no fact separated the rung's bands, or more than one did."""
    path = rung.shapes[0].when[0].path if rung.shapes else str(rung.equal_fact or "")
    matching = sum(1 for rule in rung.shapes for _key, rows in groups if _row_values(rule, rows))
    return Reason(
        kind="art",
        code="shape.equal",
        params={
            "composition": str(rung.composition or ""),
            "fact": path,
            "bands": len(groups),
            "separating": matching,
        },
    )


def _with_bands(route: RouteSelection, rule: ShapeRule, band: str) -> RouteSelection:
    """The chosen band prints first, so a hero plate is the show the fact earned.

    The hero shape's lead plate is its first row, so the row order is part of the choice: a
    premiere takes the hero and the other show hangs smaller. A band order the route states
    is the editor's; this only moves the band the fact named to the front, and a route that
    states no bands is left exactly as the editor stated it.
    """
    bands = route.franchise_bands
    if not bands:
        return route.model_copy(update={"composition": rule.composition})
    first = next((one for one in bands if one[0] == band), None)
    if first is None:
        return route.model_copy(update={"composition": rule.composition})
    rest = tuple(one for one in bands if one[0] != band)
    return route.model_copy(
        update={"composition": rule.composition, "franchise_bands": (first, *rest)}
    )


def _refusal(
    refused: Reason,
    tried: RouteSelection,
    chosen: RouteSelection | None,
    *,
    grammar: _Sheets,
) -> Reason:
    """The one reason a refused shape states: the box it overran, and the rung that follows."""
    params = dict(refused.params)
    params.update(
        {
            "rung": tried.rung,
            "composition": str(tried.composition or ""),
            "next_rung": chosen.rung if chosen is not None else -1,
            "next_composition": str(chosen.composition or "") if chosen is not None else "",
            "region": str(refused.params.get("region", "")),
        }
    )
    return Reason(kind="limit", code="fit.shape_refused", params=params)


def _kept(plan: PagePlan, route: RouteSelection, refusals: list[Reason]) -> PagePlan:
    """No rung fits: the pour's own pages print, and the paper states why it kept them."""
    return plan.model_copy(update={"findings": [*plan.findings, *refusals]})


def _replaced(plan: PagePlan, sheets: list[Page], *, desk: str, findings: list[Reason]) -> PagePlan:
    """The desk's sheets replace only the material they print; every other page is kept.

    The sheets stand where the desk printed: at its first page. A desk the pour gave no page
    (nothing to list because the composition took it all) stands before the paper's own back
    matter, so a department never lands in front of the cover or behind the colophon. A desk
    whose pages hold items outside this route's entries keeps those items: the route replaces
    what it drew, never the whole department. Page numbers and reading order are the merged
    plan's. An untouched page keeps its own air.
    """
    pages = plan.pages
    replaced: set[str] = set()
    for sheet in sheets:
        replaced.update(sheet.feats)
        replaced.update(sheet.rids)
        replaced.update(one.item_id for one in sheet.primitives if one.item_id)
    at = next((index for index, page in enumerate(pages) if page.desk == desk), None)
    if at is None:
        at = next(
            (
                index
                for index, page in enumerate(pages)
                if page.role in ("back-cover", "colophon") or page.section in BACK_MATTER_SECTIONS
            ),
            len(pages),
        )
    kept: list[Page] = []
    insert_at: int | None = None
    for index, page in enumerate(pages):
        if index == at:
            insert_at = len(kept)
        if page.desk == desk:
            remaining = (
                set(page.feats) | set(page.rids) | {one.item_id for one in page.primitives if one.item_id}
            ) - replaced
            if not remaining:
                continue
            kept.append(
                page.model_copy(
                    update={
                        "primitives": [
                            one
                            for one in page.primitives
                            if not (one.item_id and one.item_id in replaced)
                        ],
                        "feats": [one for one in page.feats if one not in replaced],
                        "rids": [one for one in page.rids if one not in replaced],
                    }
                )
            )
            continue
        if page.desk:
            kept.append(
                page.model_copy(
                    update={
                        "primitives": [
                            one
                            for one in page.primitives
                            if desk_of_group(one.group_id or "") != desk
                        ],
                    }
                )
            )
            continue
        parts = [
            part
            for part in page.primitives
            if not (part.item_id and part.item_id in replaced)
            and desk_of_group(part.group_id or "") != desk
        ]
        if not parts and not (set(page.feats + page.rids) - replaced):
            continue
        kept.append(
            page.model_copy(
                update={
                    "primitives": parts,
                    "feats": [one for one in page.feats if one not in replaced],
                    "rids": [one for one in page.rids if one not in replaced],
                }
            )
        )
    if insert_at is None:
        insert_at = len(kept)
    merged = [*kept[:insert_at], *sheets, *kept[insert_at:]]
    numbered = [
        page.model_copy(update={"n": number}) for number, page in enumerate(merged, start=1)
    ]
    return plan.model_copy(
        update={
            "pages": numbered,
            "reading_order": [
                PrimitiveRef(page_n=page.n, index=index)
                for page in numbered
                for index in range(len(page.primitives))
            ],
            "findings": [*plan.findings, *findings],
        }
    )
