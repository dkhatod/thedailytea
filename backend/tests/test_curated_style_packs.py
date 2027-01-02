"""The style/desk pack contract: one loader owner, deterministic digest, frozen upgrade proof."""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any, cast

import pytest

from app.curated.contracts import block_rows
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.pack import PackError
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.rules import (
    check_style_body_kinds,
    check_style_fonts,
    check_style_sections,
)
from app.curated.editor import PRESETS, Edition, edit
from app.curated.probes.fixture_inputs import fixture_facts
from app.curated.style_packs import PACKS, pack_style
from app.curated.styles import load_style
from app.services.curated_frozen import frozen_style
from tests.compose_pack_cache import compose_plans, stored_plans

ESSAYS = PACKS / "essays"


def _copy_pack(tmp_path: Path, name: str = "essays") -> Path:
    target = tmp_path / name
    shutil.copytree(ESSAYS, target)
    return target


def _pack_edition(preset: str, day: date) -> Edition:
    facts = fixture_facts()
    return Edition(
        edition_id=f"pack-fixture-{preset.lower()}-{day.isoformat()}",
        date=day,
        pool=list(facts.values()),
        reader_name="Pack test",
        facts_version="fixture-1",
        preset=PRESETS[preset],
        source_desks={},
    )


def test_the_installed_essays_pack_loads_through_the_house_validator() -> None:
    style = load_style("essays")
    assert style.name == "essays"
    assert style.version == "1.0.0"
    assert style.schema_version == SCHEMA_VERSION
    assert style.pack is not None
    assert (style.pack.id, style.pack.version, style.pack.schema_version) == (
        "essays",
        "1.0.0",
        SCHEMA_VERSION,
    )
    assert len(style.pack.digest) == 64
    row = style.desk_row("essays")
    assert row is not None and row.length_min_minutes == 10 and row.format == "briefing"
    assert style.labels["desk.how.essays"]
    check_style_fonts(style)
    check_style_body_kinds(style)
    check_style_sections(style)
    assert not block_rows.check(style)
    house = load_style()
    assert house.pack is None
    assert house.desk_row("essays") is None


def test_the_pack_digest_and_style_are_deterministic() -> None:
    first = load_style("essays")
    second = load_style("essays")
    fresh = pack_style(ESSAYS)
    assert first.pack is not None and second.pack is not None and fresh.pack is not None
    assert first.pack.digest == second.pack.digest == fresh.pack.digest
    assert frozen_style(fresh) == frozen_style(first)


def test_the_frozen_house_style_is_unchanged_and_a_pack_edition_carries_its_identity() -> None:
    house = load_style()
    frozen_house = frozen_style(house)
    assert frozen_house["style"] == {"name": house.name, "version": house.version}
    pack = load_style("essays")
    identity = cast(dict[str, Any], frozen_style(pack)["style"])
    assert identity["name"] == "essays"
    assert identity["version"] == "1.0.0"
    assert pack.pack is not None
    assert cast(dict[str, Any], identity["pack"])["id"] == "essays"
    assert cast(dict[str, Any], identity["pack"])["digest"] == pack.pack.digest


def test_an_upgraded_pack_leaves_an_old_frozen_edition_and_its_plan_unchanged(
    tmp_path: Path,
) -> None:
    facts = fixture_facts()
    edition = _pack_edition("Weekend", date(2026, 12, 1))
    first_style = load_style("essays")
    first_plan = edit(edition, cut_rule=first_style.body_cut, style=first_style)
    first = compose_plans(style=first_style, editorial=first_plan, facts=facts, frames=("a4",))
    old_bytes = json.dumps(stored_plans(first)["a4"], sort_keys=True).encode()
    old_frozen = json.dumps(frozen_style(first_style), sort_keys=True).encode()
    assert any(page.desk == "essays" for page in first.page_plans["a4"].pages)
    upgraded = _copy_pack(tmp_path, "essays_upgrade")
    manifest = json.loads((upgraded / "pack.json").read_text())
    manifest["version"] = "1.1.0"
    (upgraded / "pack.json").write_text(json.dumps(manifest, indent=2) + "\n")
    desks = json.loads((upgraded / "desks.json").read_text())
    desks["desks"][0]["length_min_minutes"] = 11
    (upgraded / "desks.json").write_text(json.dumps(desks, indent=2) + "\n")
    second_style = pack_style(upgraded)
    assert second_style.version == "1.1.0"
    second_row = second_style.desk_row("essays")
    assert second_row is not None and second_row.length_min_minutes == 11
    assert first_style.pack is not None and second_style.pack is not None
    assert second_style.pack.digest != first_style.pack.digest
    upgraded_identity = cast(dict[str, Any], frozen_style(second_style)["style"])
    assert cast(dict[str, Any], upgraded_identity["pack"])["digest"] == second_style.pack.digest
    assert json.dumps(frozen_style(second_style), sort_keys=True).encode() != old_frozen
    assert json.dumps(frozen_style(first_style), sort_keys=True).encode() == old_frozen
    assert json.dumps(stored_plans(first)["a4"], sort_keys=True).encode() == old_bytes
    PagePlan.model_validate(json.loads(old_bytes))


def test_pack_rows_change_paper_and_a_second_edition_uses_them_data_only() -> None:
    facts = fixture_facts()
    house = load_style()
    base_edition = _pack_edition("Weekend", date(2026, 12, 1))
    base_plan = edit(base_edition, cut_rule=house.body_cut, style=house)
    base = compose_plans(style=house, editorial=base_plan, facts=facts, frames=("a4",))
    pack = load_style("essays")
    first_edition = _pack_edition("Weekend", date(2026, 12, 1))
    first_plan = edit(first_edition, cut_rule=pack.body_cut, style=pack)
    first = compose_plans(style=pack, editorial=first_plan, facts=facts, frames=("a4",))
    assert not any(page.desk == "essays" for page in base.page_plans["a4"].pages)
    assert any(page.desk == "essays" for page in first.page_plans["a4"].pages)
    assert json.dumps(stored_plans(base)["a4"], sort_keys=True) != json.dumps(
        stored_plans(first)["a4"], sort_keys=True
    )
    second_edition = _pack_edition("Print", date(2026, 12, 2))
    second_plan = edit(second_edition, cut_rule=pack.body_cut, style=pack)
    second = compose_plans(style=pack, editorial=second_plan, facts=facts, frames=("a4",))
    assert any(page.desk == "essays" for page in second.page_plans["a4"].pages)


def _rewrite_json(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def test_invalid_pack_rows_refuse_with_code_message_and_fix(tmp_path: Path) -> None:
    duplicate = _copy_pack(tmp_path, "duplicate")
    _rewrite_json(
        duplicate / "desks.json",
        lambda document: document["desks"].append({**document["desks"][0], "id": "news"}),
    )
    with pytest.raises(PackError) as raised:
        pack_style(duplicate)
    assert raised.value.code == "row_restates_base"
    assert "unique id" in raised.value.fix

    schema = _copy_pack(tmp_path, "schema")
    _rewrite_json(schema / "pack.json", lambda document: document.update(schema_version="13"))
    with pytest.raises(PackError) as raised:
        pack_style(schema)
    assert raised.value.code == "schema_version_mismatch"
    assert SCHEMA_VERSION in raised.value.fix

    row = _copy_pack(tmp_path, "row")
    _rewrite_json(row / "pack.json", lambda document: document.update(rows=["tokens.json"]))
    with pytest.raises(PackError) as raised:
        pack_style(row)
    assert raised.value.code == "row_unknown"
    assert "desks.json" in raised.value.fix

    missing = _copy_pack(tmp_path, "missing")
    (missing / "pack.json").unlink()
    with pytest.raises(PackError) as raised:
        pack_style(missing)
    assert raised.value.code == "missing_manifest"
    assert "pack.json" in raised.value.fix

    missing_row = _copy_pack(tmp_path, "missing_row")
    (missing_row / "words.json").unlink()
    with pytest.raises(PackError) as raised:
        pack_style(missing_row)
    assert raised.value.code == "missing_row"
    assert "words.json" in raised.value.fix

    identity = _copy_pack(tmp_path, "identity")
    _rewrite_json(identity / "desks.json", lambda document: document.update(version="9"))
    with pytest.raises(PackError) as raised:
        pack_style(identity)
    assert raised.value.code == "manifest_owns_identity"
    assert "pack.json" in raised.value.fix

    look = _copy_pack(tmp_path, "look")
    _rewrite_json(
        look / "pack.json", lambda document: document.update(rows=[*document["rows"], "looks.json"])
    )
    (look / "looks.json").write_text(
        json.dumps({"schema_version": SCHEMA_VERSION, "looks": [{"look_id": "paper"}]}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(PackError) as raised:
        pack_style(look)
    assert raised.value.code == "row_restates_base"
    assert "looks.json" in raised.value.message
    assert "paper" in raised.value.message
    assert "unique look_id" in raised.value.fix


def test_style_checks_refuse_unknown_block_role_and_upcoming_listing_claim(tmp_path: Path) -> None:
    role = _copy_pack(tmp_path, "role")
    _rewrite_json(
        role / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "blocks.json"]),
    )
    (role / "blocks.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "blocks": {
                    "witness-row": {
                        "needs": ["title"],
                        "primitives": [
                            {"type": "text", "style": "no-such-role", "text": "{item.title}"}
                        ],
                    }
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    from app.curated.style_pack_checks import check_block_roles

    with pytest.raises(ValueError) as raised:
        check_block_roles(pack_style(role))
    message = str(raised.value)
    assert "witness-row" in message and "no-such-role" in message
    assert "type role" in message

    listing = _copy_pack(tmp_path, "listing")
    base = json.loads((PACKS.parent / "styles" / "magazine" / "desks.json").read_text())
    _rewrite_json(
        listing / "desks.json",
        lambda document: document.update(
            formats={"witness_listing": dict(base["formats"]["agenda"])}
        ),
    )

    def claim_upcoming(document: dict) -> None:
        row = document["desks"][0]
        row.pop("length_min_minutes", None)
        row["format"] = "witness_listing"
        row["claim"] = [{"path": "facts.kind", "op": "eq", "value": "upcoming"}]

    _rewrite_json(listing / "desks.json", claim_upcoming)
    from app.curated.style_pack_checks import check_listing_claims

    with pytest.raises(ValueError) as raised:
        check_listing_claims(pack_style(listing))
    assert "upcoming" in str(raised.value)
    assert "event" in str(raised.value)


def test_provided_base_desk_and_added_colliding_row_refuse(tmp_path: Path) -> None:
    provided = _copy_pack(tmp_path, "news_alias")
    _rewrite_json(
        provided / "pack.json",
        lambda document: document.update(id="news_alias", provides=["desk:news"]),
    )
    with pytest.raises(PackError) as raised:
        pack_style(provided)
    assert raised.value.code == "id_house_vocabulary"
    assert "desk id 'news'" in raised.value.message
    assert "desks.json:desks[1].id" in raised.value.message
    assert "unique" in raised.value.fix
    added = _copy_pack(tmp_path, "row_collision")
    _rewrite_json(added / "pack.json", lambda document: document.update(id="row_collision"))
    _rewrite_json(
        added / "desks.json",
        lambda document: document["desks"].append({**document["desks"][0], "id": "briefs"}),
    )
    with pytest.raises(PackError) as raised:
        pack_style(added)
    assert raised.value.code == "id_house_vocabulary"
    assert "desk id 'briefs'" in raised.value.message
    assert "desks.json:formats.briefing.list_form" in raised.value.message
    assert "unique" in raised.value.fix


def test_colliding_pack_and_desk_ids_refuse_with_base_vocabulary_role(tmp_path: Path) -> None:
    pack_id = _copy_pack(tmp_path, "briefs_collision")
    _rewrite_json(pack_id / "pack.json", lambda document: document.update(id="briefs"))
    with pytest.raises(PackError) as raised:
        pack_style(pack_id)
    assert raised.value.code == "id_house_vocabulary"
    assert "briefs" in raised.value.message
    assert "desks.json:formats.briefing.list_form" in raised.value.message
    assert "unique" in raised.value.fix
    desk_id = _copy_pack(tmp_path, "desk_collision")
    _rewrite_json(
        desk_id / "desks.json",
        lambda document: document["desks"][0].update(id="briefs"),
    )
    _rewrite_json(
        desk_id / "pack.json",
        lambda document: document.update(provides=["desk:briefs"]),
    )
    with pytest.raises(PackError) as raised:
        pack_style(desk_id)
    assert raised.value.code == "id_house_vocabulary"
    assert "desk id 'briefs'" in raised.value.message
    assert "desks.json:formats.briefing.list_form" in raised.value.message
    assert "unique" in raised.value.fix


LONGFORM = PACKS / "longform"


def test_the_second_installed_longform_pack_routes_its_desk_for_two_fixture_editions() -> None:
    house = load_style()
    longform = load_style("longform")
    assert longform.pack is not None
    assert (longform.pack.id, longform.pack.version, longform.pack.schema_version) == (
        "longform",
        "1.0.0",
        SCHEMA_VERSION,
    )
    row = longform.desk_row("longform")
    assert row is not None
    assert row.format == "feature"
    assert row.length_min_minutes == 20
    assert longform.labels["desk.how.longform"]
    assert house.desk_row("longform") is None
    facts = fixture_facts()
    house_plan = edit(
        _pack_edition("Weekend", date(2026, 12, 1)),
        cut_rule=house.body_cut,
        style=house,
    )
    base = compose_plans(style=house, editorial=house_plan, facts=facts, frames=("a4",))
    assert not any(page.desk == "longform" for page in base.page_plans["a4"].pages)
    first_plan = edit(
        _pack_edition("Weekend", date(2026, 12, 1)),
        cut_rule=longform.body_cut,
        style=longform,
    )
    first = compose_plans(style=longform, editorial=first_plan, facts=facts, frames=("a4",))
    assert any(page.desk == "longform" for page in first.page_plans["a4"].pages)
    second_plan = edit(
        _pack_edition("Print", date(2026, 12, 2)),
        cut_rule=longform.body_cut,
        style=longform,
    )
    second = compose_plans(style=longform, editorial=second_plan, facts=facts, frames=("a4",))
    assert any(page.desk == "longform" for page in second.page_plans["a4"].pages)
    assert json.dumps(stored_plans(first)["a4"], sort_keys=True) != json.dumps(
        stored_plans(base)["a4"], sort_keys=True
    )


def test_adding_and_upgrading_the_second_pack_leaves_old_frozen_editions_byte_identical(
    tmp_path: Path,
) -> None:
    facts = fixture_facts()

    def freeze(style, day: date) -> tuple[bytes, bytes, Any]:
        edition = _pack_edition("Weekend", day)
        plan = edit(edition, cut_rule=style.body_cut, style=style)
        plans = compose_plans(style=style, editorial=plan, facts=facts, frames=("a4",))
        frozen = json.dumps(frozen_style(style), sort_keys=True).encode()
        stored = json.dumps(stored_plans(plans), sort_keys=True).encode()
        return frozen, stored, plans

    house_frozen, house_plan, _house_plans = freeze(load_style(), date(2026, 12, 1))
    essays_frozen, essays_plan, _essays_plans = freeze(load_style("essays"), date(2026, 12, 1))
    assert b'"pack"' not in house_frozen
    assert b'"essays"' in essays_frozen
    longform_one = load_style("longform")
    longform_frozen, longform_plan, longform_plans = freeze(longform_one, date(2026, 12, 1))
    assert b'"longform"' in longform_frozen
    assert any(page.desk == "longform" for page in longform_plans.page_plans["a4"].pages)
    upgraded = tmp_path / "longform"
    shutil.copytree(LONGFORM, upgraded)
    manifest = json.loads((upgraded / "pack.json").read_text())
    manifest["version"] = "1.1.0"
    (upgraded / "pack.json").write_text(json.dumps(manifest, indent=2) + "\n")
    desks = json.loads((upgraded / "desks.json").read_text())
    desks["desks"][0]["length_min_minutes"] = 21
    (upgraded / "desks.json").write_text(json.dumps(desks, indent=2) + "\n")
    longform_two = pack_style(upgraded)
    assert longform_two.version == "1.1.0"
    assert longform_one.pack is not None and longform_two.pack is not None
    assert longform_two.pack.digest != longform_one.pack.digest
    row = longform_two.desk_row("longform")
    assert row is not None and row.length_min_minutes == 21
    assert freeze(load_style(), date(2026, 12, 1))[:2] == (
        house_frozen,
        house_plan,
    )
    assert freeze(load_style("essays"), date(2026, 12, 1))[:2] == (
        essays_frozen,
        essays_plan,
    )
    assert freeze(longform_one, date(2026, 12, 1))[:2] == (
        longform_frozen,
        longform_plan,
    )
    upgraded_frozen = json.dumps(frozen_style(longform_two), sort_keys=True).encode()
    assert upgraded_frozen != longform_frozen
    identity = cast(dict[str, Any], frozen_style(longform_two)["style"])
    assert identity["name"] == "longform"
    assert cast(dict[str, Any], identity["pack"])["digest"] == longform_two.pack.digest
    assert cast(dict[str, Any], identity["pack"])["version"] == "1.1.0"


EVENING = PACKS / "evening_paper"


def _copy_evening(tmp_path: Path, case: str) -> Path:
    target = tmp_path / case / "evening_paper"
    target.parent.mkdir(parents=True)
    shutil.copytree(EVENING, target)
    return target


def test_the_installed_evening_style_pack_overrides_palette_type_and_space_tokens() -> None:
    house = load_style()
    evening = load_style("evening_paper")
    assert evening.pack is not None
    assert (evening.pack.id, evening.pack.version, evening.pack.schema_version) == (
        "evening_paper",
        "1.1.0",
        SCHEMA_VERSION,
    )
    assert house.pack is None
    assert house.looks[0].paper == "#f7f4ec"
    assert house.types["body"].size_px == 18
    assert house.tokens.spacing_px == [6, 12, 24, 48]
    assert evening.looks[0].paper == "#efe6d2"
    assert evening.looks[0].stock == "#e3d4b4"
    assert evening.looks[0].accent == "#8a3a1d"
    assert evening.looks[0].ink == "#201912"
    assert evening.tokens.colours["ink"] == "#201912"
    assert evening.types["body"].size_px == 19
    assert evening.types["body"].line_px == 28
    assert evening.tokens.spacing_px == [6, 14, 26, 52]
    assert "evening-deck" in evening.types
    assert [frame.frame_id for frame in evening.frames] == ["a4", "phone", "tabloid"]
    check_style_fonts(evening)
    check_style_body_kinds(evening)
    check_style_sections(evening)
    assert not block_rows.check(evening)


def test_style_pack_token_overrides_refuse_invalid_conflicts_and_change_the_digest(
    tmp_path: Path,
) -> None:
    first = load_style("evening_paper")
    assert first.pack is not None
    old_frozen = json.dumps(frozen_style(first), sort_keys=True).encode()
    upgraded = _copy_evening(tmp_path, "upgrade")
    _rewrite_json(upgraded / "pack.json", lambda document: document.update(version="1.1.0"))
    _rewrite_json(
        upgraded / "tokens.json",
        lambda document: document["space"].update(scale_px=[6, 15, 28, 55]),
    )
    second = pack_style(upgraded)
    assert second.pack is not None
    assert second.version == "1.1.0"
    assert second.tokens.spacing_px == [6, 15, 28, 55]
    assert second.pack.digest != first.pack.digest
    identity = cast(dict[str, Any], frozen_style(second)["style"])
    assert cast(dict[str, Any], identity["pack"])["digest"] == second.pack.digest
    assert json.dumps(frozen_style(first), sort_keys=True).encode() == old_frozen

    unknown = _copy_evening(tmp_path, "unknown")
    _rewrite_json(
        unknown / "tokens.json",
        lambda document: document.update(colour={"teal": "#000000"}),
    )
    with pytest.raises(PackError) as raised:
        pack_style(unknown)
    assert raised.value.code == "token_override_unknown"
    assert "tokens.json" in raised.value.message
    assert "colour" in raised.value.fix

    bad_colour = _copy_evening(tmp_path, "bad_colour")
    _rewrite_json(
        bad_colour / "tokens.json",
        lambda document: document.update(colour={"ink": "red"}),
    )
    with pytest.raises(PackError) as raised:
        pack_style(bad_colour)
    assert raised.value.code == "token_override_shape"
    assert "#rrggbb" in raised.value.message
    assert raised.value.fix

    refused = _copy_evening(tmp_path, "refused")
    _rewrite_json(
        refused / "tokens.json",
        lambda document: document.update(rule={"hair": 0.1}),
    )
    with pytest.raises(PackError) as raised:
        pack_style(refused)
    assert raised.value.code == "token_override_refused"
    assert "colour, type and space" in raised.value.message
    assert raised.value.fix

    missing = _copy_evening(tmp_path, "missing_tokens")
    _rewrite_json(missing / "pack.json", lambda document: document.update(rows=["preview.json"]))
    with pytest.raises(PackError) as raised:
        pack_style(missing)
    assert raised.value.code == "style_tokens_missing"
    assert "tokens.json" in raised.value.fix

    capability = _copy_evening(tmp_path, "capability")
    _rewrite_json(
        capability / "pack.json",
        lambda document: document.update(provides=["desk:evening_paper"]),
    )
    with pytest.raises(PackError) as raised:
        pack_style(capability)
    assert raised.value.code == "capability_unknown"
    assert "style:evening_paper" in raised.value.fix

    restated = _copy_evening(tmp_path, "restated")
    shutil.copy(PACKS.parent / "styles" / "magazine" / "desks.json", restated / "desks.json")
    _rewrite_json(
        restated / "pack.json",
        lambda document: document.update(rows=["tokens.json", "desks.json"]),
    )
    with pytest.raises(PackError) as raised:
        pack_style(restated)
    assert raised.value.code == "row_restates_base"
    assert "formats" in raised.value.message


def test_adding_and_upgrading_evening_leaves_house_and_desk_editions_byte_identical(
    tmp_path: Path,
) -> None:
    facts = fixture_facts()

    def freeze(style, day: date) -> tuple[bytes, bytes, Any]:
        edition = _pack_edition("Weekend", day)
        plan = edit(edition, cut_rule=style.body_cut, style=style)
        plans = compose_plans(style=style, editorial=plan, facts=facts, frames=("a4",))
        frozen = json.dumps(frozen_style(style), sort_keys=True).encode()
        stored = json.dumps(stored_plans(plans), sort_keys=True).encode()
        return frozen, stored, plans

    house_frozen, house_plan, _house = freeze(load_style(), date(2026, 12, 1))
    essays_frozen, essays_plan, _essays = freeze(load_style("essays"), date(2026, 12, 1))
    longform_frozen, longform_plan, _longform = freeze(load_style("longform"), date(2026, 12, 1))
    evening_one = load_style("evening_paper")
    evening_frozen, evening_plan, _evening = freeze(evening_one, date(2026, 12, 1))
    assert evening_plan != house_plan
    upgraded = _copy_evening(tmp_path, "evening_upgrade")
    _rewrite_json(upgraded / "pack.json", lambda document: document.update(version="1.1.0"))
    _rewrite_json(
        upgraded / "tokens.json",
        lambda document: document["colour"].update(ink="#1d1712"),
    )
    evening_two = pack_style(upgraded)
    assert evening_one.pack is not None and evening_two.pack is not None
    assert evening_two.pack.digest != evening_one.pack.digest
    assert freeze(load_style(), date(2026, 12, 1))[:2] == (
        house_frozen,
        house_plan,
    )
    assert freeze(load_style("essays"), date(2026, 12, 1))[:2] == (
        essays_frozen,
        essays_plan,
    )
    assert freeze(load_style("longform"), date(2026, 12, 1))[:2] == (
        longform_frozen,
        longform_plan,
    )
    assert freeze(evening_one, date(2026, 12, 1))[:2] == (
        evening_frozen,
        evening_plan,
    )
    evening_new_frozen = json.dumps(frozen_style(evening_two), sort_keys=True).encode()
    assert evening_new_frozen != evening_frozen
    PagePlan.model_validate(json.loads(evening_plan)["a4"])
