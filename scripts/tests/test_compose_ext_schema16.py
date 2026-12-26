"""Schema16 Slice A packs through the compose-ext front door."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.style_packs import PACKS  # noqa: E402

RELEASE = PACKS / "release_room"
FESTIVAL = PACKS / "festival_programme"


def _edit(path: Path, change) -> None:
    document = json.loads(path.read_text())
    change(document)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")


def test_schema16_packs_list_check_preview_and_bundle_through_the_front_door(
    tmp_path: Path,
) -> None:
    lines = compose_ext.list_packs()
    release_line = next(line for line in lines if line.startswith("release_room "))
    festival_line = next(line for line in lines if line.startswith("festival_programme "))
    assert "kind=section" in release_line and "schema=16" in release_line
    assert "kind=section" in festival_line and "schema=16" in festival_line
    for pack, marker in ((RELEASE, "Tide Marks"), (FESTIVAL, "Lantern")):
        findings, style = compose_ext_core.check_pack(pack, root=REPO)
        assert findings == []
        assert style is not None and style.pack is not None
        result = compose_ext.preview(pack)
        assert result["kind"] == "section" and result["schema_version"] == "16"
        for frame_id in ("a4", "phone"):
            row = result["frames"][frame_id]
            assert row["pages"] == 1 and row["section"]["refused"] is False
            assert row["pack_pages"]
            assert row["reasons"]["layout.sheet_chosen"] == 1
            assert row["reasons"]["layout.stats_derived"] == 1
            assert row["reasons"]["layout.shelf_absent"] == 1
        assert marker in (pack / "preview.json").read_text()
        bundle_result, bundle = compose_ext.preview_with_bundle(pack, tmp_path / pack.name)
        assert bundle["frames"]["a4"] == [1] and bundle["frames"]["phone"] == [1]
        assert bundle_result["pack"] == pack.name


def test_check_refuses_loud_rows_floor_violations_and_missing_frame_slots(tmp_path: Path) -> None:
    loud = tmp_path / "loud" / "release_room"
    shutil.copytree(RELEASE, loud)
    _edit(
        loud / "presentation.json",
        lambda doc: doc["presentation"]["recipes"]["plate"]["release_plate"].update(
            {"overhang": 3}
        ),
    )
    # Unknown recipe field is a closed-model refusal before the presentation check.
    findings, _style = compose_ext_core.check_pack(loud, root=REPO)
    assert findings and findings[0].code in (
        "row_unreadable",
        "presentation_recipe_unsupported",
        "style_invalid",
        "section_contract_invalid",
    )
    loud2 = tmp_path / "loud2" / "release_room"
    shutil.copytree(RELEASE, loud2)
    _edit(
        loud2 / "presentation.json",
        lambda doc: doc["presentation"]["recipes"]["plate"]["release_plate"].update(
            {"field_enabled": True}
        ),
    )
    findings, _style = compose_ext_core.check_pack(loud2, root=REPO)
    assert any(one.code == "presentation_recipe_unsupported" for one in findings)
    floor = tmp_path / "floor" / "release_room"
    shutil.copytree(RELEASE, floor)
    _edit(
        floor / "tokens.json",
        lambda doc: doc["type"]["sheet-masthead"]["phone"].update({"size_px": 9}),
    )
    findings, _style = compose_ext_core.check_pack(floor, root=REPO)
    assert any(
        one.code == "section_contract_invalid" and "floor" in one.message for one in findings
    )
    frame = tmp_path / "frame" / "festival_programme"
    shutil.copytree(FESTIVAL, frame)
    _edit(
        frame / "presentation.json",
        lambda doc: doc["presentation"]["sheets"]["festival_quiet_sheet"]["frames"].pop("phone"),
    )
    findings, _style = compose_ext_core.check_pack(frame, root=REPO)
    assert any(one.code == "sheet.frame_missing" for one in findings)
