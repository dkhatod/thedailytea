"""The composition pack front door: list, new, check, preview and drift refusals."""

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

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.contracts.style import Style  # noqa: E402
from app.curated.editor import PRESETS, Edition, edit  # noqa: E402
from app.curated.probes.fixture_inputs import fixture_facts  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402
from app.curated.styles import load_style  # noqa: E402
from app.services.curated_compose import compose_plans, stored_plans  # noqa: E402

ESSAYS = PACKS / "essays"
EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_desk"
DOCS = REPO / "docs" / "composition-packs.md"


def _copy_pack(tmp_path: Path, name: str = "essays") -> Path:
    target = tmp_path / name
    shutil.copytree(ESSAYS, target)
    return target


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def _stored_a4(style: Style) -> str:
    facts = fixture_facts()
    edition = Edition(
        edition_id="preview-witness",
        date=date(2026, 12, 1),
        pool=list(facts.values()),
        reader_name="Preview",
        facts_version="fixture-1",
        preset=PRESETS["Weekend"],
        source_desks={},
    )
    editorial = edit(edition, cut_rule=style.body_cut, style=style)
    plans = compose_plans(style=style, editorial=editorial, facts=facts, frames=("a4",))
    return json.dumps(stored_plans(plans)["a4"], sort_keys=True)


def test_list_names_pack_example_docs_owner_version_and_schema() -> None:
    lines = compose_ext.list_packs()
    essay = next(line for line in lines if line.startswith("essays "))
    assert "kind=desk" in essay
    assert "version=1.0.0" in essay
    assert f"schema={SCHEMA_VERSION}" in essay
    assert "owner=Edition/Compiler" in essay
    assert "provides=desk:essays" in essay
    assert str(ESSAYS / "README.md") in essay
    assert str(ESSAYS / "preview.json") in essay
    example = next(line for line in lines if line.startswith("example recipe_desk "))
    assert f"schema={SCHEMA_VERSION}" in example
    assert str(EXAMPLE / "README.md") in example
    assert any(line == f"docs {DOCS}" for line in lines)


def test_new_scaffolds_a_valid_pack_and_refuses_invalid_or_existing(tmp_path: Path) -> None:
    target = compose_ext_core.scaffold(
        "desk", "plain_desk", directory=tmp_path, name="Plain Desk", owner="Edition/Compiler"
    )
    assert sorted(path.name for path in target.iterdir()) == [
        "README.md",
        "desks.json",
        "pack.json",
        "preview.json",
        "words.json",
    ]
    manifest = json.loads((target / "pack.json").read_text())
    assert manifest["id"] == "plain_desk"
    assert manifest["schema_version"] == SCHEMA_VERSION
    assert manifest["owner"] == "Edition/Compiler"
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == []
    assert style is not None and style.pack is not None
    assert style.desk_row("plain_desk") is not None
    with pytest.raises(compose_ext_core.ExtError) as existing:
        compose_ext_core.scaffold("desk", "plain_desk", directory=tmp_path)
    assert existing.value.code == "target_exists"
    with pytest.raises(compose_ext_core.ExtError) as bad_id:
        compose_ext_core.scaffold("desk", "Bad-Id", directory=tmp_path)
    assert bad_id.value.code == "bad_id"
    with pytest.raises(compose_ext_core.ExtError) as bad_kind:
        compose_ext_core.scaffold("style", "some_style", directory=tmp_path)
    assert bad_kind.value.code == "bad_kind"
    first = compose_ext_core.render_recipe("plain_desk", name="Plain Desk")
    second = compose_ext_core.render_recipe("plain_desk", name="Plain Desk")
    assert first == second


def test_check_refuses_misnamed_invalid_and_drifted_packs_with_fixes(tmp_path: Path) -> None:
    misnamed = _copy_pack(tmp_path, "wrong_name")
    findings, _style = compose_ext_core.check_pack(misnamed, root=REPO)
    codes = {one.code for one in findings}
    assert "id_dir_mismatch" in codes
    assert all(one.fix for one in findings)

    bad_row = _copy_pack(tmp_path, "bad_row")
    _rewrite(
        bad_row / "desks.json",
        lambda document: document["desks"][0]["claim"].append(
            {"path": "facts.nope", "op": "eq", "value": "x"}
        ),
    )
    findings, _style = compose_ext_core.check_pack(bad_row, root=REPO)
    assert any(one.code == "style_invalid" and one.fix for one in findings)

    schema = _copy_pack(tmp_path, "schema")
    _rewrite(schema / "pack.json", lambda document: document.update(schema_version="13"))
    findings, _style = compose_ext_core.check_pack(schema, root=REPO)
    assert any(one.code == "schema_version_mismatch" and one.fix for one in findings)

    preview = _copy_pack(tmp_path, "preview")
    _rewrite(
        preview / "preview.json",
        lambda document: document.update(preset="No such preset"),
    )
    findings, _style = compose_ext_core.check_pack(preview, root=REPO)
    assert any(one.code == "preview_invalid" and one.fix for one in findings)

    docs = _copy_pack(tmp_path, "docs")
    (docs / "README.md").write_text("# wrong\n", encoding="utf-8")
    findings, _style = compose_ext_core.check_pack(docs, root=REPO)
    assert any(one.code == "docs_drift" and one.fix for one in findings)

    duplicate = _copy_pack(tmp_path, "duplicate")
    _rewrite(
        duplicate / "desks.json",
        lambda document: document["desks"].append({**document["desks"][0], "id": "news"}),
    )
    findings, _style = compose_ext_core.check_pack(duplicate, root=REPO)
    assert any(one.code == "row_restates_base" and one.fix for one in findings)

    code = _copy_pack(tmp_path, "code")
    (code / "helper.py").write_text("x = 1\n", encoding="utf-8")
    findings, _style = compose_ext_core.check_pack(code, root=REPO)
    assert any(one.code == "hand_mirror" and one.fix for one in findings)

    asset = _copy_pack(tmp_path, "asset")
    (asset / "note.txt").write_text("hello\n", encoding="utf-8")
    _rewrite(
        asset / "pack.json",
        lambda document: document.update(
            assets=[{"path": "note.txt", "sha256": "0" * 64, "licence": ""}]
        ),
    )
    findings, _style = compose_ext_core.check_pack(asset, root=REPO)
    assert any(one.code == "asset_digest_mismatch" and one.fix for one in findings)

    capability = _copy_pack(tmp_path, "capability")
    _rewrite(capability / "pack.json", lambda document: document.update(provides=["desk:ghost"]))
    findings, _style = compose_ext_core.check_pack(capability, root=REPO)
    assert any(one.code == "capability_unknown" and one.fix for one in findings)


def test_core_name_and_frontend_hand_mirror_scans_read_the_given_root(tmp_path: Path) -> None:
    root = tmp_path / "tree"
    leak = root / "backend" / "app" / "curated" / "flow" / "leak.py"
    leak.parent.mkdir(parents=True)
    leak.write_text('DESK = "essays"\n', encoding="utf-8")
    mirror = root / "frontend" / "src" / "lib" / "desks.ts"
    mirror.parent.mkdir(parents=True)
    mirror.write_text("export const DESK = 'essays';\n", encoding="utf-8")
    findings, _style = compose_ext_core.check_pack(ESSAYS, root=root)
    codes = [one.code for one in findings]
    assert "forbidden_core_name" in codes
    assert "hand_mirror" in codes
    assert all(one.fix for one in findings)


def test_briefs_pack_checks_clean_and_previews_with_base_vocabulary_in_core(
    tmp_path: Path,
) -> None:
    target = compose_ext_core.scaffold(
        "desk", "briefs", directory=tmp_path, name="Briefs", owner="Edition/Compiler"
    )
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == []
    assert style is not None and style.desk_row("briefs") is not None
    result = compose_ext.preview(target)
    for frame in ("a4", "phone"):
        assert len(result["frames"][frame]["desks"].get("briefs", [])) >= 1


def test_core_name_scan_keeps_new_ids_and_ignores_base_vocabulary(tmp_path: Path) -> None:
    root = tmp_path / "tree"
    core = root / "backend" / "app" / "curated" / "flow" / "names.py"
    core.parent.mkdir(parents=True)
    core.write_text('HOUSE_WORD = "briefs"\nNEW_PACK = "witness_desk"\n', encoding="utf-8")
    mirror = root / "frontend" / "src" / "lib" / "desks.ts"
    mirror.parent.mkdir(parents=True)
    mirror.write_text(
        "export const HOUSE = 'briefs';\nexport const NEW = 'witness_desk';\n",
        encoding="utf-8",
    )
    packs = tmp_path / "briefs_packs"
    briefs = compose_ext_core.scaffold("desk", "briefs", directory=packs)
    findings, _style = compose_ext_core.check_pack(briefs, root=root)
    assert findings == []
    witness = compose_ext_core.scaffold("desk", "witness_desk", directory=packs)
    findings, _style = compose_ext_core.check_pack(witness, root=root)
    assert [one.code for one in findings] == ["forbidden_core_name", "hand_mirror"]
    assert all(one.fix for one in findings)
    assert "base style" in findings[0].fix
    assert "witness_desk" in findings[0].message


def test_asset_path_and_missing_asset_findings_still_refuse(tmp_path: Path) -> None:
    outside = _copy_pack(tmp_path, "outside")
    _rewrite(
        outside / "pack.json",
        lambda document: document.update(
            assets=[{"path": "../outside.txt", "sha256": "0" * 64, "licence": ""}]
        ),
    )
    findings, _style = compose_ext_core.check_pack(outside, root=REPO)
    by_code = {one.code: one for one in findings}
    assert "leaves the pack folder" in by_code["manifest_unreadable"].message
    assert by_code["manifest_unreadable"].fix
    missing = _copy_pack(tmp_path, "missing")
    _rewrite(
        missing / "pack.json",
        lambda document: document.update(
            assets=[{"path": "missing.txt", "sha256": "0" * 64, "licence": ""}]
        ),
    )
    findings, _style = compose_ext_core.check_pack(missing, root=REPO)
    by_code = {one.code: one for one in findings}
    assert "missing.txt" in by_code["missing_asset"].message
    assert by_code["missing_asset"].fix


def test_recipe_example_and_docs_drift_fail_if_one_side_changes(tmp_path: Path) -> None:
    assert compose_ext_core.check_example() == []
    assert compose_ext_core.check_docs() == []
    committed = {
        path.relative_to(EXAMPLE).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(EXAMPLE.rglob("*"))
        if path.is_file()
    }
    assert committed == compose_ext_core.render_recipe(
        compose_ext_core.DEMO_ID,
        name=compose_ext_core.DEMO_NAME,
        owner=compose_ext_core.DEMO_OWNER,
    )
    example = tmp_path / "example"
    shutil.copytree(EXAMPLE, example)
    (example / "README.md").write_text("# changed by hand\n", encoding="utf-8")
    findings = compose_ext_core.check_example(example_dir=example, root=REPO)
    assert [one.code for one in findings] == ["example_drift"]
    assert "new desk recipe_desk" in findings[0].fix
    docs = tmp_path / "composition-packs.md"
    docs.write_text(
        DOCS.read_text(encoding="utf-8").replace("make compose-ext", "make other"), encoding="utf-8"
    )
    findings = compose_ext_core.check_docs(docs_path=docs, root=REPO)
    assert [one.code for one in findings] == ["docs_drift"]
    assert "make compose-ext" in findings[0].message


def test_check_targets_clean_and_missing_target_is_not_measured(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert compose_ext_core.check_targets([], root=REPO) == []
    assert compose_ext.main(["check"]) == 0
    assert "clean" in capsys.readouterr().out
    assert compose_ext.main(["check", "no_such_pack"]) == 2
    assert "pack_not_found" in capsys.readouterr().err


def test_new_cli_creates_pack_and_refuses_wrong_kind(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert compose_ext.main(["new", "desk", "cli_desk", "--dir", str(tmp_path)]) == 0
    assert (tmp_path / "cli_desk" / "pack.json").is_file()
    assert "created" in capsys.readouterr().out
    assert compose_ext.main(["new", "style", "cli_look", "--dir", str(tmp_path)]) == 1
    assert "bad_kind" in capsys.readouterr().err


def test_preview_essays_composes_a4_and_phone_with_measured_space_and_reasons() -> None:
    result = compose_ext.preview(ESSAYS)
    assert result["pack"] == "essays"
    assert result["version"] == "1.0.0"
    assert result["schema_version"] == SCHEMA_VERSION
    assert len(result["digest"]) == 64
    assert set(result["frames"]) == {"a4", "phone"}
    for row in result["frames"].values():
        assert row["pages"] > 0
        assert row["desks"]["essays"]
        assert row["slack_px"]["min"] is not None
        assert row["slack_px"]["median"] is not None
        assert row["slack_px"]["max"] is not None
        assert len(row["foot_px"]) == row["pages"]
        assert row["reasons"]
        assert row["critic"] is not None
    assert result["timings"]["compose"] > 0


def test_new_scaffold_checks_and_previews_its_own_desk_pages(tmp_path: Path) -> None:
    target = compose_ext_core.scaffold(
        "desk", "witness_desk", directory=tmp_path, name="Witness Desk", owner="Edition/Compiler"
    )
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == []
    assert style is not None
    result = compose_ext.preview(target)
    for frame in ("a4", "phone"):
        row = result["frames"][frame]
        assert row["pages"] > 0
        assert len(row["desks"].get("witness_desk", [])) >= 1
    assert _stored_a4(style) != _stored_a4(load_style())
    example = compose_ext.preview(EXAMPLE)
    for frame in ("a4", "phone"):
        assert len(example["frames"][frame]["desks"].get("recipe_desk", [])) >= 1


def test_preview_shows_no_pages_when_a_desk_claim_matches_no_fixture_fact(
    tmp_path: Path,
) -> None:
    target = compose_ext_core.scaffold(
        "desk", "quiet_desk", directory=tmp_path, name="Quiet Desk", owner="Edition/Compiler"
    )

    def ghost(document: dict) -> None:
        row = document["desks"][0]
        row.pop("length_min_minutes", None)
        row["claim"] = [{"path": "facts.source_plugin", "op": "eq", "value": "quiet_desk"}]

    _rewrite(target / "desks.json", ghost)
    findings, _style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == []
    result = compose_ext.preview(target)
    for row in result["frames"].values():
        assert "quiet_desk" not in row["desks"]
