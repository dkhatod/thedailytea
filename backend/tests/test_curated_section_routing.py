"""Paper section routing: deterministic smart sorting, graph, and the shared section owner.

Red-first contract proofs for custom sections/subsections, plugin material capabilities,
Home/Also/Never source routes, priority/caps/recency, explainable reasons, graph relations,
and one shared SectionContract/SectionInput/SectionOffer model with the procedural engine.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from app.curated.contracts.form_route import FormPredicate
from app.curated.contracts.paper_sections import (
    PaperSectionConfig,
    PaperSectionSpec,
    ReceiptChange,
    SourceRoute,
)
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionFacts,
    SectionGraph,
    SectionGroup,
    SectionOffer,
    SectionRelation,
)
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.material_offers import offer_from_facts
from app.curated.flow.section_engine import compose_section, resolve_section
from app.curated.flow.section_result import Resolution, SectionResult
from app.curated.flow.section_routing import route_materials
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.plugins.materials import declaration_for, read_material_declaration

CATEGORIES = {
    "facts",
    "signal",
    "limit",
    "desk",
    "room",
    "layout",
    "editor",
    "critic",
    "art",
    "faces",
    "mood",
    "body",
    "accent",
    "material",
}


def offer(
    offer_id: str,
    source: str,
    capabilities: tuple[str, ...],
    *,
    published: str | None = None,
    kind: str = "article",
    title: str | None = None,
) -> SectionOffer:
    return SectionOffer(
        id=offer_id,
        kind=kind,
        capabilities=capabilities,
        priority=3,
        source_key=source,
        item_id=f"item-{offer_id}",
        published_at=published,
        facts=SectionFacts(title=title or offer_id, byline="A writer", body=("One paragraph.",)),
    )


def spec(
    section_id: str,
    *,
    allowed: tuple[str, ...] | None = None,
    required: tuple[str, ...] = (),
    priority: int = 0,
    cap: int | None = None,
    parent: str | None = None,
    position: int = 0,
    hidden: bool = False,
    fallback: bool = False,
    name: str | None = None,
) -> PaperSectionSpec:
    return PaperSectionSpec(
        id=section_id,
        name=name or section_id.title(),
        parent=parent,
        position=position,
        hidden=hidden,
        priority=priority,
        cap=cap,
        fallback=fallback,
        constraints=SectionConstraints(
            allowed_capabilities=allowed, required_capabilities=required
        ),
    )


def placement_of(forecast, offer_id: str):
    for section in forecast.sections:
        for placement in section.items:
            if placement.offer == offer_id:
                return section.section, placement
    for placement in forecast.unfiled:
        if placement.offer == offer_id:
            return None, placement
    raise AssertionError(f"{offer_id} was not placed or unfiled")


def codes(placement) -> list[str]:
    return [reason.code for reason in placement.reasons]


def assert_scalar_reasons(placement) -> None:
    assert placement.reasons
    for reason in placement.reasons:
        assert reason.kind in CATEGORIES
        assert reason.code.startswith("routing.")
        for value in reason.params.values():
            assert isinstance(value, (str, int, float, bool))


def test_home_override_wins_priority_cap_then_recency_orders_the_rest() -> None:
    sections = (
        spec("news", allowed=("body",), priority=1, cap=2, position=0),
        spec("features", allowed=("body",), priority=5, position=1),
        spec("reviews", allowed=("picture",), position=2),
    )
    offers = (
        offer("home-story", "s1", ("body",), published="2026-12-24T10:00:00Z"),
        offer("older", "s2", ("body",), published="2026-12-22T10:00:00Z"),
        offer("newer", "s3", ("body",), published="2026-12-23T10:00:00Z"),
        offer("picture-only", "s4", ("picture",)),
        offer("cap-overflow", "s5", ("body",), published="2026-12-25T10:00:00Z"),
        offer("nowhere", "s6", ("podcast",)),
    )
    routes = (
        SourceRoute(source="s1", section="news", relation="home"),
        SourceRoute(source="s2", section="news", relation="also"),
        SourceRoute(source="s5", section="news", relation="never"),
    )
    forecast = route_materials(sections=sections, routes=routes, offers=offers)
    assert placement_of(forecast, "home-story")[0] == "news"
    assert placement_of(forecast, "home-story")[1].position == 0
    assert placement_of(forecast, "newer")[0] == "features"
    assert placement_of(forecast, "newer")[1].position == 1
    assert placement_of(forecast, "older")[0] == "news"
    assert placement_of(forecast, "older")[1].position == 1
    assert placement_of(forecast, "cap-overflow")[0] == "features"
    assert placement_of(forecast, "picture-only")[0] == "reviews"
    section, unfiled = placement_of(forecast, "nowhere")
    assert section is None and unfiled.section is None
    assert "routing.capability_not_allowed" in codes(placement_of(forecast, "picture-only")[1])
    assert "routing.material" in codes(placement_of(forecast, "home-story")[1])
    assert "routing.assigned" in codes(placement_of(forecast, "home-story")[1])
    assert "routing.section_eligible" in codes(placement_of(forecast, "picture-only")[1])
    assert "routing.source_home" in codes(placement_of(forecast, "home-story")[1])
    assert "routing.source_also" in codes(placement_of(forecast, "older")[1])
    assert "routing.source_never" in codes(placement_of(forecast, "cap-overflow")[1])
    assert "routing.capability_not_allowed" in codes(unfiled)
    assert "routing.unfiled" in codes(unfiled)
    features_items = [
        p.offer for p in next(s for s in forecast.sections if s.section == "features").items
    ]
    assert features_items == ["cap-overflow", "newer"]
    features_section = next(s for s in forecast.sections if s.section == "features")
    assert any(reason.code == "routing.section_filled" for reason in features_section.reasons)
    assert any(
        reason.code == "routing.recency_ordered"
        for reason in placement_of(forecast, "newer")[1].reasons
    )
    for one in [*forecast.sections[0].items, *forecast.unfiled]:
        assert_scalar_reasons(one)


def test_never_excludes_and_hidden_or_parent_hidden_receives_nothing() -> None:
    sections = (
        spec("news", allowed=("body",), position=0),
        spec("culture", allowed=("body",), position=1),
        spec("books", allowed=("body",), parent="culture", priority=9, position=0),
        spec("shelf", allowed=("body",), position=2, hidden=True),
        spec("closed", allowed=("body",), position=3, hidden=True),
        spec("closed_child", allowed=("body",), parent="closed", position=0),
    )
    routes = (
        SourceRoute(source="s1", section="news", relation="never"),
        SourceRoute(source="s2", section="books", relation="home"),
        SourceRoute(source="s3", section="shelf", relation="home"),
        SourceRoute(source="s4", section="closed_child", relation="home"),
    )
    offers = (
        offer("s1-story", "s1", ("body",)),
        offer("s2-story", "s2", ("body",)),
        offer("s3-story", "s3", ("body",)),
        offer("s4-story", "s4", ("body",)),
    )
    forecast = route_materials(sections=sections, routes=routes, offers=offers)
    assert placement_of(forecast, "s2-story")[0] == "books"
    s1_section, s1_placement = placement_of(forecast, "s1-story")
    assert s1_section is not None and s1_section != "news"
    assert "routing.source_never" in codes(s1_placement)
    s3_section, s3_placement = placement_of(forecast, "s3-story")
    assert s3_section is not None and s3_section != "shelf"
    assert "routing.home_ineligible" in codes(s3_placement)
    assert "routing.section_hidden" in codes(s3_placement)
    s4_section, s4_placement = placement_of(forecast, "s4-story")
    assert s4_section is not None and s4_section not in ("closed", "closed_child")
    assert "routing.home_ineligible" in codes(s4_placement)
    assert "routing.parent_hidden" in codes(s4_placement)
    by_id = {section.section: section for section in forecast.sections}
    assert by_id["books"].parent == "culture"
    assert by_id["shelf"].hidden and not by_id["shelf"].items
    assert any(reason.code == "routing.section_hidden" for reason in by_id["closed"].reasons)


def test_parent_cap_counts_its_subsections_and_required_capability_filters() -> None:
    sections = (
        spec("culture", allowed=("body",), cap=1, position=0),
        spec("books", allowed=("body",), parent="culture", priority=8, position=0),
        spec("longform", allowed=("body",), required=("deck",), position=1),
    )
    offers = (
        offer("book-one", "s1", ("body",), published="2026-12-24T00:00:00Z"),
        offer("book-two", "s2", ("body",), published="2026-12-23T00:00:00Z"),
        offer("needs-deck", "s3", ("body",)),
        offer("has-deck", "s4", ("body", "deck")),
    )
    forecast = route_materials(sections=sections, routes=(), offers=offers)
    assert placement_of(forecast, "book-one")[0] == "books"
    section, placement = placement_of(forecast, "book-two")
    assert section is None
    assert any(
        reason.code == "routing.cap_full" and reason.params.get("section") == "culture"
        for reason in placement.reasons
    )
    section, placement = placement_of(forecast, "needs-deck")
    assert section is None
    assert "routing.capability_missing" in codes(placement)
    assert placement_of(forecast, "has-deck")[0] == "longform"


def test_graph_groups_and_relations_change_routing_from_data_alone() -> None:
    sections = (
        spec("news", allowed=("body",), priority=9, position=0),
        spec("culture", allowed=("body",), priority=1, position=1),
    )
    offers = (
        offer("a-story", "s1", ("body",), published="2026-12-24T00:00:00Z"),
        offer("b-story", "s2", ("body",), published="2026-12-23T00:00:00Z"),
        offer("c-story", "s3", ("body",), published="2026-12-22T00:00:00Z"),
    )
    routes = (SourceRoute(source="s3", section="culture", relation="home"),)
    plain = route_materials(sections=sections, routes=routes, offers=offers)
    assert placement_of(plain, "a-story")[0] == "news"
    assert placement_of(plain, "c-story")[0] == "culture"
    graph = SectionGraph(
        groups=(SectionGroup(id="pair", kind="article", members=("a-story", "c-story")),),
        relations=(SectionRelation(code="before", a="b-story", b="a-story"),),
    )
    routed = route_materials(sections=sections, routes=routes, offers=offers, graph=graph)
    assert placement_of(routed, "a-story")[0] == placement_of(routed, "c-story")[0] == "news"
    moved = placement_of(routed, "c-story")[1]
    assert any(reason.code == "routing.relation_moved" for reason in moved.reasons)
    assert any(reason.code == "routing.relation_satisfied" for reason in moved.reasons)
    ordered = placement_of(routed, "a-story")[1]
    assert any(reason.code == "routing.relation_ordered" for reason in ordered.reasons)
    lonely = route_materials(
        sections=sections,
        routes=routes,
        offers=offers,
        graph=SectionGraph(
            groups=(SectionGroup(id="lonely", kind="article", members=("a-story", "ghost")),)
        ),
    )
    unsatisfied = placement_of(lonely, "a-story")[1]
    relation_reason = next(
        reason for reason in unsatisfied.reasons if reason.code == "routing.relation_unsatisfied"
    )
    assert relation_reason.params["code"] == "cohesive_group"
    news_items = [p.offer for p in next(s for s in routed.sections if s.section == "news").items]
    assert news_items.index("b-story") < news_items.index("a-story")
    same = SectionGraph(
        relations=(SectionRelation(code="same_capability", a="a-story", b="b-story"),)
    )
    shared = route_materials(sections=sections, routes=routes, offers=offers, graph=same)
    assert any(
        reason.code == "routing.capability_shared"
        for reason in placement_of(shared, "a-story")[1].reasons
    )


def test_config_contract_refuses_two_level_subsection_and_contradictory_routes() -> None:
    with pytest.raises(ValueError, match="one level"):
        PaperSectionConfig(
            sections=(
                spec("culture", position=0),
                spec("books", parent="culture", position=0),
                spec("poetry", parent="books", position=0),
            )
        )
    with pytest.raises(ValueError, match="one home per source"):
        PaperSectionConfig(
            sections=(spec("news", position=0), spec("culture", position=1)),
            routes=(
                SourceRoute(source="s1", section="news", relation="home"),
                SourceRoute(source="s1", section="culture", relation="home"),
            ),
        )
    with pytest.raises(ValueError, match="both home and also/never"):
        PaperSectionConfig(
            sections=(spec("news", position=0),),
            routes=(
                SourceRoute(source="s1", section="news", relation="home"),
                SourceRoute(source="s1", section="news", relation="also"),
            ),
        )
    with pytest.raises(ValueError, match="unknown section"):
        PaperSectionConfig(
            sections=(spec("news", position=0),),
            routes=(SourceRoute(source="s1", section="ghost", relation="never"),),
        )
    with pytest.raises(ValueError, match="aware instant"):
        offer("bad-date", "s1", ("body",), published="2026-12-24T10:00:00")


def test_one_shared_contract_owner_feeds_the_procedural_composer() -> None:
    manifest, contract, preview = read_section_pack(PACKS / "record_room")
    style = pack_style(PACKS / "record_room")
    assert manifest.kind == "section"
    zine = offer(
        "zine-issue",
        "zine-press",
        ("body", "deck"),
        kind="zine_issue",
        published="2026-12-24T00:00:00Z",
    )
    sections = (spec("zine", allowed=("body",), required=("body",), position=0),)
    forecast = route_materials(sections=sections, routes=(), offers=(zine,))
    section, placement = placement_of(forecast, "zine-issue")
    assert section == "zine"
    graph = SectionGraph(
        groups=(SectionGroup(id="single", kind="zine_issue", members=("zine-issue",)),)
    )
    request = sections[0].to_section_input((zine,), graph=graph)
    assert request is not None
    resolved = resolve_section(contract, request)
    assert resolved.status == "ok"
    assert resolved.forms["zine-issue"] == "prose"
    result: SectionResult = compose_section(style, contract, request, "a4", page_id="routing")
    resolution = cast(Resolution, result.runs["resolution"])
    assert not result.refused and result.plan is not None
    assert resolution.forms["zine-issue"] == "prose"
    assert placement.section == "zine"
    assert preview.input.sources


def test_plugin_materials_json_added_and_removed_changes_offers_without_code(
    tmp_path: Path,
) -> None:
    plugin = tmp_path / "zine-press"
    plugin.mkdir()
    (plugin / "plugin.toml").write_text(
        "\n".join(
            [
                'id = "zine-press"',
                'name = "Zine press"',
                'version = "1.0.0"',
                'sdk = ">=1.0,<2.0"',
                'produces = ["zine_issue@1"]',
            ]
        ),
        encoding="utf-8",
    )
    (plugin / "materials.json").write_text(
        json.dumps({"schema": 1, "materials": {"zine_issue": ["body", "deck"]}}),
        encoding="utf-8",
    )
    declared = declaration_for("zine-press", [tmp_path])
    assert declared == {"zine_issue": ("body", "deck")}
    assert offer_from_facts is not None
    caps = declared.get("zine_issue")
    assert caps is not None
    assert caps == ("body", "deck")
    sections = (spec("zines", allowed=("body",), position=0),)
    added = route_materials(
        sections=sections,
        routes=(),
        offers=(offer("issue-1", "zine-press", caps),),
    )
    assert placement_of(added, "issue-1")[0] == "zines"
    (plugin / "materials.json").unlink()
    assert declaration_for("zine-press", [tmp_path]) == {}
    removed = route_materials(sections=sections, routes=(), offers=())
    assert removed.sections[0].items == ()
    assert not any(placement for placement in removed.unfiled)


def test_plugin_materials_loader_reports_fix_bearing_errors(tmp_path: Path) -> None:
    plugin = tmp_path / "broken"
    plugin.mkdir()
    (plugin / "materials.json").write_text(
        json.dumps({"schema": 1, "materials": {"zine_issue": []}}), encoding="utf-8"
    )
    with pytest.raises(Exception) as caught:
        read_material_declaration(plugin)
    assert "Fix:" in str(caught.value)
    (plugin / "materials.json").write_text(
        json.dumps({"schema": 1, "materials": {"Bad Kind": ["body"]}}), encoding="utf-8"
    )
    with pytest.raises(Exception, match="Fix:"):
        read_material_declaration(plugin)


def test_routing_and_contract_have_no_closed_provider_kind_branches() -> None:
    root = Path(__file__).resolve().parents[1] / "app" / "curated"
    for rel in (
        "contracts/paper_sections.py",
        "contracts/procedural_section.py",
        "flow/section_routing.py",
        "facts/material_offers.py",
    ):
        text = (root / rel).read_text(encoding="utf-8")
        for closed in ('"zine_issue"', '"zine-press"', '"release"'):
            assert closed not in text
    assert ReceiptChange(code="section_deleted", section="books").section == "books"


def test_style_acceptance_states_fallback_or_capability_any() -> None:
    fallback = route_materials(
        sections=(spec("rest", fallback=True),),
        routes=(),
        offers=(offer("story", "s1", ("body",)),),
    )
    assert "routing.fallback" in codes(placement_of(fallback, "story")[1])
    plain = route_materials(
        sections=(spec("news"),),
        routes=(),
        offers=(offer("story", "s1", ("body",)),),
    )
    assert "routing.capability_any" in codes(placement_of(plain, "story")[1])


def test_style_claim_predicates_state_matched_unmatched_and_facts_missing() -> None:
    sections = (spec("topical", allowed=("body",), position=0),)
    claims = {"topical": (FormPredicate(path="facts.kind", op="eq", value="article"),)}
    missing = route_materials(
        sections=sections,
        routes=(),
        offers=(offer("story", "s1", ("body",)),),
        style_claims=claims,
    )
    assert "routing.facts_missing" in codes(placement_of(missing, "story")[1])
    facts = build_facts(
        StoredVersion(
            item_id="i-routing",
            version_id="v-routing",
            source_id="s1",
            plugin_id="rss",
            type="article",
            payload={
                "title": "A story",
                "url": "https://example.test/a",
                "summary": "From the claim test.",
            },
            title="A story",
            url="https://example.test/a",
            outlet="Some Source",
        )
    )
    matched = route_materials(
        sections=sections,
        routes=(),
        offers=(offer("story", "s1", ("body",)),),
        style_claims=claims,
        facts={"story": facts},
    )
    assert placement_of(matched, "story")[0] == "topical"
    assert "routing.claim_matched" in codes(placement_of(matched, "story")[1])
    unmatched = route_materials(
        sections=sections,
        routes=(),
        offers=(offer("story", "s1", ("body",)),),
        style_claims={"topical": (FormPredicate(path="facts.kind", op="eq", value="podcast"),)},
        facts={"story": facts},
    )
    assert placement_of(unmatched, "story")[0] is None
    assert "routing.claim_unmatched" in codes(placement_of(unmatched, "story")[1])


def test_source_home_and_also_override_a_style_claim_but_never_and_hidden_still_gate() -> None:
    sections = (
        spec("news", allowed=("body",), priority=9, position=0),
        spec("practical", allowed=("body",), position=1),
        spec("closed", allowed=("body",), hidden=True, position=2),
    )
    claims = {"practical": (FormPredicate(path="facts.shape", op="eq", value="procedure"),)}
    offers = (
        offer("home-article", "home-src", ("body",)),
        offer("also-article", "also-src", ("body",)),
        offer("never-article", "never-src", ("body",)),
        offer("hidden-home-article", "hidden-src", ("body",)),
    )
    routes = (
        SourceRoute(source="home-src", section="practical", relation="home"),
        SourceRoute(source="also-src", section="practical", relation="also"),
        SourceRoute(source="never-src", section="practical", relation="never"),
        SourceRoute(source="hidden-src", section="closed", relation="home"),
    )
    forecast = route_materials(
        sections=sections,
        routes=routes,
        offers=offers,
        style_claims=claims,
    )
    home_section, home_placement = placement_of(forecast, "home-article")
    assert home_section == "practical"
    assert "routing.source_home" in codes(home_placement)
    also_section, also_placement = placement_of(forecast, "also-article")
    assert also_section == "practical"
    assert "routing.source_also" in codes(also_placement)
    never_section, never_placement = placement_of(forecast, "never-article")
    assert never_section != "practical"
    assert "routing.source_never" in codes(never_placement)
    hidden_section, hidden_placement = placement_of(forecast, "hidden-home-article")
    assert hidden_section != "closed"
    assert "routing.home_ineligible" in codes(hidden_placement)


def test_hidden_home_routes_to_open_fallback_before_a_style_claim_while_also_still_wins() -> None:
    sections = (
        spec("news", allowed=("body",), priority=9, position=0),
        spec("long_reads", allowed=("body",), hidden=True, position=1),
        spec("practical", allowed=("body",), position=2),
        spec("closed", allowed=("body",), hidden=True, position=3),
        spec("closed_child", allowed=("body",), parent="closed", position=0),
        spec("more", fallback=True, position=4),
    )
    claims = {"news": (FormPredicate(path="facts.kind", op="eq", value="article"),)}
    offers = (
        offer("hidden-home", "velvet", ("body",)),
        offer("hidden-home-also", "velvet-also", ("body",)),
        offer("hidden-child-home", "child", ("body",)),
    )
    routes = (
        SourceRoute(source="velvet", section="long_reads", relation="home"),
        SourceRoute(source="velvet-also", section="long_reads", relation="home"),
        SourceRoute(source="velvet-also", section="practical", relation="also"),
        SourceRoute(source="child", section="closed_child", relation="home"),
    )
    facts = build_facts(
        StoredVersion(
            item_id="i-velvet",
            version_id="v-velvet",
            source_id="velvet",
            plugin_id="rss",
            type="article",
            payload={
                "title": "Notes on catch-up conversations",
                "url": "https://example.test/velvet",
                "summary": "A style claim should not beat a hidden home.",
            },
            title="Notes on catch-up conversations",
            url="https://example.test/velvet",
            outlet="Velvet Noise",
        )
    )
    forecast = route_materials(
        sections=sections,
        routes=routes,
        offers=offers,
        style_claims=claims,
        facts={one.id: facts for one in offers},
    )
    hidden_section, hidden_placement = placement_of(forecast, "hidden-home")
    assert hidden_section == "more"
    assert "routing.home_hidden_fallback" in codes(hidden_placement)
    assert "routing.section_hidden" in codes(hidden_placement)
    assert "routing.home_ineligible" in codes(hidden_placement)
    assert "routing.fallback" in codes(hidden_placement)
    also_section, also_placement = placement_of(forecast, "hidden-home-also")
    assert also_section == "practical"
    assert "routing.source_also" in codes(also_placement)
    child_section, child_placement = placement_of(forecast, "hidden-child-home")
    assert child_section == "more"
    assert "routing.home_hidden_fallback" in codes(child_placement)
    assert "routing.parent_hidden" in codes(child_placement)
    assert "routing.home_ineligible" in codes(child_placement)
    assert_scalar_reasons(hidden_placement)


def test_receipt_states_section_updated_route_removed_graph_updated_and_section_hidden() -> None:
    from app.services.paper_sections import _receipt

    saved = PaperSectionConfig(
        sections=(spec("news", position=0),),
        routes=(
            SourceRoute(source="s1", section="news", relation="also"),
            SourceRoute(source="s2", section="news", relation="home"),
        ),
    )
    proposed = PaperSectionConfig(
        sections=(spec("news", name="Renamed", hidden=True, position=0),),
        routes=(SourceRoute(source="s2", section="news", relation="home"),),
        graph=SectionGraph(
            groups=(SectionGroup(id="pair", kind="article", members=("a-story", "b-story")),)
        ),
    )
    receipt = _receipt(saved, proposed)
    change_codes = {change.code for change in receipt.changes}
    assert "section_updated" in change_codes
    assert "route_removed" in change_codes
    assert "graph_updated" in change_codes
    unfiled_codes = {row.code for row in receipt.unfiled_sources}
    assert "section_hidden" in unfiled_codes


def test_receipt_home_move_is_not_unfiled_while_removal_delete_and_hide_are() -> None:
    from app.services.paper_sections import _receipt

    saved = PaperSectionConfig(
        sections=(spec("news", position=0), spec("culture", position=1)),
        routes=(
            SourceRoute(source="s1", section="news", relation="home"),
            SourceRoute(source="s2", section="news", relation="home"),
            SourceRoute(source="s3", section="culture", relation="home"),
            SourceRoute(source="s4", section="news", relation="home"),
        ),
    )
    proposed = PaperSectionConfig(
        sections=(spec("news", hidden=True, position=0), spec("zines", position=2)),
        routes=(
            SourceRoute(source="s1", section="zines", relation="home"),
            SourceRoute(source="s4", section="news", relation="home"),
        ),
    )
    receipt = _receipt(saved, proposed)
    assert receipt.dropped_routes == (
        SourceRoute(source="s1", section="news", relation="home"),
        SourceRoute(source="s2", section="news", relation="home"),
        SourceRoute(source="s3", section="culture", relation="home"),
    )
    by_source = {row.source: row for row in receipt.unfiled_sources}
    assert "s1" not in by_source
    assert by_source["s2"].code == "route_removed"
    assert by_source["s2"].from_section == "news"
    assert by_source["s3"].code == "section_deleted"
    assert by_source["s3"].from_section == "culture"
    assert by_source["s4"].code == "section_hidden"
    assert by_source["s4"].from_section == "news"
