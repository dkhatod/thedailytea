"""S2a dropped-in recipe witness: declared form/shape/procedure renders with zero core edits."""

from __future__ import annotations

import asyncio
import importlib.util
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from app.curated.contracts.facts import Length
from app.curated.contracts.form import FormEvidence, judge_form
from app.curated.contracts.form_memo import form_of
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionInput,
)
from app.curated.contracts.shapes import Makes, Quantity
from app.curated.facts import StoredVersion, adapters, build_facts
from app.curated.facts.material_offers import offer_from_declared, section_facts
from app.curated.flow.section_engine import compose_sections
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.plugins.builtin import BUILTIN_PLUGINS_DIR
from app.plugins.host import PluginHost
from tests.curated_picture_fixtures import drawn_picture

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "backend" / "tests" / "fixtures" / "plugins"
PLUGIN_DIR = FIXTURES / "recipe_procedure_demo"
PICTURE_URL = "https://owned-fixtures.thedailytea.invalid/facts/recipe_procedure_demo/loaf-v1.png"


def _ext():
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        spec = importlib.util.spec_from_file_location("ext", ROOT / "scripts" / "ext.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT / "scripts"))


def test_fixture_folder_passes_the_offline_plugin_check() -> None:
    findings = _ext().check_folder(PLUGIN_DIR, ROOT)
    assert findings == [], [f"{one.code}: {one.message}" for one in findings]


def _host(tmp_path: Path) -> PluginHost:
    target = tmp_path / "plugins" / "recipe_procedure_demo"
    shutil.copytree(PLUGIN_DIR, target, ignore=shutil.ignore_patterns("__pycache__"))
    return PluginHost(BUILTIN_PLUGINS_DIR, target.parent)


def _ctx() -> SimpleNamespace:
    return SimpleNamespace(
        now=lambda: datetime(2027, 6, 1, 9, 0, tzinfo=UTC),
        state={},
        log=lambda *args, **kwargs: None,
    )


def _loaded(tmp_path: Path):
    host = _host(tmp_path)
    loaded, skipped = host.discover()
    plugin = next((one for one in loaded if one.manifest.id == "recipe_procedure_demo"), None)
    assert plugin is not None, skipped
    items = asyncio.run(plugin.module.fetch(_ctx(), {"kitchen": "test"}))
    return plugin, items


def _version(plugin, item):
    return StoredVersion(
        item_id=item["external_id"],
        version_id=f"{item['external_id']}-v1",
        source_id="source-kitchen",
        plugin_id=plugin.manifest.id,
        type=item["type"],
        payload=item["payload"],
        title=item["title"],
        url=item["url"],
        published_at=item["published_at"],
        outlet="Test Kitchen",
        facts_contract=plugin.manifest.facts_contract,
        facts_capabilities=plugin.manifest.facts_capabilities,
        behaviours=frozenset(plugin.manifest.behaviours),
    )


def test_host_loads_the_declared_form_shape_procedure_capabilities(tmp_path: Path) -> None:
    plugin, _items = _loaded(tmp_path)
    manifest = plugin.manifest
    assert manifest.facts_contract == "facts@1"
    assert manifest.facts_capabilities == ("prose", "picture", "form", "shape", "procedure")
    assert manifest.behaviours == ()


def test_declared_facts_build_procedure_form_and_stated_prose(tmp_path: Path) -> None:
    plugin, items = _loaded(tmp_path)
    built = {item["external_id"]: build_facts(_version(plugin, item)) for item in items}
    loaf = built["loaf"]
    assert loaf.shape == "procedure"
    assert loaf.form == "article"
    assert form_of(loaf) == "article"
    assert [step.text for step in loaf.steps] == [
        "200 g flour mixed with 150 ml water.",
        "Fold the dough every hour.",
        "Bake the loaf covered, then uncovered.",
    ]
    assert loaf.steps[0].quantity == Quantity(value=200, unit="g")
    assert [one.text for one in loaf.ingredients] == ["200 g flour", "150 ml water", "1 tsp salt"]
    assert loaf.tools == ["loaf tin", "kitchen scale"]
    assert loaf.makes == Makes(value=1, unit="loaf")
    assert loaf.duration_s == 5400
    assert loaf.meta == ("Test Kitchen", "Autumn 2027")
    assert loaf.credits == ("Test Kitchen recipe card",)
    assert loaf.length == Length(value=3, unit="read", source="stated")
    assert loaf.deck == "One loaf, two days, no shortcuts."
    assert [block.text for block in loaf.body] == [
        "The starter is ready when it doubles within four hours.",
        "Bake in a covered tin for the first thirty minutes.",
    ]
    stock = built["stock"]
    assert stock.shape == "story"
    assert stock.length == Length(value=6, unit="read", source="stated")
    dumped = loaf.model_dump(mode="json")
    assert dumped["form"] == "article"
    assert dumped["meta"] == ["Test Kitchen", "Autumn 2027"]
    assert dumped["credits"] == ["Test Kitchen recipe card"]

    judged = judge_form(
        title="A deal",
        deck="Shop now",
        body=[],
        kind="article",
        declared_form="notice",
    )
    assert judged.form == "notice"
    assert judged.basis == "source"
    assert judged.evidence == (FormEvidence("declared_form", {"form": "notice"}),)


def test_offer_and_section_plan_render_declared_prose_and_capabilities(tmp_path: Path) -> None:
    plugin, items = _loaded(tmp_path)
    version = _version(plugin, items[0])
    facts = build_facts(version)
    measure = drawn_picture(
        url=PICTURE_URL,
        kind="illustration",
        aspect="4:5",
        size=(1200, 1500),
        credit="Test Kitchen",
        caption="Owned synthetic loaf illustration",
    )
    offer = offer_from_declared(version, source_key="kitchen", picture_facts=measure.facts)
    assert offer.capabilities == ("prose", "picture", "form", "shape", "procedure")
    assert offer.facts.title == "Sourdough at home"
    assert offer.facts.meta == ("Test Kitchen", "Autumn 2027")
    assert offer.facts.credits == ("Test Kitchen recipe card",)
    assert offer.facts.reading_minutes == 3
    projected = section_facts(facts)
    assert projected.meta == ("Test Kitchen", "Autumn 2027")
    assert projected.credits == ("Test Kitchen recipe card",)
    assert projected.reading_minutes == 3

    pack = PACKS / "night_out"
    _manifest, contract, _preview = read_section_pack(pack)
    result = compose_sections(
        pack_style(pack),
        contract,
        SectionInput(
            id="recipe_procedure_demo",
            name="Test Kitchen",
            date="2027-06-01",
            seed=20270601,
            mode="derived",
            constraints=SectionConstraints(
                allowed_capabilities=("prose",),
                required_capabilities=("prose",),
            ),
            sources=(offer.model_copy(update={"id": offer.id + "_section"}),),
        ),
        frames=("a4", "phone"),
        page_id=pack.name,
    )
    a4 = result["a4"]
    assert not a4.refused, a4.reasons
    assert a4.plan is not None
    text = " ".join(
        line.text
        for page in a4.plan.pages
        for primitive in page.primitives
        if primitive.type in ("text", "rows")
        for line in primitive.lines
    )
    flat = " ".join(text.split())
    assert "Sourdough at home" in flat
    assert "One loaf, two days, no shortcuts." in flat
    assert "The starter is ready when it doubles within four hours." in flat
    assert "Test Kitchen / 3 min read" in flat
    assert "Test Kitchen recipe card" in flat


def test_declared_procedure_routes_to_the_existing_form_route() -> None:
    from app.curated.contracts.style import Style
    from app.curated.editor.route import select_routes
    from app.curated.styles import load_style

    style: Style = load_style()
    version = StoredVersion(
        item_id="loaf",
        version_id="loaf-v1",
        source_id="source-kitchen",
        plugin_id="recipe_procedure_demo",
        type="article@1",
        payload={
            "facts": {
                "form": "article",
                "shape": "procedure",
                "prose": {
                    "title": "Sourdough at home",
                    "deck": "One loaf, two days, no shortcuts.",
                    "byline": "Test Kitchen",
                    "reading_minutes": 3,
                    "body": [
                        "The starter is ready when it doubles within four hours.",
                        "Bake in a covered tin for the first thirty minutes.",
                    ],
                },
                "procedure": {
                    "steps": [
                        "200 g flour mixed with 150 ml water.",
                        "Fold the dough every hour.",
                        "Bake the loaf covered, then uncovered.",
                    ],
                },
            }
        },
        title="Sourdough at home",
        url="https://example.invalid/kitchen/loaf",
        published_at=datetime(2027, 6, 1, 9, 0, tzinfo=UTC),
        outlet="Test Kitchen",
        facts_contract="facts@1",
        facts_capabilities=("prose", "form", "shape", "procedure"),
    )
    facts = build_facts(version)
    assert facts.shape == "procedure"
    decisions = select_routes(
        [facts],
        (),
        style=style,
        desk_ids={row.id for row in style.desks},
        desks={"practical"},
    )
    chosen = [one for one in decisions if one.route.route_id == "procedure.board"]
    assert chosen, "a declared procedure is a board's material"
    assert facts.item_id == "loaf"


def test_declared_procedure_draws_the_existing_form_page_plan() -> None:
    from app.curated.contracts.body_cut import HOUSE_RULE
    from app.curated.contracts.editorial import Preset
    from app.curated.editor.edition_plan import make_plan
    from app.curated.flow.composition import composed_shape
    from app.curated.styles import load_style
    from app.services.curated_compose import compose_plans
    from tests.curated_editor_fixtures import edition, with_a_stated_break
    from tests.curated_editor_fixtures import facts as fixture_facts

    style = load_style()

    def methods(number: int):
        version = StoredVersion(
            item_id=f"m{number}",
            version_id=f"m{number}@1",
            source_id=f"src-kitchen-{number}",
            plugin_id="recipe_procedure_demo",
            type="article@1",
            payload={
                "facts": {
                    "form": "article",
                    "shape": "procedure",
                    "prose": {
                        "title": f"A method {number}",
                        "meta": ["Test Kitchen"],
                        "deck": f"A distinctive method for ingredient {number}.",
                        "byline": "Test Kitchen",
                        "reading_minutes": 3,
                        "body": [f"Step one for method {number}.", "Step two follows."],
                        "credits": ["Test Kitchen recipe card"],
                    },
                    "procedure": {
                        "steps": ["Mix the ingredients.", "Bake until golden."],
                        "makes": {"value": 1, "unit": "loaf"},
                        "duration_s": 1800,
                    },
                    "picture": {
                        "url": PICTURE_URL,
                        "kind": "illustration",
                        "credit": "Test Kitchen",
                        "caption": "Owned synthetic loaf illustration",
                        "alt": "A scored loaf on a board",
                    },
                }
            },
            title=f"A method {number}",
            url=f"https://example.invalid/kitchen/m{number}",
            published_at=datetime(2027, 6, 1, 9, 0, tzinfo=UTC),
            outlet="Test Kitchen",
            facts_contract="facts@1",
            facts_capabilities=("prose", "picture", "form", "shape", "procedure"),
        )
        return build_facts(version)

    items = [methods(number) for number in range(3)]
    full = with_a_stated_break(fixture_facts("full", words=600))
    items[0] = items[0].model_copy(
        update={"body": list(full.body), "text_extent": "full", "length": full.length}
    )
    cut = edition(
        *items,
        source_desks={f"src-kitchen-{number}": "practical" for number in range(3)},
        preset=Preset(time="long", lean="read", articles="auto", medium="screen"),
        desk_rooms={"practical": "more"},
    )
    plan = make_plan(cut, cut_rule=HOUSE_RULE, style=style)
    assert any(route.route_id == "procedure.board" for route in plan.art.routes), (
        "the declared procedure fires the existing route"
    )
    by_id = {one.item_id: one for one in items}
    name, proof = composed_shape(plan, by_id, style, "a4")
    assert name == "procedure.board"
    assert proof.primitives
    plans = compose_plans(style=style, editorial=plan, facts=by_id, frames=("a4",))
    desk_pages = [page for page in plans.page_plans["a4"].pages if page.desk == "practical"]
    assert desk_pages, "the desk prints a page"
    text = " ".join(
        line.text
        for page in desk_pages
        for primitive in page.primitives
        if primitive.type in ("text", "rows")
        for line in primitive.lines
    )
    assert "A method 0" in " ".join(text.split())


def test_no_engine_file_names_the_witness_plugin() -> None:
    assert "recipe_procedure_demo" not in adapters.ADAPTERS
    engine = ROOT / "backend" / "app" / "curated"
    for path in engine.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "recipe_procedure_demo" not in text, path
