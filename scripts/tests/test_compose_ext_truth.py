"""Truth gaps at the pack front door: check and preview refuse the same rows."""

from __future__ import annotations

import json
import shutil
import sys
from datetime import date
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_preview  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.editor import PRESETS, Edition, edit  # noqa: E402
from app.curated.probes.fixture_inputs import fixture_facts  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402

ESSAYS = PACKS / "essays"
INDEX_PACK = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "index_desk"


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def _copy_essays_as(tmp_path: Path, pack_id: str) -> Path:
    target = tmp_path / pack_id
    shutil.copytree(ESSAYS, target)
    _rewrite(target / "pack.json", lambda document: document.update(id=pack_id))
    readme = target / "README.md"
    readme.write_text(readme.read_text().replace("essays", pack_id), encoding="utf-8")
    return target


def _base_format(name: str) -> dict[str, Any]:
    desks = json.loads((REPO / "backend/app/curated/styles/magazine/desks.json").read_text())
    return dict(desks["formats"][name])


def _scaffold(tmp_path: Path, pack_id: str) -> Path:
    return compose_ext_core.scaffold(
        "desk",
        pack_id,
        directory=tmp_path,
        name=pack_id.replace("_", " ").title(),
        owner="Edition/Compiler",
    )


def _wire_pack(tmp_path: Path, pack_id: str, claim: list[dict[str, Any]]) -> Path:
    pack = _scaffold(tmp_path, pack_id)
    _rewrite(
        pack / "desks.json",
        lambda document: document.update(formats={"witness_wire": _base_format("wire")}),
    )

    def claim_wire(document: dict) -> None:
        row = document["desks"][0]
        row.pop("length_min_minutes", None)
        row["format"] = "witness_wire"
        row["claim"] = claim

    _rewrite(pack / "desks.json", claim_wire)
    return pack


def test_restated_or_duplicate_look_id_is_refused_at_check_and_preview(tmp_path: Path) -> None:
    restated = _copy_essays_as(tmp_path, "witness_looks")
    _rewrite(
        restated / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "looks.json"]),
    )
    (restated / "looks.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "looks": [{"look_id": "paper", "group": "Page", "name": "Restated"}],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(restated, root=REPO)
    assert style is None
    assert [one.code for one in findings] == ["row_restates_base"]
    assert "looks.json" in findings[0].message and "paper" in findings[0].message
    assert findings[0].fix
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(restated)
    assert raised.value.code == "row_restates_base"
    assert "paper" in raised.value.message

    twice = _copy_essays_as(tmp_path, "witness_looks_twice")
    _rewrite(
        twice / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "looks.json"]),
    )
    row = {"look_id": "witness_look", "group": "Page", "name": "Witness"}
    (twice / "looks.json").write_text(
        json.dumps({"schema_version": SCHEMA_VERSION, "looks": [row, row]}, indent=2) + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(twice, root=REPO)
    assert style is None
    assert [one.code for one in findings] == ["row_restates_base"]
    assert "witness_look" in findings[0].message
    assert findings[0].fix


def test_unknown_type_role_in_block_is_refused_at_check_and_preview(tmp_path: Path) -> None:
    pack = _scaffold(tmp_path, "witness_role")
    _rewrite(
        pack / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "blocks.json"]),
    )
    _rewrite(
        pack / "desks.json",
        lambda document: document.update(
            formats={"witness_list": {**_base_format("briefing"), "row_block": "witness-row"}},
        ),
    )
    _rewrite(
        pack / "desks.json",
        lambda document: document["desks"][0].update(format="witness_list"),
    )
    (pack / "blocks.json").write_text(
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
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert style is None
    assert findings and all(one.fix for one in findings)
    rendered = " ".join(one.render() for one in findings)
    assert "witness-row" in rendered and "no-such-role" in rendered
    assert "type role" in rendered
    assert "styles/magazine" not in rendered
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(pack)
    assert "no-such-role" in raised.value.message
    assert "witness-row" in raised.value.message
    assert raised.value.message.count("Fix:") == 1


def test_listing_desk_claiming_upcoming_is_refused_at_check_and_preview(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = _scaffold(tmp_path, "witness_schedule")
    _rewrite(
        pack / "desks.json",
        lambda document: document.update(
            formats={"witness_listing": _base_format("agenda")},
        ),
    )

    def claim_upcoming(document: dict) -> None:
        row = document["desks"][0]
        row.pop("length_min_minutes", None)
        row["format"] = "witness_listing"
        row["claim"] = [{"path": "facts.kind", "op": "eq", "value": "upcoming"}]

    _rewrite(pack / "desks.json", claim_upcoming)
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert style is not None
    assert findings and all(one.fix for one in findings)
    rendered = " ".join(one.render() for one in findings)
    assert "upcoming" in rendered and "witness_schedule" in rendered
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(pack)
    assert "upcoming" in raised.value.message
    assert compose_ext.main(["preview", str(pack)]) == 1
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err and "ValidationError" not in captured.err
    assert "upcoming" in captured.err


def test_font_cut_without_a_metrics_table_is_refused_at_check_and_preview(
    tmp_path: Path,
) -> None:
    pack = _scaffold(tmp_path, "witness_font")
    _rewrite(
        pack / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "faces.json"]),
    )
    (pack / "faces.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "fonts": {
                    "witness-400": {
                        "file": "fraunces-400-opsz44.woff2",
                        "metrics_id": "witness-missing-metrics",
                        "family": "text",
                        "typeface": "Witness",
                        "licence": "OFL-1.1",
                        "bytes": 26824,
                        "weight": 400,
                        "opsz": 44,
                        "roles": ["body"],
                        "scope": "house",
                        "sha256": "0" * 64,
                    }
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert style is not None
    matching = [one for one in findings if one.code == "font_metrics_missing"]
    assert matching and matching[0].fix
    rendered = matching[0].render()
    assert "witness-400" in rendered and "witness-missing-metrics" in rendered
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(pack)
    assert raised.value.code == "font_metrics_missing"
    assert "witness-missing-metrics" in raised.value.message


def test_valid_additive_look_and_block_neighbors_stay_clean_and_preview(tmp_path: Path) -> None:
    pack = _scaffold(tmp_path, "witness_neighbor")
    _rewrite(
        pack / "pack.json",
        lambda document: document.update(rows=[*document["rows"], "looks.json", "blocks.json"]),
    )
    _rewrite(
        pack / "desks.json",
        lambda document: document.update(
            formats={"witness_list": {**_base_format("briefing"), "row_block": "witness-row"}},
        ),
    )
    _rewrite(
        pack / "desks.json",
        lambda document: document["desks"][0].update(format="witness_list", look="witness_look"),
    )
    (pack / "looks.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "looks": [
                    {
                        "look_id": "witness_look",
                        "group": "Page",
                        "name": "Witness",
                        "sentence": "A warm neutral desk",
                        "stock": "#efe6d2",
                        "ink": "#201d17",
                        "accent": "#9b3f24",
                        "accent_paper": "#9b3f24",
                        "second": "#58664c",
                        "paper": "#fbf7ee",
                        "lead": "type",
                        "weight": 500,
                    }
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (pack / "blocks.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "blocks": {
                    "witness-row": {
                        "needs": ["title"],
                        "primitives": [{"type": "text", "style": "body", "text": "{item.title}"}],
                    }
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert findings == []
    assert style is not None
    result = compose_ext.preview(pack)
    for frame in ("a4", "phone"):
        assert result["frames"][frame]["desks"].get("witness_neighbor")


def test_prints_all_listing_desk_claiming_upcoming_is_refused_at_check_and_preview(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for pack_id, claim in (
        ("witness_wire_kind", [{"path": "facts.kind", "op": "eq", "value": "upcoming"}]),
        ("witness_wire_present", [{"path": "facts.kind", "op": "present"}]),
    ):
        pack = _wire_pack(tmp_path, pack_id, claim)
        findings, style = compose_ext_core.check_pack(pack, root=REPO)
        assert style is not None
        assert [one.code for one in findings] == ["style_invalid"]
        assert "upcoming" in findings[0].message
        assert "prints_all" in findings[0].message
        assert "listing_days=None" not in findings[0].message
        assert "styles/magazine" not in findings[0].message
        assert findings[0].fix and "Fix:" not in findings[0].message
        with pytest.raises(compose_ext_core.ExtError) as raised:
            compose_ext.preview(pack)
        assert raised.value.code == "style_invalid"
        assert "upcoming" in raised.value.message
        assert raised.value.message.count("Fix:") == 1
        assert compose_ext.main(["check", str(pack)]) == 1
        captured = capsys.readouterr()
        assert "Traceback" not in captured.err and "upcoming" in captured.out
        assert compose_ext.main(["preview", str(pack)]) == 1
        captured = capsys.readouterr()
        assert "Traceback" not in captured.err and "preview_refused" not in captured.err
        assert "style_invalid" in captured.err and "upcoming" in captured.err


def test_prints_all_listing_desk_non_kind_claim_matching_upcoming_stays_clean(
    tmp_path: Path,
) -> None:
    pack = _wire_pack(
        tmp_path,
        "witness_wire_title",
        [{"path": "facts.title", "op": "present"}],
    )
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert findings == []
    assert style is not None
    result = compose_ext.preview(pack)
    assert result["frames"]["a4"]["desks"].get("witness_wire_title")
    _manifest, loaded, fixture = compose_ext_preview._read_validated(pack)
    facts = fixture_facts()
    edition = Edition(
        edition_id="truth-wire",
        date=date.fromisoformat(str(fixture["date"])),
        pool=list(facts.values()),
        reader_name="Preview",
        facts_version="fixture-1",
        preset=PRESETS[str(fixture["preset"])],
        source_desks={},
    )
    plan = edit(edition, cut_rule=loaded.body_cut, style=loaded)
    desk = next(one for one in plan.desks if one.desk_id == "witness_wire_title")
    upcoming = {item_id for item_id, item in facts.items() if item.kind == "upcoming"}
    assert upcoming and set(plan.coming_up) & upcoming
    assert not (set(desk.rows) & upcoming)
    assert not (set(desk.briefs) & upcoming)


def test_preview_refused_carries_a_fix_for_editor_and_composer_refusals() -> None:
    editor = compose_ext_preview._preview_refused("editor", ValueError("desk rows disagree"))
    assert editor.code == "preview_refused"
    assert "desk rows disagree" in editor.message
    assert "Fix:" in editor.message and editor.message.count("Fix:") == 1
    composer = compose_ext_preview._preview_refused("composer", ValueError("no opener row matches"))
    assert composer.code == "preview_refused"
    assert "no opener row matches" in composer.message
    assert "Fix:" in composer.message and composer.message.count("Fix:") == 1


def test_preview_refused_composer_cli_reports_code_and_fix_without_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = tmp_path / "index_desk"
    shutil.copytree(INDEX_PACK, pack)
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
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert findings == [] and style is not None
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(pack)
    assert raised.value.code == "preview_refused"
    assert "index-row" in raised.value.message
    assert raised.value.message.count("Fix:") == 1
    assert compose_ext.main(["preview", str(pack)]) == 1
    captured = capsys.readouterr()
    assert "preview_refused:" in captured.err and "Fix:" in captured.err
    assert "Traceback" not in captured.err and "ValidationError" not in captured.err


def test_missing_base_style_is_refused_at_check_and_preview_without_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pack = _scaffold(tmp_path, "witness_base_missing")
    _rewrite(pack / "pack.json", lambda document: document.update(base_style="no_such_style"))
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert [one.code for one in findings] == ["base_style_missing"]
    assert style is None
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext.preview(pack)
    assert raised.value.code == "base_style_missing"
    assert "no_such_style" in raised.value.message
    assert raised.value.message.count("Fix:") == 1
    assert compose_ext.main(["preview", str(pack)]) == 1
    captured = capsys.readouterr()
    assert "base_style_missing:" in captured.err and "Fix:" in captured.err
    assert "Traceback" not in captured.err
