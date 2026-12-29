"""S1a dropped-in plugin witness: manifest facts to composed section with zero curated edits."""

from __future__ import annotations

import asyncio
import importlib.util
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from app.curated.contracts.plugin_facts import validate_payload_facts
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionInput,
    SectionIntent,
)
from app.curated.facts import StoredVersion
from app.curated.facts.material_offers import offer_from_declared
from app.curated.flow.section_engine import compose_sections
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.plugins.builtin import BUILTIN_PLUGINS_DIR
from app.plugins.host import PluginHost
from tests.curated_picture_fixtures import drawn_picture

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "backend" / "tests" / "fixtures" / "plugins"
PLUGIN_DIR = FIXTURES / "festival_schedule_demo"
PICTURE_URL = (
    "https://owned-fixtures.thedailytea.invalid/section/festival_programme/quiet-poster-v1.png"
)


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
    target = tmp_path / "plugins" / "festival_schedule_demo"
    shutil.copytree(PLUGIN_DIR, target, ignore=shutil.ignore_patterns("__pycache__"))
    return PluginHost(BUILTIN_PLUGINS_DIR, target.parent)


def test_host_loads_the_dropped_in_plugin_with_closed_declarations(tmp_path: Path) -> None:
    host = _host(tmp_path)
    loaded, skipped = host.discover()
    found = next((one for one in loaded if one.manifest.id == "festival_schedule_demo"), None)
    assert found is not None, skipped
    assert found.manifest.facts_contract == "facts@1"
    assert set(found.manifest.facts_capabilities) == {
        "ordered_rows",
        "start_times",
        "picture",
        "prose",
    }
    assert found.manifest.sdk == ">=1.8,<2.0"
    assert not any(one.name == "festival_schedule_demo" for one in skipped)


def _ctx() -> SimpleNamespace:
    return SimpleNamespace(
        now=lambda: datetime(2027, 6, 1, 9, 0, tzinfo=UTC),
        state={},
        log=lambda *args, **kwargs: None,
    )


def _loaded(tmp_path: Path):
    host = _host(tmp_path)
    loaded, _ = host.discover()
    plugin = next(one for one in loaded if one.manifest.id == "festival_schedule_demo")
    return plugin, asyncio.run(plugin.module.fetch(_ctx(), {"festival": "harbour"}))


def _version(plugin, item):
    return StoredVersion(
        item_id=item["external_id"],
        version_id=f"{item['external_id']}-v1",
        source_id="source-1",
        plugin_id=plugin.manifest.id,
        type=item["type"],
        payload=item["payload"],
        title=item["title"],
        url=item["url"],
        published_at=item["published_at"],
        outlet="Harbour Festival",
        facts_contract=plugin.manifest.facts_contract,
        facts_capabilities=plugin.manifest.facts_capabilities,
        behaviours=frozenset(plugin.manifest.behaviours),
    )


def _measured():
    return drawn_picture(
        url=PICTURE_URL,
        kind="illustration",
        aspect="4:5",
        size=(1200, 1500),
        credit="Owned synthetic poster fixture",
        caption="Owned synthetic poster fixture, not a real event poster",
    )


def test_fetch_emits_payload_facts_and_valid_offers(tmp_path: Path) -> None:
    plugin, items = _loaded(tmp_path)
    assert len(items) == 2
    offers = []
    for item in items:
        assert item["type"] == "festival@1"
        assert "layout" not in item["payload"]["facts"]
        validate_payload_facts(
            item["payload"],
            declared_capabilities=plugin.manifest.facts_capabilities,
            declared_contract=plugin.manifest.facts_contract,
        )
        offers.append(
            offer_from_declared(
                _version(plugin, item),
                source_key="harbour",
                picture_facts=_measured().facts,
            )
        )
    by_capability = {offer.capabilities[0]: offer for offer in offers}
    rows = by_capability["ordered_rows"]
    assert [row.title for row in rows.facts.rows][:2] == ["Opening Recital", "Late Set"]
    events = by_capability["start_times"]
    assert [(event.venue, event.end) for event in events.facts.events] == [
        ("The Long Room", "2027-06-12T19:30:00+01:00"),
        ("The Quay Stage", "2027-06-12T21:00:00+01:00"),
    ]


def _compose(offer, pack: Path, *, allowed: tuple[str, ...], suffix: str):
    _manifest, contract, _preview = read_section_pack(pack)
    style = pack_style(pack)
    request = SectionInput(
        id="festival_schedule_demo",
        name="Harbour Festival",
        date="2027-06-12",
        intent=SectionIntent(emphasis="quiet"),
        mode="derived",
        seed=20270612,
        constraints=SectionConstraints(
            allowed_capabilities=allowed,
            required_capabilities=(allowed[0],),
        ),
        form_preference=("plate_hero",),
        sources=(offer.model_copy(update={"id": f"{offer.id}_{suffix}"}),),
    )
    return compose_sections(style, contract, request, frames=("a4", "phone"), page_id=pack.name)


def _texts(result) -> str:
    assert result.plan is not None
    return "\n".join(
        line.text + (f" {line.tail}" if line.tail else "")
        for page in result.plan.pages
        for primitive in page.primitives
        if primitive.type in ("text", "rows")
        for line in primitive.lines
    )


def test_plugin_offer_composes_ordered_rows_and_events_through_installed_pack(
    tmp_path: Path,
) -> None:
    plugin, items = _loaded(tmp_path)
    offers = {
        item["external_id"]: offer_from_declared(
            _version(plugin, item),
            source_key="harbour",
            picture_facts=_measured().facts,
        )
        for item in items
    }
    rows_offer = next(o for o in offers.values() if "ordered_rows" in o.capabilities)
    events_offer = next(o for o in offers.values() if o.capabilities[0] == "start_times")
    rows_results = _compose(
        rows_offer, PACKS / "festival_programme", allowed=("ordered_rows",), suffix="rows"
    )
    for result in rows_results.values():
        assert not result.refused, result.reasons
    rows_text = _texts(rows_results["a4"])
    assert "Opening Recital" in rows_text
    assert "40:00" in rows_text
    events_results = _compose(
        events_offer, PACKS / "festival_programme", allowed=("start_times",), suffix="events"
    )
    for result in events_results.values():
        assert not result.refused, result.reasons
    events_text = _texts(events_results["a4"])
    assert "The Long Room" in events_text
    assert "18:00" in events_text and "19:30" in events_text
    assert "The Quay Stage" in events_text


def test_data_only_pack_change_moves_the_plan_and_no_engine_names_the_plugin(
    tmp_path: Path,
) -> None:
    plugin, items = _loaded(tmp_path)
    offer = offer_from_declared(
        _version(plugin, items[0]),
        source_key="harbour",
        picture_facts=_measured().facts,
    )
    plans = []
    for pack_name in ("record_room", "night_out"):
        pack = PACKS / pack_name
        result = compose_sections(
            pack_style(pack),
            read_section_pack(pack)[1],
            SectionInput(
                id="festival_schedule_demo",
                name="Harbour",
                date="2027-06-12",
                seed=1,
                constraints=SectionConstraints(
                    allowed_capabilities=("ordered_rows",),
                    required_capabilities=("ordered_rows",),
                ),
                sources=(offer,),
            ),
            frames=("a4",),
            page_id=pack_name,
        )
        assert not result["a4"].refused, result["a4"].reasons
        assert result["a4"].plan is not None
        plans.append(result["a4"].plan.model_dump_json())
    assert plans[0] != plans[1]
    engine = ROOT / "backend" / "app" / "curated"
    for path in engine.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "festival_schedule_demo" not in text, path


def test_manifest_declarations_resolve_from_the_dropped_in_folder() -> None:
    from app.plugins.materials import manifest_declarations_for

    declared = manifest_declarations_for("festival_schedule_demo", [FIXTURES])
    assert declared.facts_contract == "facts@1"
    assert set(declared.facts_capabilities) == {
        "ordered_rows",
        "start_times",
        "picture",
        "prose",
    }
    assert declared.behaviours == frozenset()


def test_section_material_capture_uses_declared_facts_without_materials_json(
    tmp_path: Path,
) -> None:
    import uuid
    from typing import Any, cast

    from app.core.item_ref import ItemRef
    from app.curated.contracts.paper_sections import PaperSectionConfig, PaperSectionSpec
    from app.curated.contracts.procedural_section import SectionConstraints
    from app.repositories.edition_pool import PoolCandidate, PoolRead
    from app.repositories.paper_sections import PaperSourceLink
    from app.services.section_material_capture import capture_section_materials

    plugin, items = _loaded(tmp_path)
    item = next(one for one in items if one["external_id"] == "sessions")
    source_id = uuid.uuid4()
    now = datetime(2027, 6, 1, 9, 0, tzinfo=UTC)
    ref = ItemRef(uuid.uuid4(), uuid.uuid4(), None, now, now, "harbour", "festival")
    candidate = PoolCandidate(
        ref=ref,
        source_id=source_id,
        title=item["title"],
        url=item["url"],
        payload=dict(item["payload"]),
        content_hash=b"\x01" * 32,
        item_type="festival@1",
    )
    loaded = PoolRead(candidates=[candidate], refused=[], refused_counts={})
    link = PaperSourceLink(
        source_id=source_id,
        alias="harbour",
        home=None,
        priority=1,
        muted=False,
        plugin_id=plugin.manifest.id,
        name="Harbour Festival",
        stated_name=None,
        removed=False,
    )
    config = PaperSectionConfig(
        sections=(
            PaperSectionSpec(
                id="sessions",
                name="Sessions",
                position=100,
                constraints=SectionConstraints(allowed_capabilities=("ordered_rows",)),
            ),
        ),
        routes=(),
    )
    captured = asyncio.run(
        capture_section_materials(
            cast(Any, None),
            user_id=uuid.uuid4(),
            paper_id=uuid.uuid4(),
            style=pack_style(PACKS / "festival_programme"),
            links=(link,),
            config=config,
            now=now,
            plugins_dir=tmp_path / "plugins",
            loaded=loaded,
        )
    )
    assert len(captured.offers) == 1
    offer = captured.offers[0]
    assert offer.capabilities == ("ordered_rows", "prose", "picture")
    assert [row.title for row in offer.facts.rows] == ["Opening Recital", "Late Set"]
    assert offer.item_version_id == str(ref.item_version_id)
    assert captured.facts[offer.id].group_rows is False
    assert all(reason.code != "routing.material_undeclared" for reason in captured.forecast.reasons)
