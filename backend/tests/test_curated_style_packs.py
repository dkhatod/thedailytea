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
from app.services.curated_compose import compose_plans, stored_plans
from app.services.curated_frozen import frozen_style

ESSAYS = PACKS / "essays"


def _copy_pack(tmp_path: Path, name: str = "essays") -> Path:
    target = tmp_path / name
    shutil.copytree(ESSAYS, target)
    return target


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
    edition = Edition(
        edition_id="pack-upgrade",
        date=date(2026, 12, 1),
        pool=list(facts.values()),
        reader_name="Pack test",
        facts_version="fixture-1",
        preset=PRESETS["Weekend"],
        source_desks={},
    )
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

    def _edition(name: str, preset: str, day: date) -> Edition:
        return Edition(
            edition_id=name,
            date=day,
            pool=list(facts.values()),
            reader_name="Pack test",
            facts_version="fixture-1",
            preset=PRESETS[preset],
            source_desks={},
        )

    house = load_style()
    base_edition = _edition("base-paper", "Weekend", date(2026, 12, 1))
    base_plan = edit(base_edition, cut_rule=house.body_cut, style=house)
    base = compose_plans(style=house, editorial=base_plan, facts=facts, frames=("a4",))
    pack = load_style("essays")
    first_edition = _edition("pack-paper-one", "Weekend", date(2026, 12, 1))
    first_plan = edit(first_edition, cut_rule=pack.body_cut, style=pack)
    first = compose_plans(style=pack, editorial=first_plan, facts=facts, frames=("a4",))
    assert not any(page.desk == "essays" for page in base.page_plans["a4"].pages)
    assert any(page.desk == "essays" for page in first.page_plans["a4"].pages)
    assert json.dumps(stored_plans(base)["a4"], sort_keys=True) != json.dumps(
        stored_plans(first)["a4"], sort_keys=True
    )
    second_edition = _edition("pack-paper-two", "Print", date(2026, 12, 2))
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
