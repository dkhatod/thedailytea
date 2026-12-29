"""Paper sections, source routing and the explainable smart-sort preview.

One scoped service: it reads the paper's style desks and paper-owned sections together,
validates and saves a whole configuration with a receipt, and previews routing over the
paper's real item pool through the shared SectionOffer/SectionInput contract. Nothing here
writes in preview; deleting a custom section keeps every source and item and reports what
moved to Unfiled. Published editions are never touched.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.desk_records import DeskRecord
from app.curated.contracts.paper_sections import (
    ROOMS,
    PaperSectionConfig,
    PaperSectionSpec,
    Placement,
    ReceiptChange,
    Room,
    RouteRelation,
    RoutingForecast,
    RoutingPreview,
    RoutingReceipt,
    SourceRoute,
    UnfiledSource,
)
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionGraph,
    SectionIntent,
)
from app.curated.contracts.style import Style
from app.repositories.paper_sections import PaperSectionRepository, PaperSectionRow, PaperSourceLink
from app.repositories.profiles import ProfileRepository
from app.services.paper_desks import followed_style
from app.services.section_material_capture import capture_section_materials


def _empty_graph() -> SectionGraph:
    return SectionGraph()


@dataclass(frozen=True)
class SectionsView:
    """The saved configuration, the style's own section ids, and the paper's source ids."""

    config: PaperSectionConfig
    style_ids: frozenset[str]
    source_ids: dict[str, uuid.UUID]
    sources: tuple[PaperSourceLink, ...]


@dataclass(frozen=True)
class SectionState:
    style: Style
    rows: list[PaperSectionRow]
    links: list[PaperSourceLink]
    config: PaperSectionConfig
    style_ids: frozenset[str]


def _style_parent(style: Style, desk: DeskRecord) -> str | None:
    if desk.parent is None:
        return None
    parent = style.desk_row(desk.parent)
    if parent is None or parent.parent is not None:
        return None
    return desk.parent


def _style_spec(style: Style, desk: DeskRecord) -> PaperSectionSpec:
    return PaperSectionSpec(
        id=desk.id,
        name=desk.name,
        parent=_style_parent(style, desk),
        position=desk.position,
        hidden=desk.hidden and not desk.fallback,
        room="usual",
        priority=desk.priority,
        cap=None,
        fallback=desk.fallback,
    )


def _row_constraints(row: PaperSectionRow | None, base: SectionConstraints) -> SectionConstraints:
    if row is None:
        return base
    allowed = row.capabilities if row.capabilities is not None else base.allowed_capabilities
    required = (
        row.required_capabilities if row.required_capabilities else base.required_capabilities
    )
    return SectionConstraints(
        allowed_capabilities=tuple(allowed) if allowed is not None else None,
        required_capabilities=tuple(required),
    )


def _row_intent(row: PaperSectionRow, base: SectionIntent) -> SectionIntent:
    if row.intent is None:
        return base
    return SectionIntent.model_validate(row.intent)


def _apply_row(style: Style, desk: DeskRecord, row: PaperSectionRow | None) -> PaperSectionSpec:
    base = _style_spec(style, desk)
    if row is None:
        return base
    return PaperSectionSpec(
        id=base.id,
        name=row.name or base.name,
        parent=row.parent if row.parent is not None else base.parent,
        position=row.position if row.position is not None else base.position,
        hidden=row.hidden,
        room=cast(Room, row.room),
        intent=_row_intent(row, base.intent),
        mode=base.mode,
        constraints=_row_constraints(row, base.constraints),
        priority=row.priority if row.priority is not None else base.priority,
        cap=row.cap,
        fallback=base.fallback,
    )


def _custom_spec(row: PaperSectionRow) -> PaperSectionSpec:
    base = SectionConstraints()
    return PaperSectionSpec(
        id=row.key,
        name=row.name or row.key,
        parent=row.parent,
        position=row.position if row.position is not None else 0,
        hidden=row.hidden,
        room=cast(Room, row.room),
        intent=_row_intent(row, SectionIntent()),
        mode="derived",
        constraints=_row_constraints(row, base),
        priority=row.priority if row.priority is not None else 0,
        cap=row.cap,
        fallback=False,
    )


def _tree_order(sections: Sequence[PaperSectionSpec]) -> tuple[PaperSectionSpec, ...]:
    top = sorted((s for s in sections if s.parent is None), key=lambda s: (s.position, s.id))
    children: dict[str, list[PaperSectionSpec]] = {}
    for section in sections:
        if section.parent is not None:
            children.setdefault(section.parent, []).append(section)
    ordered: list[PaperSectionSpec] = []
    for section in top:
        ordered.append(section)
        ordered.extend(sorted(children.get(section.id, ()), key=lambda s: (s.position, s.id)))
    return tuple(ordered)


async def load_state(
    session: AsyncSession, *, user_id: uuid.UUID, paper_id: uuid.UUID
) -> SectionState:
    await ProfileRepository(session, user_id=user_id).get(paper_id)
    style = await followed_style(session, user_id=user_id, profile_id=paper_id)
    repo = PaperSectionRepository(session, user_id=user_id)
    rows = await repo.rows(paper_id)
    links = await repo.sources(paper_id)
    route_rows = await repo.list_routes(paper_id)
    graph_raw = await repo.graph(paper_id)
    style_ids = frozenset(desk.id for desk in style.desks)
    by_key = {row.key: row for row in rows}
    sections: list[PaperSectionSpec] = []
    for desk in sorted(style.desks, key=lambda one: (one.position, one.id)):
        sections.append(_apply_row(style, desk, by_key.pop(desk.id, None)))
    for row in sorted(
        by_key.values(), key=lambda one: (one.position if one.position is not None else 0, one.key)
    ):
        if row.custom:
            sections.append(_custom_spec(row))
    config_sections = _tree_order(sections)
    known_sections = {section.id for section in config_sections}
    routes: list[SourceRoute] = []
    for link in links:
        if link.home is not None and link.home in known_sections:
            routes.append(SourceRoute(source=link.alias, section=link.home, relation="home"))
    for route in route_rows:
        if route.section in known_sections:
            routes.append(
                SourceRoute(
                    source=route.alias,
                    section=route.section,
                    relation=cast(RouteRelation, route.relation),
                )
            )
    graph = SectionGraph.model_validate(graph_raw) if graph_raw is not None else _empty_graph()
    config = PaperSectionConfig(sections=config_sections, routes=tuple(routes), graph=graph)
    return SectionState(style=style, rows=rows, links=links, config=config, style_ids=style_ids)


def _view(state: SectionState, config: PaperSectionConfig) -> SectionsView:
    return SectionsView(
        config=config,
        style_ids=state.style_ids,
        source_ids={link.alias: link.source_id for link in state.links},
        sources=tuple(state.links),
    )


def _validate_supported(spec: PaperSectionSpec) -> None:
    constraints = spec.constraints
    if spec.mode != "derived":
        raise ValueError(
            f"section {spec.id!r} states mode {spec.mode!r};"
            " Fix: paper sections route in derived mode"
        )
    if (
        constraints.forbidden
        or constraints.assignments
        or constraints.featured_source is not None
        or constraints.optional
        or constraints.palette_from is not None
        or constraints.obligations
        or constraints.require
    ):
        raise ValueError(
            f"section {spec.id!r} states constraints this paper configuration does not own; "
            "Fix: state allowed_capabilities and required_capabilities only"
        )


def _normalize(state: SectionState, proposed: PaperSectionConfig) -> PaperSectionConfig:
    sources_by_alias = {link.alias: link for link in state.links}
    carried_ids = {
        row.key for row in state.rows if not row.custom and row.key not in state.style_ids
    }
    proposed_by_id = {section.id: section for section in proposed.sections}
    sections: list[PaperSectionSpec] = []
    for desk in sorted(state.style.desks, key=lambda one: (one.position, one.id)):
        base = _style_spec(state.style, desk)
        spec = proposed_by_id.pop(desk.id, base)
        _validate_supported(spec)
        if spec.fallback and not base.fallback:
            raise ValueError(
                f"section {spec.id!r} is a style desk, not the fallback; "
                "Fix: leave fallback unset on style desks"
            )
        sections.append(spec.model_copy(update={"fallback": base.fallback}))
    for spec in proposed_by_id.values():
        if spec.id in state.style_ids:
            continue
        if spec.id in carried_ids:
            raise ValueError(
                f"section {spec.id!r} is already a desk choice on this paper; "
                "Fix: edit it on the desks surface or choose another section id"
            )
        if spec.id.startswith(("reader_", "topic-")):
            raise ValueError(
                f"section {spec.id!r} is in the reserved reader/topic desk namespace; "
                "Fix: choose another section id or manage it on the desks surface"
            )
        _validate_supported(spec)
        if spec.fallback:
            raise ValueError(
                f"paper section {spec.id!r} cannot be the fallback; "
                "Fix: Unfiled holds material no section claims"
            )
        sections.append(spec)
    merged = PaperSectionConfig(
        sections=_tree_order(sections), routes=proposed.routes, graph=proposed.graph
    )
    known = {section.id for section in merged.sections}
    for route in merged.routes:
        if route.source not in sources_by_alias:
            raise ValueError(
                f"route names source {route.source!r} that is not on this paper; "
                "Fix: follow the source on this paper first"
            )
        if route.section not in known:
            raise ValueError(
                f"route names section {route.section!r} that does not exist; "
                "Fix: name a section in this paper"
            )
    return merged


def _row_for_section(
    spec: PaperSectionSpec, *, custom: bool, cloth: str | None = None
) -> PaperSectionRow:
    constraints = spec.constraints
    return PaperSectionRow(
        key=spec.id,
        name=spec.name,
        parent=spec.parent,
        custom=custom,
        room=spec.room,
        hidden=spec.hidden,
        position=spec.position,
        intent=spec.intent.model_dump(),
        capabilities=(
            tuple(constraints.allowed_capabilities)
            if constraints.allowed_capabilities is not None
            else None
        ),
        required_capabilities=tuple(constraints.required_capabilities),
        priority=spec.priority,
        cap=spec.cap,
        cloth=cloth,
    )


def _base_row_for_cloth(spec: PaperSectionSpec, *, cloth: str | None) -> PaperSectionRow:
    return PaperSectionRow(
        key=spec.id,
        name=None,
        parent=None,
        custom=False,
        room=spec.room,
        hidden=spec.hidden,
        position=None,
        intent=None,
        capabilities=None,
        required_capabilities=(),
        priority=None,
        cap=None,
        cloth=cloth,
    )


def _rows_for_config(state: SectionState, config: PaperSectionConfig) -> list[PaperSectionRow]:
    style_desks = {desk.id: desk for desk in state.style.desks}
    existing = {row.key: row for row in state.rows}
    rows: list[PaperSectionRow] = []
    for spec in config.sections:
        prior = existing.get(spec.id)
        cloth = prior.cloth if prior is not None else None
        if spec.id in style_desks:
            base = _style_spec(state.style, style_desks[spec.id])
            if spec == base:
                if cloth is not None:
                    rows.append(_base_row_for_cloth(spec, cloth=cloth))
                continue
            rows.append(_row_for_section(spec, custom=False, cloth=cloth))
        else:
            rows.append(_row_for_section(spec, custom=True, cloth=cloth))
    written = {row.key for row in rows}
    parents = {
        section.parent
        for section in config.sections
        if section.parent is not None and section.id in written
    }
    for parent_id in sorted(parents - written):
        desk = style_desks.get(parent_id)
        if desk is None:
            continue
        spec = _style_spec(state.style, desk)
        prior = existing.get(parent_id)
        cloth = prior.cloth if prior is not None else None
        rows.append(_base_row_for_cloth(spec, cloth=cloth))
    return rows


def _receipt(saved: PaperSectionConfig, proposed: PaperSectionConfig) -> RoutingReceipt:
    saved_sections = {section.id: section for section in saved.sections}
    proposed_sections = {section.id: section for section in proposed.sections}
    changes: list[ReceiptChange] = []
    for section_id in sorted(proposed_sections):
        spec = proposed_sections[section_id]
        if section_id not in saved_sections:
            changes.append(ReceiptChange(code="section_created", section=section_id))
        elif saved_sections[section_id] != spec:
            changes.append(ReceiptChange(code="section_updated", section=section_id))
    for section_id in sorted(saved_sections):
        if section_id not in proposed_sections:
            changes.append(ReceiptChange(code="section_deleted", section=section_id))
    saved_routes = set(saved.routes)
    proposed_routes = set(proposed.routes)
    for route in sorted(
        proposed_routes - saved_routes, key=lambda r: (r.source, r.section, r.relation)
    ):
        changes.append(
            ReceiptChange(
                code="route_added",
                source=route.source,
                section=route.section,
                relation=route.relation,
            )
        )
    for route in sorted(
        saved_routes - proposed_routes, key=lambda r: (r.source, r.section, r.relation)
    ):
        changes.append(
            ReceiptChange(
                code="route_removed",
                source=route.source,
                section=route.section,
                relation=route.relation,
            )
        )
    if saved.graph != proposed.graph:
        changes.append(ReceiptChange(code="graph_updated"))
    dropped = tuple(
        sorted(saved_routes - proposed_routes, key=lambda r: (r.source, r.section, r.relation))
    )
    unfiled_sources: list[UnfiledSource] = []
    saved_specs = {section.id: section for section in saved.sections}
    proposed_specs = {section.id: section for section in proposed.sections}
    saved_homes = {
        route.source: route.section for route in saved.routes if route.relation == "home"
    }
    proposed_homes = {
        route.source: route.section for route in proposed.routes if route.relation == "home"
    }
    for route in dropped:
        if route.relation != "home" or route.source in proposed_homes:
            continue
        code = "section_deleted" if route.section not in proposed_specs else "route_removed"
        unfiled_sources.append(
            UnfiledSource(source=route.source, from_section=route.section, code=code)
        )
    for route in proposed.routes:
        if route.relation != "home":
            continue
        spec = proposed_specs.get(route.section)
        was = saved_specs.get(route.section)
        if (
            spec is not None
            and spec.hidden
            and (saved_homes.get(route.source) != route.section or was is None or not was.hidden)
        ):
            unfiled_sources.append(
                UnfiledSource(
                    source=route.source, from_section=route.section, code="section_hidden"
                )
            )
    return RoutingReceipt(
        changes=tuple(changes),
        dropped_routes=dropped,
        unfiled_sources=tuple(unfiled_sources),
    )


async def get_sections(
    session: AsyncSession, *, user_id: uuid.UUID, paper_id: uuid.UUID
) -> SectionsView:
    """The paper's full section configuration: style desks, custom sections, routes, graph."""
    state = await load_state(session, user_id=user_id, paper_id=paper_id)
    return _view(state, state.config)


async def save_sections(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    proposed: PaperSectionConfig,
) -> tuple[SectionsView, RoutingReceipt]:
    """Replace the paper's section configuration in one write and return its receipt."""
    state = await load_state(session, user_id=user_id, paper_id=paper_id)
    config = _normalize(state, proposed)
    receipt = _receipt(state.config, config)
    repo = PaperSectionRepository(session, user_id=user_id)
    await repo.replace(paper_id, _rows_for_config(state, config), style_keys=state.style_ids)
    links_by_alias = {link.alias: link for link in state.links}
    homes: dict[uuid.UUID, str | None] = {}
    desired_home: dict[uuid.UUID, str] = {}
    for route in config.routes:
        if route.relation == "home":
            link = links_by_alias[route.source]
            desired_home[link.source_id] = route.section
    for link in state.links:
        home = desired_home.get(link.source_id)
        if home != link.home:
            homes[link.source_id] = home
    if homes:
        await repo.set_homes(paper_id, homes)
    await repo.replace_routes(
        paper_id,
        [
            (links_by_alias[route.source].source_id, route.section, route.relation)
            for route in config.routes
            if route.relation in ("also", "never")
        ],
    )
    graph_json = config.graph.model_dump()
    await repo.set_graph(
        paper_id, graph_json if config.graph.groups or config.graph.relations else None
    )
    return _view(state, config), receipt


async def _forecast(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    state: SectionState,
    config: PaperSectionConfig,
    now: datetime,
    plugins_dir: Path | None,
) -> RoutingForecast:
    captured = await capture_section_materials(
        session,
        user_id=user_id,
        paper_id=paper_id,
        style=state.style,
        links=state.links,
        config=config,
        now=now,
        plugins_dir=plugins_dir,
    )
    return captured.forecast


async def preview_routing(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    proposed: PaperSectionConfig | None,
    now: datetime,
    plugins_dir: Path | None = None,
) -> RoutingPreview:
    """Dry-run a proposed configuration against the paper's real material; write nothing."""
    state = await load_state(session, user_id=user_id, paper_id=paper_id)
    config = state.config if proposed is None else _normalize(state, proposed)
    receipt = _receipt(state.config, config)
    proposed_forecast = await _forecast(
        session,
        user_id=user_id,
        paper_id=paper_id,
        state=state,
        config=config,
        now=now,
        plugins_dir=plugins_dir,
    )
    unfiled: tuple[Placement, ...] = ()
    if config != state.config and receipt.dropped_routes:
        saved_forecast = await _forecast(
            session,
            user_id=user_id,
            paper_id=paper_id,
            state=state,
            config=state.config,
            now=now,
            plugins_dir=plugins_dir,
        )
        placed_before = {
            placement.offer for section in saved_forecast.sections for placement in section.items
        }
        moved = tuple(
            placement for placement in proposed_forecast.unfiled if placement.offer in placed_before
        )
        unfiled = moved
    return RoutingPreview(
        forecast=proposed_forecast,
        receipt=receipt.model_copy(update={"unfiled": unfiled}),
    )


__all__ = [
    "ROOMS",
    "SectionsView",
    "get_sections",
    "preview_routing",
    "save_sections",
]
