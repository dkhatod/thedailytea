"""A pack format's declared row and module blocks are honored on composed pages."""

from __future__ import annotations

import json
import shutil
import sys
from datetime import date
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.facts import has_still  # noqa: E402
from app.curated.editor import PRESETS, Edition, edit  # noqa: E402
from app.curated.flow.book import cuts_for  # noqa: E402
from app.curated.flow.compose_page import PageFiller  # noqa: E402
from app.curated.flow.deskflow import _composer  # noqa: E402
from app.curated.flow.page_templates import CLOSE_TIGHT, Spine, Template, by_name  # noqa: E402
from app.curated.flow.section_types import Built  # noqa: E402
from app.curated.probes.fixture_inputs import fixture_facts  # noqa: E402
from app.curated.style_packs import pack_style  # noqa: E402
from app.curated.styles import load_style  # noqa: E402
from app.services.curated_compose import compose_plans, stored_plans  # noqa: E402

INDEX_PACK = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "index_desk"


def _template(name: str) -> Template:
    found = by_name(name)
    assert found is not None
    return found


def _clone(tmp_path: Path, name: str) -> Path:
    target = tmp_path / name / "index_desk"
    shutil.copytree(INDEX_PACK, target)
    return target


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def _composed(style):
    facts = fixture_facts()
    edition = Edition(
        edition_id="index-row-block",
        date=date(2026, 12, 1),
        pool=list(facts.values()),
        reader_name="Probe",
        facts_version="fixture-1",
        preset=PRESETS["Weekend"],
        source_desks={},
    )
    editorial = edit(edition, cut_rule=style.body_cut, style=style)
    return stored_plans(
        compose_plans(style=style, editorial=editorial, facts=facts, frames=("a4", "phone"))
    )


def _desk_texts(stored, desk_id: str) -> list[dict]:
    return [
        one
        for frame in stored.values()
        for page in frame["pages"]
        if page.get("desk") == desk_id
        for one in page["primitives"]
        if one.get("type") == "text" and one.get("item_id")
    ]


def _desk_roles(stored, desk_id: str) -> list[str]:
    return [one["role"] for one in _desk_texts(stored, desk_id)]


def test_pack_row_block_is_honored_on_the_composed_desk_and_preview_fits() -> None:
    findings, style = compose_ext_core.check_pack(INDEX_PACK, root=REPO)
    assert findings == []
    assert style is not None
    stored = _composed(style)
    roles = _desk_roles(stored, "index_desk")
    assert roles
    assert "title" in roles
    assert "body" not in roles
    result = compose_ext.preview(INDEX_PACK)
    for frame in ("a4", "phone"):
        row = result["frames"][frame]
        assert row["desks"]["index_desk"]
        assert all(
            one["slack_px"] >= 0
            and one["foot_px"] >= 0
            and one["air_px"] >= 0
            and one["hole_px"] >= 0
            for one in row["pack_pages"]
        )


def test_changing_the_declared_row_block_style_changes_the_composed_page(tmp_path: Path) -> None:
    pack = _clone(tmp_path, "index_desk_changed")
    _rewrite(
        pack / "blocks.json",
        lambda document: document["blocks"]["index-row"]["primitives"][0]["children"][0][
            "children"
        ][1].update(style="row-title"),
    )
    changed = pack_style(pack)
    changed_stored = _composed(changed)
    original_stored = _composed(pack_style(INDEX_PACK))
    assert changed_stored != original_stored
    changed_sizes = {one["size_px"] for one in _desk_texts(changed_stored, "index_desk")}
    original_sizes = {one["size_px"] for one in _desk_texts(original_stored, "index_desk")}
    assert changed.types["row-title"].size_px in changed_sizes
    assert changed.types["feature-title"].size_px in original_sizes
    assert changed_sizes != original_sizes


def test_changing_the_declared_module_block_style_changes_the_composed_page(
    tmp_path: Path,
) -> None:
    pack = _clone(tmp_path, "index_desk_module_changed")
    _rewrite(
        pack / "blocks.json",
        lambda document: document["blocks"]["index-lead"]["primitives"][0]["children"][1].update(
            style="deck"
        ),
    )
    changed = pack_style(pack)
    changed_stored = _composed(changed)
    original_stored = _composed(pack_style(INDEX_PACK))
    assert changed_stored != original_stored
    changed_sizes = {one["size_px"] for one in _desk_texts(changed_stored, "index_desk")}
    original_sizes = {one["size_px"] for one in _desk_texts(original_stored, "index_desk")}
    assert changed.types["deck"].size_px in changed_sizes
    assert changed.types["cover-title"].size_px in original_sizes


def test_module_blocks_resolve_by_frame_floor() -> None:
    style = pack_style(INDEX_PACK)
    facts = fixture_facts()
    ids = [one for one, item in facts.items() if has_still(item)][:3]
    ids += [one for one, item in facts.items() if not has_still(item)][:8]
    cuts = cuts_for(style)
    desk = style.desk_row("index_desk")
    assert desk is not None
    spec = style.formats[desk.format]
    wide = next(one for one in style.frames if one.frame_id == "a4")
    narrow = next(one for one in style.frames if one.frame_id == "phone")
    module = PageFiller(
        style=style,
        cuts=cuts,
        facts=facts,
        ids=tuple(ids),
        template=_template("second_still"),
        content_px=wide.content_px,
        column_px=wide.columns_px[0],
        gutter_px=wide.gutter_px,
        desk_id=desk.id,
        line_px=wide.line_px,
        band_gap_px=style.tokens.spacing_px[1],
        format=spec,
    )
    assert module.resolve_zone(module.template.opening[0].zones[0]).block == "index-lead"
    page = module.next(wide.height_px - wide.margin_top_px - wide.margin_bottom_px)
    assert page is not None
    assert {part.size_px for part in page.parts if part.type == "text"} & {
        style.types["cover-title"].size_px
    }
    narrow_filler = PageFiller(
        style=style,
        cuts=cuts,
        facts=facts,
        ids=tuple(ids),
        template=_template("crowned_cast"),
        content_px=narrow.content_px,
        column_px=narrow.columns_px[0],
        gutter_px=narrow.gutter_px,
        desk_id=desk.id,
        line_px=narrow.line_px,
        band_gap_px=style.tokens.spacing_px[1],
        format=spec,
    )
    crown = _template("crowned_cast").opening[0]
    assert isinstance(crown, Spine)
    assert narrow_filler.resolve_zone(crown.left[0]).block == "index-lead-narrow"
    narrow_page = narrow_filler.next(
        narrow.height_px - narrow.margin_top_px - narrow.margin_bottom_px
    )
    assert narrow_page is not None
    assert {part.size_px for part in narrow_page.parts if part.type == "text"} & {
        style.types["deck"].size_px
    }


def test_unknown_style_role_and_block_names_refuse_identically_at_check_and_preview(
    tmp_path: Path,
) -> None:
    role_pack = _clone(tmp_path, "unknown_role")
    _rewrite(
        role_pack / "blocks.json",
        lambda document: document["blocks"]["index-row"]["primitives"][0]["children"][0][
            "children"
        ][1].update(style="no-such-role"),
    )
    findings, _style = compose_ext_core.check_pack(role_pack, root=REPO)
    role_finding = next(one for one in findings if one.code == "style_invalid")
    assert "no-such-role" in role_finding.message
    assert "index-row" in role_finding.message
    assert "Fix:" in role_finding.message
    with pytest.raises(compose_ext_core.ExtError) as preview_error:
        compose_ext.preview(role_pack)
    assert preview_error.value.code == "style_invalid"
    assert "no-such-role" in preview_error.value.message
    for field in ("row_block", "module_block"):
        block_pack = _clone(tmp_path, f"unknown_{field}")
        _rewrite(
            block_pack / "desks.json",
            lambda document, field=field: document["formats"]["index"].update(
                {field: "no-such-block"}
            ),
        )
        findings, _style = compose_ext_core.check_pack(block_pack, root=REPO)
        block_finding = next(one for one in findings if one.code == "style_invalid")
        assert "no-such-block" in block_finding.message
        assert field in block_finding.message
        assert "Fix:" in block_finding.message
        with pytest.raises(compose_ext_core.ExtError) as preview_error:
            compose_ext.preview(block_pack)
        assert preview_error.value.code == "style_invalid"
        assert "no-such-block" in preview_error.value.message


def test_a_declared_row_block_that_cannot_fit_refuses_instead_of_forcing_overflow(
    tmp_path: Path,
) -> None:
    pack = _clone(tmp_path, "overflowing_row")
    _rewrite(
        pack / "blocks.json",
        lambda document: document["blocks"]["index-row"]["primitives"][0]["children"].append(
            {
                "type": "rule",
                "glue": {"min_px": 5000, "ideal_px": 5000, "max_px": 5000},
                "tone": "hair",
            }
        ),
    )
    findings, _style = compose_ext_core.check_pack(pack, root=REPO)
    assert findings == []
    with pytest.raises(compose_ext_core.ExtError) as refused:
        compose_ext.preview(pack)
    assert refused.value.code == "preview_refused"
    assert "index-row" in refused.value.message
    assert "Fix:" in refused.value.message


def test_house_wire_format_with_picture_material_keeps_its_house_template_family() -> None:
    style = load_style()
    facts = fixture_facts()
    edition = Edition(
        edition_id="house-wire-block",
        date=date(2026, 12, 1),
        pool=list(facts.values()),
        reader_name="Probe",
        facts_version="fixture-1",
        preset=PRESETS["Weekend"],
        source_desks={},
    )
    plan = edit(edition, cut_rule=style.body_cut, style=style)
    news = next(one for one in plan.desks if one.desk_id == "news")
    assert any(has_still(facts[item]) for item in news.item_ids)
    wire = news.model_copy(update={"desk_id": "world", "format": "wire"})
    frame = next(one for one in style.frames if one.frame_id == "a4")
    state = Built(
        style=style,
        plan=plan,
        facts=facts,
        cuts=cuts_for(style),
        frame_id=frame.frame_id,
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
        scale=1.0,
        type_scale=frame.type_scale,
    )
    filler, opening = _composer(state, wire, list(wire.item_ids))
    assert opening > 0
    assert filler.format is None
    assert filler.template.name == "briefing_lead"
    close = CLOSE_TIGHT.zones[0]
    assert filler.resolve_zone(close).block == close.block == "digest-row"


@pytest.mark.parametrize(
    ("block", "field"),
    [("index-lead", "module_block"), ("index-lead-narrow", "module_block_narrow")],
)
def test_an_oversized_declared_module_block_refuses_instead_of_being_ignored(
    tmp_path: Path, block: str, field: str
) -> None:
    pack = _clone(tmp_path, block)
    _rewrite(
        pack / "blocks.json",
        lambda document: document["blocks"][block]["primitives"][0]["children"].append(
            {
                "type": "rule",
                "glue": {"min_px": 5000, "ideal_px": 5000, "max_px": 5000},
                "tone": "hair",
            }
        ),
    )
    findings, _style = compose_ext_core.check_pack(pack, root=REPO)
    assert findings == []
    with pytest.raises(compose_ext_core.ExtError) as refused:
        compose_ext.preview(pack)
    assert refused.value.code == "preview_refused"
    assert "index_desk" in refused.value.message
    assert field in refused.value.message
    assert block in refused.value.message
    assert "Fix:" in refused.value.message
