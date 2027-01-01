"""The composition pack front door: list, new, check, preview and drift refusals."""

from __future__ import annotations

import json
import shutil
import sys
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(SCRIPTS / "tests"), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import compose_ext  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_core  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_names  # noqa: E402  # pyrefly: ignore[missing-import]
import compose_ext_scan  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.common import SCHEMA_VERSION  # noqa: E402
from app.curated.contracts.page_plan import PagePlan  # noqa: E402
from app.curated.contracts.style import Style  # noqa: E402
from app.curated.editor import PRESETS, Edition, edit  # noqa: E402
from app.curated.probes.fixture_inputs import fixture_facts  # noqa: E402
from app.curated.style_packs import PACKS  # noqa: E402
from app.curated.styles import load_style  # noqa: E402
from tests.compose_pack_cache import compose_plans, stored_plans  # noqa: E402

ESSAYS = PACKS / "essays"
LONGFORM = PACKS / "longform"


@cache
def longform_preview() -> dict[str, Any]:
    return compose_ext.preview(LONGFORM)


EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_desk"
STYLE_EXAMPLE = REPO / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_style"
DOCS = REPO / "docs" / "composition-packs.md"


@pytest.fixture(scope="module", autouse=True)
def _memoize_scans(request: pytest.FixtureRequest) -> None:
    request.addfinalizer(compose_ext_scan.install())


def _copy_pack(tmp_path: Path, name: str = "essays") -> Path:
    target = tmp_path / name
    shutil.copytree(ESSAYS, target)
    return target


def _rewrite(path: Path, mutate) -> None:
    document = json.loads(path.read_text())
    mutate(document)
    path.write_text(json.dumps(document, indent=2) + "\n")


def _fixture_edition(
    edition_id: str = "curated-fixture",
    preset: str = "Weekend",
    day: date = date(2026, 12, 1),
) -> Edition:
    facts = fixture_facts()
    return Edition(
        edition_id=edition_id,
        date=day,
        pool=list(facts.values()),
        reader_name="Preview",
        facts_version="fixture-1",
        preset=PRESETS[preset],
        source_desks={},
    )


def _stored_a4(style: Style) -> str:
    facts = fixture_facts()
    editorial = edit(_fixture_edition(), cut_rule=style.body_cut, style=style)
    plans = compose_plans(style=style, editorial=editorial, facts=facts, frames=("a4", "phone"))
    return json.dumps(stored_plans(plans)["a4"], sort_keys=True)


def test_scaffold_preview_and_stored_a4_share_one_composition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.curated.probes import pack_cache

    target = compose_ext_core.scaffold(
        "desk", "witness_desk", directory=tmp_path, name="Witness Desk", owner="Edition/Compiler"
    )
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == [] and style is not None
    misses: list[tuple[str, ...]] = []
    real = pack_cache.compose_plans

    def count(**kwargs: Any) -> Any:
        misses.append(tuple(kwargs["frames"]))
        return real(**kwargs)

    monkeypatch.setattr(pack_cache, "compose_plans", count)
    pack_cache.clear()
    compose_ext.preview(target)
    first = _stored_a4(style)
    assert first == _stored_a4(style)
    assert misses == [("a4", "phone")]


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
        compose_ext_core.scaffold("form", "some_form", directory=tmp_path)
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
    _rewrite(
        capability / "pack.json", lambda document: document.update(provides=["desk:missing_desk"])
    )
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


def _copy_essays_as(tmp_path: Path, pack_id: str) -> Path:
    target = tmp_path / pack_id
    shutil.copytree(ESSAYS, target)
    _rewrite(target / "pack.json", lambda document: document.update(id=pack_id))
    readme = target / "README.md"
    readme.write_text(readme.read_text().replace("essays", pack_id), encoding="utf-8")
    return target


def _alpha_png_bytes(size: tuple[int, int] = (24, 18)) -> bytes:
    import io

    from PIL import Image, ImageDraw

    image = Image.new("RGBA", size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((3, 2, size[0] - 4, size[1] - 3), fill=(255, 255, 255, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _cutout_pack(tmp_path: Path, *, licence: str = "CC-BY-4.0") -> Path:
    import hashlib

    tmp_path.mkdir(parents=True, exist_ok=True)
    pack = _copy_essays_as(tmp_path, "supplied_art")
    alpha = _alpha_png_bytes()
    (pack / "cutouts").mkdir()
    (pack / "cutouts" / "alpha.png").write_bytes(alpha)
    _rewrite(
        pack / "pack.json",
        lambda document: document.update(
            assets=[
                {
                    "path": "cutouts/alpha.png",
                    "sha256": hashlib.sha256(alpha).hexdigest(),
                    "licence": licence,
                    "cutout": {
                        "source_digest": "a" * 64,
                        "frame_px": [24, 18],
                        "kind": "object",
                    },
                }
            ]
        ),
    )
    return pack


def test_a_supplied_cutout_pack_asset_validates_digest_licence_and_alignment(
    tmp_path: Path,
) -> None:
    import hashlib

    pack = _cutout_pack(tmp_path / "good")
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert style is not None and findings == []

    unlicensed = _cutout_pack(tmp_path / "unlicensed", licence="")
    findings, _style = compose_ext_core.check_pack(unlicensed, root=REPO)
    assert any(one.code == "missing_licence" and "licence" in one.fix for one in findings)

    mismatch = _cutout_pack(tmp_path / "mismatch")
    (mismatch / "cutouts" / "alpha.png").write_bytes(_alpha_png_bytes((26, 18)))
    findings, _style = compose_ext_core.check_pack(mismatch, root=REPO)
    codes = {one.code: one for one in findings}
    assert "asset_digest_mismatch" in codes
    assert "cutout_alignment_mismatch" in codes
    assert codes["cutout_alignment_mismatch"].fix

    corrupt = _cutout_pack(tmp_path / "corrupt")
    (corrupt / "cutouts" / "alpha.png").write_bytes(b"not an image")
    _rewrite(
        corrupt / "pack.json",
        lambda document: document["assets"][0].update(
            sha256=hashlib.sha256(b"not an image").hexdigest()
        ),
    )
    findings, _style = compose_ext_core.check_pack(corrupt, root=REPO)
    assert any(one.code == "cutout_asset_unreadable" and one.fix for one in findings)


def test_colliding_pack_and_desk_ids_are_refused_with_base_role_and_fix(tmp_path: Path) -> None:
    with pytest.raises(compose_ext_core.ExtError) as raised:
        compose_ext_core.scaffold("desk", "briefs", directory=tmp_path / "packs", name="Briefs")
    assert raised.value.code == "id_house_vocabulary"
    assert "briefs" in raised.value.message
    assert "desks.json:formats.briefing.list_form" in raised.value.message
    assert "unique" in raised.value.message
    pack = _copy_essays_as(tmp_path, "briefs")
    findings, style = compose_ext_core.check_pack(pack, root=REPO)
    assert style is None
    codes = [one.code for one in findings]
    assert findings[0].code == "id_house_vocabulary"
    assert "forbidden_core_name" in codes
    assert "desks.json:formats.briefing.list_form" in findings[0].message
    assert "unique" in findings[0].fix
    alias = _copy_essays_as(tmp_path, "news_alias")
    _rewrite(alias / "pack.json", lambda document: document.update(provides=["desk:news"]))
    findings, style = compose_ext_core.check_pack(alias, root=REPO)
    assert style is None
    assert [one.code for one in findings] == ["id_house_vocabulary"]
    assert "desk id 'news'" in findings[0].message
    assert "desks.json:desks[1].id" in findings[0].message
    assert "unique" in findings[0].fix
    desk = _copy_essays_as(tmp_path, "colliding_desk")
    _rewrite(
        desk / "desks.json",
        lambda document: document["desks"][0].update(id="briefs"),
    )
    _rewrite(
        desk / "pack.json",
        lambda document: document.update(provides=["desk:briefs"]),
    )
    findings, style = compose_ext_core.check_pack(desk, root=REPO)
    assert style is None
    assert [one.code for one in findings] == ["id_house_vocabulary"]
    assert "desk id 'briefs'" in findings[0].message
    assert "desks.json:formats.briefing.list_form" in findings[0].message
    assert "unique" in findings[0].fix


def test_core_name_scan_flags_any_pack_id_and_refuses_colliding_ids(tmp_path: Path) -> None:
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
    packs = tmp_path / "packs"
    briefs = _copy_essays_as(packs, "briefs")
    findings, _style = compose_ext_core.check_pack(briefs, root=root)
    assert [one.code for one in findings] == [
        "id_house_vocabulary",
        "forbidden_core_name",
        "hand_mirror",
    ]
    assert all(one.fix for one in findings)
    witness = compose_ext_core.scaffold("desk", "witness_desk", directory=packs)
    findings, _style = compose_ext_core.check_pack(witness, root=root)
    assert [one.code for one in findings] == ["forbidden_core_name", "hand_mirror"]
    assert all(one.fix for one in findings)
    assert "witness_desk" in findings[0].message
    rows = tmp_path / "rows.py"
    rows.write_text('NAME = "briefs"\n', encoding="utf-8")
    assert compose_ext_names.mentioning([rows], ["briefs"]) == [(rows, 1, 'NAME = "briefs"')]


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
    assert compose_ext_core.check_example(kind="style") == []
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
    style_example = tmp_path / "style_example"
    shutil.copytree(STYLE_EXAMPLE, style_example)
    (style_example / "README.md").write_text("# changed by hand\n", encoding="utf-8")
    findings = compose_ext_core.check_example(kind="style", example_dir=style_example, root=REPO)
    assert [one.code for one in findings] == ["example_drift"]
    assert "new style recipe_style" in findings[0].fix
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
    assert compose_ext.main(["new", "style", "cli_style", "--dir", str(tmp_path)]) == 0
    assert (tmp_path / "cli_style" / "tokens.json").is_file()
    assert compose_ext.main(["new", "form", "cli_form", "--dir", str(tmp_path)]) == 1
    assert "bad_kind" in capsys.readouterr().err


def test_new_scaffold_checks_and_previews_its_own_desk_pages(tmp_path: Path) -> None:
    target = compose_ext_core.scaffold(
        "desk", "witness_desk", directory=tmp_path, name="Witness Desk", owner="Edition/Compiler"
    )
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == []
    assert style is not None
    result = compose_ext.preview(target)
    assert result["pack"] == "witness_desk"
    assert result["desks"] == ["witness_desk"]
    assert result["kind"] == "desk"
    assert result["schema_version"] == SCHEMA_VERSION
    assert set(result["frames"]) == {"a4", "phone"}
    for frame in ("a4", "phone"):
        row = result["frames"][frame]
        assert row["pages"] > 0
        assert len(row["desks"].get("witness_desk", [])) >= 1


def test_new_scaffold_changes_stored_paper_data_from_house(tmp_path: Path) -> None:
    target = compose_ext_core.scaffold(
        "desk", "witness_desk", directory=tmp_path, name="Witness Desk", owner="Edition/Compiler"
    )
    findings, style = compose_ext_core.check_pack(target, root=REPO)
    assert findings == [] and style is not None
    assert style.pack is not None and style.pack.digest
    assert _stored_a4(style) != _stored_a4(load_style())


def test_preview_shows_no_pages_when_a_desk_claim_matches_no_fixture_fact(tmp_path: Path) -> None:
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
    assert result["pack"] == "quiet_desk"
    assert result["kind"] == "desk"
    assert set(result["frames"]) == {"a4", "phone"}
    for row in result["frames"].values():
        assert "quiet_desk" not in row["desks"]


def test_longform_pack_is_the_second_installed_desk_and_checks_clean() -> None:
    style = load_style("longform")
    assert style.name == "longform"
    assert style.version == "1.0.0"
    assert style.schema_version == SCHEMA_VERSION
    assert style.pack is not None
    assert (style.pack.id, style.pack.version, style.pack.schema_version) == (
        "longform",
        "1.0.0",
        SCHEMA_VERSION,
    )
    row = style.desk_row("longform")
    assert row is not None
    assert row.format == "feature"
    assert row.length_min_minutes == 20
    assert style.labels["desk.how.longform"]
    findings, checked = compose_ext_core.check_pack(LONGFORM, root=REPO)
    assert findings == []
    assert checked is not None and checked.pack is not None
    installed = [line for line in compose_ext.list_packs() if line.startswith("longform ")]
    assert len(installed) == 1
    assert "provides=desk:longform" in installed[0]
    assert str(LONGFORM / "README.md") in installed[0]


def test_longform_pack_previews_its_desk_pages() -> None:
    result = longform_preview()
    assert result["pack"] == "longform"
    assert result["desks"] == ["longform"]
    assert result["style"]["name"] == "longform"
    assert result["kind"] == "desk"
    assert result["schema_version"] == SCHEMA_VERSION
    assert len(result["digest"]) == 64
    assert set(result["frames"]) == {"a4", "phone"}
    assert result["timings"]["compose"] > 0
    for frame in ("a4", "phone"):
        row = result["frames"][frame]
        numbers = row["desks"].get("longform")
        assert numbers
        assert [one["n"] for one in row["pack_pages"]] == numbers
        assert all(one["desk"] == "longform" for one in row["pack_pages"])
        assert all(
            one["slack_px"] >= 0
            and one["foot_px"] >= 0
            and one["air_px"] >= 0
            and one["hole_px"] >= 0
            for one in row["pack_pages"]
        )


def test_longform_pack_changes_the_paper_data_only() -> None:
    style = load_style("longform")
    facts = fixture_facts()
    house = load_style()
    house_plan = edit(_fixture_edition(), cut_rule=house.body_cut, style=house)
    base = compose_plans(style=house, editorial=house_plan, facts=facts, frames=("a4", "phone"))
    assert not any(page.desk == "longform" for page in base.page_plans["a4"].pages)
    first_plan = edit(_fixture_edition(), cut_rule=style.body_cut, style=style)
    first = compose_plans(style=style, editorial=first_plan, facts=facts, frames=("a4", "phone"))
    second_plan = edit(
        _fixture_edition("longform-two", "Print", date(2026, 12, 2)),
        cut_rule=style.body_cut,
        style=style,
    )
    second = compose_plans(style=style, editorial=second_plan, facts=facts, frames=("a4",))
    assert set(first.page_plans) == {"a4", "phone"}
    assert set(second.page_plans) == {"a4"}
    assert any(page.desk == "longform" for page in first.page_plans["a4"].pages)
    assert any(page.desk == "longform" for page in second.page_plans["a4"].pages)
    assert json.dumps(stored_plans(first)["a4"], sort_keys=True) != json.dumps(
        stored_plans(base)["a4"], sort_keys=True
    )


def test_preview_bundle_writes_station_bundle_plans_and_geometry_judge(tmp_path: Path) -> None:
    out = tmp_path / "stations"
    report = compose_ext.write_preview_bundle(LONGFORM, out)
    name = report["name"]
    assert name.startswith("preview-longform")
    bundle_path = out / f"{name}.json"
    assert bundle_path.is_file()
    assert report["path"] == str(bundle_path)
    assert report["digest"]
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    assert bundle["kind"] == "fixture"
    assert bundle["schema_version"] == "review/1"
    assert bundle["edition_id"] == "curated-fixture"
    assert set(report["frames"]) == {"a4", "phone"}
    for frame, numbers in report["frames"].items():
        assert numbers
        plan = json.loads((out / f"{name}-{frame}.json").read_text(encoding="utf-8"))
        PagePlan.model_validate(plan)
        assert [page["n"] for page in plan["pages"] if page["desk"] == "longform"] == numbers
        entry = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == frame)
        assert entry["plan"] is not None
    result = longform_preview()
    rendered = {
        frame: {
            "frame": frame,
            "error": None,
            "uncached": 0,
            "pages": [{"n": n, "broken": 0, "missingFrames": 0} for n in numbers],
        }
        for frame, numbers in report["frames"].items()
    }
    assert compose_ext.geometry_judge(result, rendered) == []


def test_geometry_judge_refuses_a_pack_without_rendered_desk_pages_or_fit(tmp_path: Path) -> None:
    quiet = compose_ext_core.scaffold(
        "desk", "quiet_desk", directory=tmp_path, name="Quiet Desk", owner="Edition/Compiler"
    )

    def ghost(document: dict) -> None:
        row = document["desks"][0]
        row.pop("length_min_minutes", None)
        row["claim"] = [{"path": "facts.source_plugin", "op": "eq", "value": "quiet_desk"}]

    _rewrite(quiet / "desks.json", ghost)
    missing_pages = compose_ext.preview(quiet)
    findings = compose_ext.geometry_judge(missing_pages)
    assert {one.code for one in findings} == {"pack_frame_absent"}
    assert all(one.fix for one in findings)
    longform = longform_preview()
    broken = {
        frame: {
            "frame": frame,
            "error": None,
            "uncached": 0,
            "pages": [
                {"n": n, "broken": 1, "missingFrames": 0}
                for n in longform["frames"][frame]["desks"]["longform"]
            ],
        }
        for frame in ("a4", "phone")
    }
    assert any(
        one.code == "render_broken_picture" for one in compose_ext.geometry_judge(longform, broken)
    )
    missing = {
        frame: {"frame": frame, "error": None, "uncached": 0, "pages": []}
        for frame in ("a4", "phone")
    }
    assert any(
        one.code == "render_page_missing" for one in compose_ext.geometry_judge(longform, missing)
    )
    error = {
        frame: {"frame": frame, "error": "no page", "uncached": 0, "pages": []}
        for frame in ("a4", "phone")
    }
    assert any(one.code == "render_error" for one in compose_ext.geometry_judge(longform, error))
    unfit = json.loads(json.dumps(longform))
    unfit["frames"]["a4"]["pack_pages"][0]["slack_px"] = -3.0
    assert "pack_page_unfit" in {one.code for one in compose_ext.geometry_judge(unfit)}


def test_longform_pack_invalid_rows_and_missing_preview_are_refused_with_fixes(
    tmp_path: Path,
) -> None:
    duplicate = tmp_path / "duplicate" / "longform"
    shutil.copytree(LONGFORM, duplicate)
    _rewrite(
        duplicate / "desks.json",
        lambda document: document["desks"].append({**document["desks"][0], "id": "news"}),
    )
    findings, _style = compose_ext_core.check_pack(duplicate, root=REPO)
    assert any(one.code == "row_restates_base" and one.fix for one in findings)
    bad_preview = tmp_path / "bad_preview" / "longform"
    shutil.copytree(LONGFORM, bad_preview)
    _rewrite(bad_preview / "preview.json", lambda document: document.update(frames=["letter"]))
    findings, _style = compose_ext_core.check_pack(bad_preview, root=REPO)
    assert any(one.code == "preview_invalid" and one.fix for one in findings)
    assert compose_ext.main(["check", str(bad_preview)]) == 1
