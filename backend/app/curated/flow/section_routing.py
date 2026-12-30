"""Deterministic material routing for a paper's sections (smart sorting rung 1).

Given the paper's sections, source routes and material offers, assign each material to one
section or to Unfiled. The ladder is fixed: material capabilities and hidden state gate a
section, an explicit source Home/Also wins over a style claim (the stated desk the edition
respects), Never excludes, then priority and caps, then recency. Every decision emits
structured {kind, code, params} reasons with scalar params. A deleted or hidden section never
receives material.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import FormPredicate, passes_predicate, resolve_fact
from app.curated.contracts.paper_sections import (
    PaperSectionSpec,
    Placement,
    RoutingForecast,
    SectionForecast,
    SourceRoute,
)
from app.curated.contracts.procedural_section import (
    SectionGraph,
    SectionOffer,
    SectionRelation,
)


def _reason(code: str, /, **params: str | int | float | bool) -> Reason:
    return Reason(kind="desk", code=code, params=params)


def _published(value: str | None) -> datetime | None:
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None and parsed.utcoffset() is not None else None


def _recency_key(offer: SectionOffer) -> tuple[int, float, str]:
    published = _published(offer.published_at)
    return (
        0 if published is not None else 1,
        -published.timestamp() if published is not None else 0.0,
        offer.id,
    )


def _ordered_tree(sections: Sequence[PaperSectionSpec]) -> list[PaperSectionSpec]:
    top = sorted((s for s in sections if s.parent is None), key=lambda s: (s.position, s.id))
    children: dict[str, list[PaperSectionSpec]] = {}
    for section in sections:
        if section.parent is not None:
            children.setdefault(section.parent, []).append(section)
    ordered: list[PaperSectionSpec] = []
    for section in top:
        ordered.append(section)
        ordered.extend(sorted(children.get(section.id, ()), key=lambda s: (s.position, s.id)))
    return ordered


def _capability_gate(
    spec: PaperSectionSpec, offer: SectionOffer
) -> tuple[bool, str, tuple[Reason, ...]]:
    constraints = spec.constraints
    allowed = constraints.allowed_capabilities
    matched = [cap for cap in offer.capabilities if allowed is None or cap in allowed]
    if allowed is not None and not matched:
        return (
            False,
            "",
            (
                _reason(
                    "routing.capability_not_allowed",
                    section=spec.id,
                    source=offer.id,
                    capability=offer.capabilities[0],
                ),
            ),
        )
    missing = [cap for cap in constraints.required_capabilities if cap not in offer.capabilities]
    if missing:
        return (
            False,
            "",
            (
                _reason(
                    "routing.capability_missing",
                    section=spec.id,
                    source=offer.id,
                    capability=missing[0],
                ),
            ),
        )
    if allowed is None and not constraints.required_capabilities:
        return True, "", ()
    chosen = matched[0] if matched else offer.capabilities[0]
    return (
        True,
        chosen,
        (
            _reason(
                "routing.capability_accepted", section=spec.id, source=offer.id, capability=chosen
            ),
        ),
    )


def _claim_gate(
    spec: PaperSectionSpec,
    offer: SectionOffer,
    claims: tuple[FormPredicate, ...],
    facts: ItemFacts | None,
) -> tuple[bool, tuple[Reason, ...]]:
    if not claims:
        return True, ()
    if facts is None:
        return False, (_reason("routing.facts_missing", section=spec.id, source=offer.id),)
    for predicate in claims:
        if passes_predicate(predicate, resolve_fact(predicate.path, [facts], ())):
            return True, (
                _reason(
                    "routing.claim_matched", section=spec.id, source=offer.id, path=predicate.path
                ),
            )
    return False, (
        _reason("routing.claim_unmatched", section=spec.id, source=offer.id, kind=offer.kind),
    )


def _route_relation(
    routes: Mapping[tuple[str, str], str], source: str, section: str
) -> tuple[int, bool, Reason | None]:
    relation = routes.get((source, section))
    if relation == "never":
        return 9, False, _reason("routing.source_never", source=source, section=section)
    if relation == "home":
        return 0, True, _reason("routing.source_home", source=source, section=section)
    if relation == "also":
        return 1, True, _reason("routing.source_also", source=source, section=section)
    return 2, True, None


def _style_accept(spec: PaperSectionSpec, offer: SectionOffer) -> tuple[bool, Reason]:
    if spec.fallback:
        return True, _reason("routing.fallback", section=spec.id, source=offer.id)
    return True, _reason("routing.capability_any", section=spec.id, source=offer.id)


class _Router:
    def __init__(
        self,
        sections: Sequence[PaperSectionSpec],
        routes: Sequence[SourceRoute],
        offers: Sequence[SectionOffer],
        style_claims: Mapping[str, tuple[FormPredicate, ...]],
        facts: Mapping[str, ItemFacts],
        graph: SectionGraph | None,
    ) -> None:
        self.sections = _ordered_tree(sections)
        self.specs = {spec.id: spec for spec in self.sections}
        self.children: dict[str, list[PaperSectionSpec]] = {}
        for spec in self.sections:
            if spec.parent is not None:
                self.children.setdefault(spec.parent, []).append(spec)
        self.routes = {(route.source, route.section): route.relation for route in routes}
        self.offers = tuple(offers)
        self.offer_by_id = {offer.id: offer for offer in offers}
        self.style_claims = style_claims
        self.facts = facts
        self.graph = graph
        self.order_index = {spec.id: index for index, spec in enumerate(self.sections)}
        self.counts: dict[str, int] = {spec.id: 0 for spec in self.sections}
        self.assigned: dict[str, list[str]] = {spec.id: [] for spec in self.sections}
        self.placed_section: dict[str, str | None] = {}
        self.ladder: dict[str, list[Reason]] = {offer.id: [] for offer in offers}

    def _hidden(self, spec: PaperSectionSpec) -> Reason | None:
        if spec.hidden:
            return _reason("routing.section_hidden", section=spec.id)
        if spec.parent is not None:
            parent = self.specs.get(spec.parent)
            if parent is not None and parent.hidden:
                return _reason("routing.parent_hidden", section=spec.id, parent=parent.id)
        return None

    def _gate(self, spec: PaperSectionSpec, offer: SectionOffer) -> tuple[bool, list[Reason]]:
        reasons: list[Reason] = []
        hidden = self._hidden(spec)
        if hidden is not None:
            return False, [
                hidden,
                *_self_relation_reason(self.routes, offer, spec.id, reject_only=True),
            ]
        relation = _route_relation(self.routes, offer.source, spec.id)
        ok, _chosen, cap_reasons = _capability_gate(spec, offer)
        reasons.extend(cap_reasons)
        if not ok:
            reasons.extend(_self_relation_reason(self.routes, offer, spec.id, reject_only=True))
            return False, reasons
        if not relation[1]:
            if relation[2] is not None:
                reasons.append(relation[2])
            return False, reasons
        if relation[0] <= 1:
            reasons.append(
                relation[2]
                if relation[2] is not None
                else _reason("routing.section_eligible", section=spec.id, source=offer.source)
            )
            return True, reasons
        claims = self.style_claims.get(spec.id, ())
        if claims:
            claim_ok, claim_reasons = _claim_gate(spec, offer, claims, self.facts.get(offer.id))
            reasons.extend(claim_reasons)
            if not claim_ok:
                return False, reasons
        hardened = spec.constraints.allowed_capabilities is not None or bool(
            spec.constraints.required_capabilities
        )
        if not hardened and not claims:
            _ok, reason = _style_accept(spec, offer)
            reasons.append(reason)
        reasons.append(_reason("routing.section_eligible", section=spec.id, source=offer.source))
        return True, reasons

    def _hidden_home(self, offer: SectionOffer) -> PaperSectionSpec | None:
        """The source's stored Home section when that section is hidden from routing."""
        for (source, section), relation in self.routes.items():
            if source != offer.source or relation != "home":
                continue
            spec = self.specs.get(section)
            if spec is not None and self._hidden(spec) is not None:
                return spec
            return None
        return None

    def _bump(self, section_id: str, delta: int) -> None:
        self.counts[section_id] += delta
        spec = self.specs.get(section_id)
        if spec is not None and spec.parent is not None:
            self.counts[spec.parent] += delta

    def _capacity(self, spec: PaperSectionSpec) -> Reason | None:
        if spec.cap is not None and self.counts[spec.id] >= spec.cap:
            return _reason("routing.cap_full", section=spec.id, cap=spec.cap)
        if spec.parent is not None:
            parent = self.specs.get(spec.parent)
            if (
                parent is not None
                and parent.cap is not None
                and self.counts[parent.id] >= parent.cap
            ):
                return _reason(
                    "routing.cap_full", section=parent.id, cap=parent.cap, subsection=spec.id
                )
        return None

    def _fill(self, offer: SectionOffer) -> None:
        candidates: list[
            tuple[tuple[int, int, int, int, str], PaperSectionSpec, int, list[Reason]]
        ] = []
        rejected_reasons: list[Reason] = []
        for spec in self.sections:
            ok, reasons = self._gate(spec, offer)
            if not ok:
                rejected_reasons.extend(reasons)
                continue
            relation_rank = _route_relation(self.routes, offer.source, spec.id)[0]
            key = (
                relation_rank,
                -spec.priority,
                self.order_index[spec.id],
                1 if spec.parent is not None else 0,
                spec.id,
            )
            candidates.append((key, spec, relation_rank, reasons))
        candidates.sort(key=lambda row: row[0])
        hidden_home = self._hidden_home(offer)
        hidden_fallback: Reason | None = None
        if hidden_home is not None:
            explicit = [row for row in candidates if row[2] <= 1]
            fallback = [row for row in candidates if row[1].fallback]
            if explicit:
                candidates = explicit
            elif fallback:
                candidates = fallback[:1]
                hidden_fallback = _reason(
                    "routing.home_hidden_fallback",
                    source=offer.source,
                    section=hidden_home.id,
                    fallback=fallback[0][1].id,
                )
        ladder: list[Reason] = [
            _reason(
                "routing.material",
                offer=offer.id,
                source=offer.source,
                kind=offer.kind,
                capabilities=len(offer.capabilities),
            )
        ]
        ladder.extend(rejected_reasons)
        if hidden_fallback is not None:
            ladder.append(hidden_fallback)
        while candidates:
            key, spec, _rank, reasons = candidates.pop(0)
            cap_reason = self._capacity(spec)
            if cap_reason is not None:
                ladder.append(cap_reason)
                continue
            ladder.extend(reasons)
            self.assigned[spec.id].append(offer.id)
            self._bump(spec.id, 1)
            self.placed_section[offer.id] = spec.id
            ladder.append(
                _reason(
                    "routing.assigned",
                    section=spec.id,
                    source=offer.source,
                    priority=spec.priority,
                    position=spec.position,
                )
            )
            self.ladder[offer.id] = ladder
            return
        self.placed_section[offer.id] = None
        ladder.append(_reason("routing.unfiled", offer=offer.id, source=offer.source))
        self.ladder[offer.id] = ladder

    def _resolve_ref(self, ref: str) -> list[SectionOffer]:
        if ref in self.offer_by_id:
            return [self.offer_by_id[ref]]
        if self.graph is not None:
            for group in self.graph.groups:
                if group.id == ref:
                    return [self.offer_by_id[m] for m in group.members if m in self.offer_by_id]
        return [offer for offer in self.offers if offer.source == ref]

    def _eligible_for(self, offer: SectionOffer, section_id: str) -> bool:
        spec = self.specs.get(section_id)
        if spec is None:
            return False
        ok, _reasons = self._gate(spec, offer)
        if not ok:
            return False
        return _route_relation(self.routes, offer.source, section_id)[1]

    def _capacity_for(self, section_id: str, moving: int = 0) -> bool:
        spec = self.specs.get(section_id)
        if spec is None:
            return False
        if spec.cap is not None and self.counts[section_id] + moving > spec.cap:
            return False
        if spec.parent is not None:
            parent = self.specs.get(spec.parent)
            if (
                parent is not None
                and parent.cap is not None
                and self.counts[parent.id] + moving > parent.cap
            ):
                return False
        return True

    def _move(self, offer: SectionOffer, target: str, code: str, a: str, b: str) -> bool:
        current = self.placed_section.get(offer.id)
        if current == target:
            return True
        if not self._eligible_for(offer, target) or not self._capacity_for(target):
            return False
        if current is not None:
            self.assigned[current].remove(offer.id)
            self._bump(current, -1)
        self.assigned[target].append(offer.id)
        self._bump(target, 1)
        self.placed_section[offer.id] = target
        self.ladder[offer.id].append(
            _reason("routing.relation_moved", offer=offer.id, section=target, code=code, a=a, b=b)
        )
        return True

    def _apply_graph(self) -> None:
        if self.graph is None:
            return
        pair_relations: list[tuple[str, str, str]] = []
        for group in self.graph.groups:
            members = [m for m in group.members if m in self.offer_by_id]
            if len(members) < 2:
                if any(m not in self.offer_by_id for m in group.members):
                    for offer in self.offers:
                        if offer.id in members:
                            self.ladder[offer.id].append(
                                _reason(
                                    "routing.relation_unsatisfied",
                                    code="cohesive_group",
                                    a=group.id,
                                    b=offer.id,
                                )
                            )
                continue
            first = members[0]
            for other in members[1:]:
                pair_relations.append(
                    ("together" if group.atomic else "cohesive_group", first, other)
                )
                if not self._colocate(
                    group.id, first, other, "together" if group.atomic else "cohesive_group"
                ):
                    pass
        for relation in self.graph.relations:
            if relation.code == "protected":
                continue
            if relation.code == "cohesive_group":
                members = self._resolve_ref(relation.a)
                if len(members) < 2:
                    self._unsatisfied(relation, relation.a, relation.b or relation.a)
                    continue
                for other in members[1:]:
                    pair_relations.append(("cohesive_group", members[0].id, other.id))
                    self._colocate(relation.a, members[0].id, other.id, "cohesive_group")
                continue
            left = self._resolve_ref(relation.a)
            right = self._resolve_ref(relation.b)
            if not left or not right:
                self._unsatisfied(relation, relation.a, relation.b)
                continue
            for one in left:
                for two in right:
                    if one.id == two.id:
                        self._unsatisfied(relation, one.id, two.id)
                        continue
                    pair_relations.append((relation.code, one.id, two.id))
                    if relation.code in ("atomic", "together", "cohesive_group"):
                        self._colocate(relation.a, one.id, two.id, relation.code)
                    elif relation.code == "same_capability":
                        shared = tuple(cap for cap in one.capabilities if cap in two.capabilities)
                        if shared:
                            for offer_id in (one.id, two.id):
                                self.ladder[offer_id].append(
                                    _reason(
                                        "routing.capability_shared",
                                        a=one.id,
                                        b=two.id,
                                        capability=shared[0],
                                    )
                                )
                        else:
                            self._unsatisfied(relation, one.id, two.id)
        self._pair_relations = pair_relations

    def _unsatisfied(self, relation: SectionRelation, a: str, b: str) -> None:
        self._unsatisfied_pair(relation.code, a, b)

    def _unsatisfied_pair(self, code: str, a: str, b: str) -> None:
        for offer_id in (a, b):
            if offer_id in self.ladder:
                self.ladder[offer_id].append(
                    _reason("routing.relation_unsatisfied", code=code, a=a, b=b)
                )

    def _colocate(self, ref: str, anchor: str, other: str, code: str) -> bool:
        first = self.offer_by_id.get(anchor)
        second = self.offer_by_id.get(other)
        if first is None or second is None:
            return False
        target = self.placed_section.get(first.id)
        if target is None:
            target = self.placed_section.get(second.id)
        if target is None:
            return False
        moved = True
        for offer in (first, second):
            if self.placed_section.get(offer.id) != target and not self._move(
                offer, target, code, ref, other if offer.id == first.id else anchor
            ):
                moved = False
        if not moved:
            self._unsatisfied_pair(code, anchor, other)
        else:
            for offer in (first, second):
                self.ladder[offer.id].append(
                    _reason(
                        "routing.relation_satisfied", code=code, a=ref, b=offer.id, section=target
                    )
                )
        return moved

    def _ordered_items(self, section_id: str) -> list[str]:
        ids = list(self.assigned[section_id])
        relations = getattr(self, "_pair_relations", [])
        for code, a, b in relations:
            if a not in ids or b not in ids:
                continue
            if code in ("before", "subordinate", "atomic", "together"):
                ids.remove(b)
                position = ids.index(a)
                if code in ("atomic", "together"):
                    position += 1
                else:
                    position += 1
                ids.insert(position, b)
                for offer_id in (a, b):
                    self.ladder[offer_id].append(
                        _reason(
                            "routing.relation_ordered",
                            section=section_id,
                            offer=offer_id,
                            code=code,
                            a=a,
                            b=b,
                        )
                    )
            elif code == "cohesive_group":
                ids.remove(b)
                ids.insert(ids.index(a) + 1, b)
                for offer_id in (a, b):
                    self.ladder[offer_id].append(
                        _reason(
                            "routing.relation_ordered",
                            section=section_id,
                            offer=offer_id,
                            code=code,
                            a=a,
                            b=b,
                        )
                    )
        return ids

    def run(self) -> RoutingForecast:
        for offer in sorted(self.offers, key=_recency_key):
            self._fill(offer)
        self._apply_graph()
        sections: list[SectionForecast] = []
        for spec in self.sections:
            hidden = self._hidden(spec)
            ids = [] if hidden is not None else self._ordered_items(spec.id)
            has_relations = any(
                a in ids and b in ids for _code, a, b in getattr(self, "_pair_relations", [])
            )
            if not has_relations:
                ids = [
                    offer.id
                    for offer in sorted((self.offer_by_id[oid] for oid in ids), key=_recency_key)
                ]
            placements: list[Placement] = []
            for position, offer_id in enumerate(ids):
                offer = self.offer_by_id[offer_id]
                reasons = list(self.ladder.get(offer_id, []))
                published = offer.published_at or "unstated"
                reasons.append(
                    _reason(
                        "routing.recency_ordered",
                        section=spec.id,
                        offer=offer_id,
                        position=position,
                        published_at=published,
                    )
                )
                placements.append(
                    Placement(
                        offer=offer.id,
                        item_id=offer.item_id,
                        source=offer.source,
                        title=offer.facts.title,
                        kind=offer.kind,
                        capabilities=offer.capabilities,
                        published_at=offer.published_at,
                        section=spec.id,
                        position=position,
                        reasons=tuple(reasons),
                    )
                )
            section_reasons: list[Reason] = []
            if hidden is not None:
                section_reasons.append(hidden)
            else:
                section_reasons.append(
                    _reason(
                        "routing.section_filled",
                        section=spec.id,
                        filled=len(placements),
                        cap=spec.cap if spec.cap is not None else 0,
                        hidden=False,
                    )
                )
            sections.append(
                SectionForecast(
                    section=spec.id,
                    name=spec.name,
                    parent=spec.parent,
                    position=spec.position,
                    hidden=spec.hidden,
                    cap=spec.cap,
                    items=tuple(placements),
                    reasons=tuple(section_reasons),
                )
            )
        unfiled: list[Placement] = []
        for offer in sorted(self.offers, key=_recency_key):
            if self.placed_section.get(offer.id) is not None:
                continue
            unfiled.append(
                Placement(
                    offer=offer.id,
                    item_id=offer.item_id,
                    source=offer.source,
                    title=offer.facts.title,
                    kind=offer.kind,
                    capabilities=offer.capabilities,
                    published_at=offer.published_at,
                    section=None,
                    position=None,
                    reasons=tuple(self.ladder.get(offer.id, [])),
                )
            )
        return RoutingForecast(sections=tuple(sections), unfiled=tuple(unfiled))


def _self_relation_reason(
    routes: Mapping[tuple[str, str], str], offer: SectionOffer, section: str, *, reject_only: bool
) -> list[Reason]:
    relation = routes.get((offer.source, section))
    if reject_only and relation == "home":
        return [_reason("routing.home_ineligible", source=offer.source, section=section)]
    return []


def route_materials(
    *,
    sections: Sequence[PaperSectionSpec],
    routes: Sequence[SourceRoute],
    offers: Sequence[SectionOffer],
    style_claims: Mapping[str, tuple[FormPredicate, ...]] | None = None,
    facts: Mapping[str, ItemFacts] | None = None,
    graph: SectionGraph | None = None,
) -> RoutingForecast:
    """Route these offers into these sections deterministically, with every reason stated."""
    router = _Router(
        sections,
        routes,
        offers,
        style_claims or {},
        facts or {},
        graph,
    )
    return router.run()


__all__ = ["route_materials"]
