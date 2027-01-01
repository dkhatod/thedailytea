"""B1 pack frame closure: data-only style role/frame rows, plan frame box, frozen wire guard."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from app.curated.contracts.page_plan import PagePlan
from app.curated.editor import PRESETS, Edition, edit
from app.curated.probes.fixture_inputs import fixture_facts
from app.curated.styles import load_style
from app.services import reader_plan
from tests.compose_pack_cache import compose_plans

ROOT = Path(__file__).resolve().parents[2]
LEAD = ROOT / "backend/tests/curated_fixture/lead-frozen.json"
READER_FIXTURE = ROOT / "backend/tests/curated_fixture/lead-frozen-reader.json"


def _edition(preset: str, day: date) -> Edition:
    facts = fixture_facts()
    return Edition(
        edition_id=f"frame-closure-{preset.lower()}-{day.isoformat()}",
        date=day,
        pool=list(facts.values()),
        reader_name="Frame closure test",
        facts_version="fixture-1",
        preset=PRESETS[preset],
        source_desks={},
    )


def test_a_style_pack_adds_a_type_role_and_frame_row_data_only() -> None:
    """The second style pack proves additive type roles and frame rows are data."""
    house = load_style()
    evening = load_style("evening_paper")
    assert "evening-deck" not in house.types
    assert "evening-deck" in evening.types
    assert {frame.frame_id for frame in house.frames} == {"a4", "phone"}
    evening_frames = {frame.frame_id: frame for frame in evening.frames}
    assert "tabloid" in evening_frames
    assert (evening_frames["tabloid"].width_px, evening_frames["tabloid"].height_px) == (1000, 1414)
    facts = fixture_facts()
    plan = edit(_edition("Weekend", date(2026, 12, 1)), cut_rule=evening.body_cut, style=evening)
    plans = compose_plans(
        style=evening, editorial=plan, facts=facts, frames=("a4", "phone", "tabloid")
    )
    for frame_id in ("a4", "phone", "tabloid"):
        page_plan = plans.page_plans[frame_id]
        frame = evening_frames[frame_id]
        assert page_plan.style_id == "evening_paper"
        assert page_plan.frame_box is not None
        assert (page_plan.frame_box.width_px, page_plan.frame_box.height_px) == (
            frame.width_px,
            frame.height_px,
        )
        projected = reader_plan.reader_plan(json.loads(page_plan.model_dump_json()))
        assert projected["style_id"] == "evening_paper"
        assert projected["frame_box"] == {
            "width_px": frame.width_px,
            "height_px": frame.height_px,
        }
        wires = reader_plan.wire_artifacts(json.loads(page_plan.model_dump_json()))
        assert 0 in wires and len(wires) == len(page_plan.pages) + 1


def test_the_reader_projection_carries_the_optional_frame_box_and_style_id() -> None:
    assert "frame_box" in reader_plan.READER_PLAN_FIELDS
    assert "style_id" in reader_plan.READER_PLAN_FIELDS
    assert {"frame_box", "style_id"} <= set(PagePlan.model_fields)


def test_a_frozen_plan_keeps_its_projection_gzip_bytes_and_etags() -> None:
    """The old stored plan validates unchanged and projects to the same bytes and ETags."""
    stored = json.loads(LEAD.read_text())
    assert "frame_box" not in stored and "style_id" not in stored
    parsed = PagePlan.model_validate(stored)
    assert parsed.frame_box is None and parsed.style_id is None
    projected = reader_plan.reader_plan(stored)
    committed = json.loads(READER_FIXTURE.read_text())
    assert projected == committed["full"]
    assert "frame_box" not in projected and "style_id" not in projected
    wires = reader_plan.wire_artifacts(stored)
    expected = {
        0: '"a33ba5c177863279f0add319a3184871022ff5d4d6d7fc7d00728eeb42b4653c"',
        1: '"3f15065fd54495aa9cbdcc4ae6c967bd90f3166b4d534fb28fa41cb41cdd7c88"',
        2: '"9063ac19af4fc09f499015e7f8e7a8a20d872067c1a134321a90ebbdc83b3cf5"',
        3: '"d59b35df4e0273a57f7749532b59b20e21b76b9b4bf5cd507ff8293d1ed81ece"',
    }
    assert {page_n: artifact.etag for page_n, artifact in wires.items()} == expected
    assert hashlib.sha256(reader_plan.wire_body(stored, None)).hexdigest() == (
        "0d074fd811f16e8d656749f8666df583556a514ff4a63c70f52cd98c30835284"
    )


def test_unknown_type_role_frame_and_slot_refuse_with_fix_text(tmp_path: Path) -> None:
    from app.curated.style_packs import PACKS, pack_style

    evening = PACKS / "evening_paper"
    role_pack = tmp_path / "role_pack" / "evening_paper"
    role_pack.parent.mkdir(parents=True)
    import shutil

    shutil.copytree(evening, role_pack)
    manifest = json.loads((role_pack / "pack.json").read_text())
    manifest["rows"] = [*manifest["rows"], "blocks.json"]
    (role_pack / "pack.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (role_pack / "blocks.json").write_text(
        json.dumps(
            {
                "schema_version": "16",
                "blocks": {
                    "evening-witness-row": {
                        "needs": ["title"],
                        "primitives": [
                            {"type": "text", "style": "no-such-role", "text": "{item.title}"}
                        ],
                    }
                },
            },
            indent=2,
        )
        + "\n"
    )
    from app.curated.style_pack_checks import check_block_roles

    with pytest.raises(ValueError) as raised:
        check_block_roles(pack_style(role_pack))
    assert "no-such-role" in str(raised.value)
    assert "evening-deck" in str(raised.value), "refusal lists the pack's declared roles"
    assert "allowed" in str(raised.value)
    assert "Fix:" in str(raised.value)


def _role_witness_pack(tmp_path: Path) -> Path:
    import shutil

    from app.curated.style_packs import PACKS

    pack = tmp_path / "evening_paper"
    shutil.copytree(PACKS / "evening_paper", pack)
    manifest = json.loads((pack / "pack.json").read_text())
    manifest["rows"] = [*manifest["rows"], "desks.json", "blocks.json", "words.json"]
    (pack / "pack.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (pack / "blocks.json").write_text(
        json.dumps(
            {
                "schema_version": "16",
                "blocks": {
                    "evening-brief-row": {
                        "needs": ["title"],
                        "primitives": [
                            {
                                "type": "stack",
                                "children": [
                                    {
                                        "type": "text",
                                        "style": "evening-deck",
                                        "text": "{item.title}",
                                    }
                                ],
                            }
                        ],
                    }
                },
            },
            indent=2,
        )
        + "\n"
    )
    (pack / "desks.json").write_text(
        json.dumps(
            {
                "schema_version": "16",
                "formats": {
                    "evening_brief": {
                        "row_block": "evening-brief-row",
                        "detail_key": "desk.detail.evening",
                        "costs_minutes": False,
                        "rows_across": 1,
                        "printed_minutes": False,
                        "body_shape": "rows",
                        "module_block": "second-module",
                        "module_block_narrow": "second-module-narrow",
                        "group_count": False,
                        "prints_all": False,
                        "list_form": "rows",
                    }
                },
                "desks": [
                    {
                        "id": "evening_desk",
                        "name": "Evening Desk",
                        "format": "evening_brief",
                        "position": 19,
                        "claim": [{"path": "facts.outlet", "op": "eq", "value": "Outpost"}],
                        "length_min_minutes": 10,
                        "templates": [],
                        "arrangements": [],
                        "form_routes": [],
                        "page_cap": 1,
                        "hidden": False,
                        "priority": 10,
                        "mute_when_quiet": True,
                    }
                ],
            },
            indent=2,
        )
        + "\n"
    )
    (pack / "words.json").write_text(
        json.dumps(
            {
                "schema_version": "16",
                "labels": {
                    "desk.detail.evening": "{n} reads in the evening desk",
                    "desk.detail.evening.one": "{n} read in the evening desk",
                    "desk.how.evening_desk": "Evening desk rows set in the evening deck role.",
                },
            },
            indent=2,
        )
        + "\n"
    )
    return pack


def test_a_data_only_pack_block_using_the_new_type_role_renders_in_the_plan(
    tmp_path: Path,
) -> None:
    from app.curated.style_pack_checks import style_issues
    from app.curated.style_packs import pack_style

    pack = _role_witness_pack(tmp_path)
    style = pack_style(pack)
    assert style_issues(style) == []
    assert style.desk_row("evening_desk") is not None
    assert style.types["evening-deck"].size_px == 15
    plan = edit(_edition("Weekend", date(2026, 12, 1)), cut_rule=style.body_cut, style=style)
    plans = compose_plans(
        style=style, editorial=plan, facts=fixture_facts(), frames=("a4", "phone", "tabloid")
    )
    desks = {page.desk for page in plans.page_plans["a4"].pages if page.desk}
    assert "evening_desk" in desks
    texts = [
        primitive
        for page in plans.page_plans["a4"].pages
        if page.desk == "evening_desk"
        for primitive in page.primitives
        if primitive.type == "text"
    ]
    assert texts, "the data-only desk printed text"
    assert any(
        primitive.cut == "newsreader-400i-opsz16" and primitive.size_px == 15 for primitive in texts
    ), "the new type role's cut and size reached the plan"
    for frame_id in ("a4", "phone", "tabloid"):
        assert plans.page_plans[frame_id].style_id == "evening_paper"


def test_unknown_frame_slot_and_grid_refuse_with_fix_text(tmp_path: Path) -> None:
    import copy
    import shutil

    from pydantic import ValidationError

    from app.curated.contracts.presentation import Presentation
    from app.curated.contracts.style import Style
    from app.curated.style_packs import PACKS, pack_style
    from app.curated.styles import style_document

    box = {"x_px": 0, "y_px": 0, "w_px": 1, "h_px": 1}
    with pytest.raises(ValidationError) as raised:
        Presentation.model_validate(
            {
                "schema_version": "16",
                "slots": ["masthead"],
                "sheets": {"witness": {"frames": {"a4": {"slots": {"sketch": box}}}}},
            }
        )
    message = str(raised.value)
    assert "unknown slot" in message and "sketch" in message and "Fix:" in message
    assert "masthead" in message

    document = copy.deepcopy(style_document())
    document["presentation"]["sheets"] = {
        "witness": {"frames": {"no_such_frame": {"slots": {"masthead": box}}}}
    }
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(document)
    message = str(raised.value)
    assert "unknown frame" in message and "no_such_frame" in message and "Fix:" in message
    assert "a4" in message and "phone" in message

    grid_pack = tmp_path / "grid_pack" / "evening_paper"
    grid_pack.parent.mkdir(parents=True)
    shutil.copytree(PACKS / "evening_paper", grid_pack)
    tokens = json.loads((grid_pack / "tokens.json").read_text())
    tokens.pop("grid")
    (grid_pack / "tokens.json").write_text(json.dumps(tokens, indent=2) + "\n")
    with pytest.raises(Exception) as raised:
        pack_style(grid_pack)
    message = str(raised.value)
    assert "tabloid" in message and "Fix:" in message
    assert "grid.tabloid" in message
