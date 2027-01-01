"""The style's faces and its mood, against the contracts and the generated reader CSS.

Three things are proved here, and one of them is the reason the set exists:

1. **A face is data only.** A fixture style adds one face row and one role mapping, and the reader's
CSS gains that face's `@font-face` and that role's variable — with no engine or component line
changed, because the exporter reads rows and nothing else. 2. **The house hand is pinned.** `body`
and `furniture` belong to the house scope, and a movement that remaps one is refused with
`faces.house_hand_pinned`, its params and a sentence that names the file, the key and the fix. 3.
**The mood is a stated reason with a neutral default.** Every shape may read `style.mood` today;
nothing measures the day yet (ORDER.md C4).
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.curated.contracts.common import Reason
from app.curated.contracts.faces import (
    HOUSE_SCOPE,
    PINNED_ROLES,
    FaceError,
    check_faces,
    face_cut,
)
from app.curated.contracts.mood import NEUTRAL_CODE, NEUTRAL_PARAMETER, Mood
from app.curated.contracts.rules import ContractError, check_style_fonts
from app.curated.contracts.style import Style
from app.curated.styles import load_style, style_document

ROOT = Path(__file__).parents[2]
for _path in (ROOT, ROOT / "scripts"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from scripts import derive_gate  # noqa: E402

from app.services.artifact_contract import ShippedAssets  # noqa: E402

ASSETS = ShippedAssets(ROOT)
FONTS = ASSETS.fonts_dir
GENERATED = ASSETS.font_css
PINS = ASSETS.pins
EXPORTER = ROOT / "scripts" / "export_faces.py"

#: A movement id no style states, so the fixture cannot pass by naming something real.
FIXTURE_SCOPE = "fixture-movement"
HOUSE_FACE_ROLES = ("display", "numeral", "billing", "native", "body", "furniture")


def _exporter() -> Any:
    """`scripts/export_faces.py`, loaded by path: the committed emitter, not a copy."""
    spec = importlib.util.spec_from_file_location("export_faces", EXPORTER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


export = _exporter()


def _document() -> dict[str, Any]:
    """The magazine's merged style document, as the loader hands it to the contract."""
    return style_document()


def _with_face(document: dict[str, Any], *, scope: str, role: str, cut: str) -> dict[str, Any]:
    """One fixture face row and one role mapping, added to the document and nothing else."""
    document["fonts"][cut] = {
        "file": f"{cut}.woff2",
        "metrics_id": "",
        "family": "display",
        "typeface": "Fixture Face",
        "licence": "OFL-1.1",
        "bytes": 1234,
        "weight": 400,
        "opsz": None,
        "roles": [role],
        "scope": scope,
    }
    document["faces"]["roles"][scope] = {role: cut}
    return document


# --- 1. the falsifier: a face is data only -----------------------------------------------


def test_a_face_row_and_a_role_mapping_reach_the_reader_with_no_code_change() -> None:
    """The falsifier: one row + one mapping, and the reader's CSS draws the new face.

    The fixture is a *document*: the emitter, the contract and the components are the committed
    ones. If adding a face needed a Python or Svelte edit, this test could not pass by editing data.
    """
    base = export.export(Style.model_validate(_document()))
    fixture = _with_face(_document(), scope=FIXTURE_SCOPE, role="display", cut="fixture-face")
    grown = export.export(Style.model_validate(fixture))

    assert "@font-face" in grown
    assert "font-family: 'curated-fixture-face';" in grown, "the row's cut is not a family"
    assert "url('/fonts/curated/fixture-face.woff2')" in grown, "the row's file is not drawn"
    assert (
        f"--curated-face-{FIXTURE_SCOPE}-display: 'curated-fixture-face', var(--curated-fallback);"
        in grown
    ), "the role mapping is not a variable the reader can name"
    # The house hand is untouched: the fixture moved one movement's display role only.
    assert "--curated-face-body: 'curated-newsreader-400-opsz16'" in grown
    assert len(grown.splitlines()) > len(base.splitlines())


def test_a_house_remap_is_data_too_and_moves_the_role_variable() -> None:
    """The other direction: the house hand is rows, so its display role can be re-pointed."""
    document = _document()
    document["faces"]["roles"][HOUSE_SCOPE]["display"] = "fraunces-400-opsz44"
    grown = export.export(Style.model_validate(document))
    assert (
        "--curated-face-display: 'curated-fraunces-400-opsz44', var(--curated-fallback);" in grown
    )


def test_the_committed_css_is_exactly_what_the_style_exports() -> None:
    """A stale record is a second author: the file is generated, or it is not."""
    expected = export.export(load_style())
    committed = GENERATED.read_text()
    if committed != expected:
        for index, (before, after) in enumerate(
            zip(committed.splitlines(), expected.splitlines(), strict=False), start=1
        ):
            if before != after:
                pytest.fail(
                    f"curated-fonts.css:{index} is stale\n"
                    f"  committed: {before}\n  style:     {after}\n"
                    "run `uv run python scripts/export_faces.py`"
                )
        pytest.fail("curated-fonts.css is stale (a line count differs)")
    assert "--curated-face-body:" in committed


def _pins_freshness(code: int, detail: str, *, integration: bool) -> tuple[str, str]:
    """Integration/wave grades exact pin bytes; source defers the stale owned record."""
    if code == 0:
        return "fresh", detail
    if code == 1:
        if integration:
            return "stale", detail
        deferred = (
            "DEFERRED/UNKNOWN: shipped asset pins are integration/wave-owned; integration/wave "
            "must run `uv run python scripts/export_faces.py` at the clean tip"
        )
        return "deferred", f"{deferred}: {detail}"
    return "blocked", detail


def test_the_committed_pins_are_exactly_what_the_style_exports(
    record_property: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """The pin record is a generated projection, never a hand-maintained digest list."""
    assert PINS.is_file(), "shipped-assets-pins.json missing: run scripts/export_faces.py"
    code = export.main(["--check"])
    detail = capsys.readouterr().out.strip()
    state, rendered = _pins_freshness(code, detail, integration=derive_gate.integration_mode())
    if state == "deferred":
        record_property("shipped_asset_pins_freshness", "DEFERRED/UNKNOWN:integration_wave")
        print(rendered)
        assert code == 1 and "shipped-assets-pins.json" in detail and "stale" in detail
        return
    assert code == 0, f"shipped-assets-pins.json is stale: {detail}"


def test_source_mode_defers_stale_pins_as_unknown() -> None:
    stale = "frontend/static/fonts/curated/shipped-assets-pins.json is stale"
    assert _pins_freshness(1, stale, integration=False)[0] == "deferred"
    assert "DEFERRED/UNKNOWN" in _pins_freshness(1, stale, integration=False)[1]
    assert _pins_freshness(1, stale, integration=True) == ("stale", stale)
    assert _pins_freshness(0, "current", integration=True) == ("fresh", "current")
    assert _pins_freshness(2, "refused", integration=True) == ("blocked", "refused")


def test_pins_cover_every_face_licence_and_css_with_byte_digests() -> None:
    """Every face file, every face's licence and the CSS share one sorted digest record."""
    style = load_style()
    first = export.export_pins(style)
    assert first == export.export_pins(style), "the pin projection is deterministic"
    document = json.loads(first)
    assets = document["assets"]
    assert list(assets) == sorted(assets)
    css_name = ASSETS.font_css.relative_to(ROOT).as_posix()
    css = export.export(style).encode("utf-8")
    assert assets[css_name] == {
        "digest": "sha256:" + hashlib.sha256(css).hexdigest(),
        "size": len(css),
    }
    expected_names = {css_name}
    for cut, font in style.fonts.items():
        path = ASSETS.font_path(font.file)
        body = path.read_bytes()
        assert assets[font.file] == {
            "digest": "sha256:" + hashlib.sha256(body).hexdigest(),
            "size": len(body),
        }, f"cut {cut} file digest does not match bytes"
        licence_path, licence_name = ASSETS.licence_path(font.typeface)
        licence = licence_path.read_bytes()
        assert assets[licence_name] == {
            "digest": "sha256:" + hashlib.sha256(licence).hexdigest(),
            "size": len(licence),
        }, f"cut {cut} licence digest does not match bytes"
        expected_names.add(font.file)
        expected_names.add(licence_name)
    assert set(assets) == expected_names
    assert len(style.fonts) == 9 and len(assets) == 9 + 4 + 1


def _temp_assets(tmp_path: Path) -> ShippedAssets:
    assets = ShippedAssets(tmp_path)
    shutil.copytree(ASSETS.fonts_dir, assets.fonts_dir)
    shutil.copytree(ASSETS.licence_dirs[1], assets.licence_dirs[1])
    assets.font_css.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ASSETS.font_css, assets.font_css)
    return assets


def test_a_seeded_licence_byte_change_reds_pin_check_and_regeneration_is_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assets = _temp_assets(tmp_path)
    style = load_style()
    assert export.main([], root=tmp_path, style=style) == 0
    capsys.readouterr()
    assert export.main(["--check"], root=tmp_path, style=style) == 0
    capsys.readouterr()
    licence_path, _ = assets.licence_path("Fraunces")
    licence_path.write_bytes(licence_path.read_bytes() + b"x")
    code = export.main(["--check"], root=tmp_path, style=style)
    detail = capsys.readouterr().out
    assert code == 1 and "shipped-assets-pins.json" in detail and "stale" in detail
    assert export.main([], root=tmp_path, style=style) == 0
    capsys.readouterr()
    assert export.main(["--check"], root=tmp_path, style=style) == 0
    assert json.loads(assets.pins.read_text())["assets"][licence_path.name]["size"] == len(
        licence_path.read_bytes()
    )


def test_a_seeded_face_row_or_font_byte_change_reds_pin_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assets = _temp_assets(tmp_path)
    style = load_style()
    assert export.main([], root=tmp_path, style=style) == 0
    capsys.readouterr()
    document = _document()
    document["fonts"]["fraunces-400-opsz44"]["bytes"] += 1
    wrong_bytes = Style.model_validate(document)
    code = export.main(["--check"], root=tmp_path, style=wrong_bytes)
    detail = capsys.readouterr().out
    assert code == 1 and "shipped-assets-pins.json" in detail
    document = _document()
    document["fonts"]["fraunces-400-opsz44"]["sha256"] = "0" * 64
    code = export.main(["--check"], root=tmp_path, style=Style.model_validate(document))
    detail = capsys.readouterr().out
    assert code == 1 and "shipped-assets-pins.json" in detail
    font_path = assets.font_path("fraunces-400-opsz44.woff2")
    grown = font_path.read_bytes() + b"x"
    font_path.write_bytes(grown)
    document = _document()
    document["fonts"]["fraunces-400-opsz44"]["bytes"] = len(grown)
    document["fonts"]["fraunces-400-opsz44"]["sha256"] = hashlib.sha256(grown).hexdigest()
    matching = Style.model_validate(document)
    assert export.main(["--check"], root=tmp_path, style=matching) == 1
    detail = capsys.readouterr().out
    assert "shipped-assets-pins.json" in detail and "stale" in detail
    assert export.main([], root=tmp_path, style=matching) == 0
    capsys.readouterr()
    assert export.main(["--check"], root=tmp_path, style=matching) == 0


def test_shipped_asset_paths_have_one_owner() -> None:
    """Consumers and the writer read ShippedAssets; no path literal is repeated."""
    literals = (
        "frontend/static/fonts/curated",
        "frontend/static/fonts/licenses",
        "frontend/src/lib/curated/curated-fonts.css",
        "shipped-assets-pins.json",
    )

    def code_strings(source: str) -> list[str]:
        tree = ast.parse(source)
        docstrings: set[int] = set()
        for node in ast.walk(tree):
            if not isinstance(
                node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                continue
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docstrings.add(id(body[0].value))
        return [
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ]

    for relative in (
        "backend/app/services/artifact_verify.py",
        "backend/app/services/artifact_manifest.py",
        "backend/app/services/edition_bundle.py",
        "scripts/backup/assets.py",
        "scripts/export_faces.py",
    ):
        strings = code_strings((ROOT / relative).read_text(encoding="utf-8"))
        for literal in literals:
            assert not any(literal in value for value in strings), (
                f"{relative} repeats the asset path literal {literal}"
            )


# --- 2. the rows describe the files they ship --------------------------------------------


def test_every_face_row_records_the_file_it_ships() -> None:
    """The row's bytes, licence and file are facts about one asset, and they hold."""
    style = load_style()
    for cut, font in style.fonts.items():
        path = FONTS / font.file
        assert path.exists(), f"cut `{cut}` names {font.file}, which does not ship"
        assert path.stat().st_size == font.bytes, (
            f"cut `{cut}` states {font.bytes} bytes and {font.file} is "
            f"{path.stat().st_size}: re-run scripts/instance_curated_fonts.py {cut}, "
            "then fix the row"
        )
        assert font.licence, f"cut `{cut}` states no licence"
        assert font.typeface, f"cut `{cut}` states no typeface"


def test_a_movement_face_is_scoped_to_its_movement() -> None:
    """Every non-house face belongs to a movement, and the watching movement has its own."""
    style = load_style()
    scopes = {cut: font.scope for cut, font in style.fonts.items()}
    assert scopes["archivo-narrow-600"] == "watching"
    assert scopes["shippori-mincho-kana-400"] == "watching"
    assert scopes["newsreader-400-opsz16"] == HOUSE_SCOPE
    assert style.faces.roles["watching"]["native"] == "shippori-mincho-kana-400"


def test_the_native_role_never_falls_back_to_a_latin_cut() -> None:
    """The house hand states `native` as no cut, so a Japanese title never draws latin type."""
    style = load_style()
    assert face_cut(style.faces, "native") is None
    assert face_cut(style.faces, "native", "watching") == "shippori-mincho-kana-400"


# --- 3. the house hand is pinned ----------------------------------------------------------


def test_a_movement_cannot_remap_the_house_hand() -> None:
    """A style that moves `body` into a movement is refused with a structured reason."""
    style = load_style()
    roles = dict(style.faces.roles)
    roles["watching"] = {**roles["watching"], "body": "archivo-narrow-400"}
    broken = style.faces.model_copy(update={"roles": roles})
    with pytest.raises(FaceError) as raised:
        check_faces(style.fonts, broken)
    assert raised.value.reason == Reason(
        kind="faces",
        code="faces.house_hand_pinned",
        params={"scope": "watching", "role": "body", "cut": "archivo-narrow-400"},
    )
    message = str(raised.value)
    assert message.startswith("faces.house_hand_pinned: styles/magazine/faces.json: ")
    assert "faces.roles.watching.body" in message
    assert "Fix:" in message


def test_every_pinned_role_is_refused_in_every_movement_scope() -> None:
    """The refusal is not one example: no movement, no pinned role."""
    style = load_style()
    for role in PINNED_ROLES:
        roles = dict(style.faces.roles)
        roles["watching"] = {**roles["watching"], role: "archivo-narrow-400"}
        with pytest.raises(FaceError):
            check_faces(style.fonts, style.faces.model_copy(update={"roles": roles}))


def test_a_style_that_remaps_the_house_hand_does_not_load() -> None:
    """The refusal reaches the loader, so no edition composes with it."""
    document = _document()
    document["faces"]["roles"]["watching"]["furniture"] = "archivo-narrow-600"
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(document)
    assert "faces.house_hand_pinned" in str(raised.value)


def test_a_role_that_names_no_face_is_refused() -> None:
    """A mapping to a cut no row states is a page that draws nothing."""
    document = _document()
    document["faces"]["roles"]["watching"]["display"] = "no-such-cut"
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(document)
    assert "faces.unknown_face" in str(raised.value)


def test_a_role_the_face_does_not_state_is_refused() -> None:
    """A face that never says it sets a title cannot set one."""
    document = _document()
    document["faces"]["roles"]["watching"]["display"] = "archivo-narrow-400"
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(document)
    assert "faces.role_not_stated" in str(raised.value)


def test_the_house_hand_prints_only_house_faces() -> None:
    """It is the house's own type, so it never becomes a movement's face."""
    document = _document()
    document["faces"]["roles"][HOUSE_SCOPE]["display"] = "archivo-narrow-600"
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(document)
    assert "faces.face_out_of_scope" in str(raised.value)


def test_a_movement_names_its_own_face_or_the_house_hand() -> None:
    """A movement may borrow the house hand and may not wear another movement's face."""
    document = _document()
    document["faces"]["roles"]["watching"]["display"] = "fraunces-600-opsz44"
    borrowed = Style.model_validate(document)
    assert face_cut(borrowed.faces, "display", "watching") == "fraunces-600-opsz44"

    document = _document()
    document["faces"]["roles"]["news"] = {"display": "archivo-narrow-600"}
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(document)
    assert "faces.face_out_of_scope" in str(raised.value)


def test_the_house_hand_states_every_role() -> None:
    """A page always resolves a role, so the house scope states one answer per role."""
    style = load_style()
    assert style.faces.role_names == HOUSE_FACE_ROLES
    assert set(style.faces.roles[HOUSE_SCOPE]) == set(style.faces.role_names)
    document = _document()
    del document["faces"]["roles"][HOUSE_SCOPE]["numeral"]
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(document)
    assert "faces.role_unmapped" in str(raised.value)


# --- 4. an unmeasured face loads, and never prints ----------------------------------------


def test_an_unmeasured_face_loads_and_a_type_role_that_prints_it_is_refused() -> None:
    """`metrics_id: ""` means declared, not measured: no line may be counted in it."""
    document = _document()
    document["fonts"]["unmeasured-face"] = {
        "file": "unmeasured-face.woff2",
        "metrics_id": "",
        "family": "display",
        "typeface": "Fixture Face",
        "licence": "OFL-1.1",
        "bytes": 1,
        "roles": ["billing"],
        "scope": HOUSE_SCOPE,
    }
    style = Style.model_validate(document)
    assert style.fonts["unmeasured-face"].metrics_id == ""
    printed = style.model_copy(
        update={
            "types": {
                **style.types,
                "body": style.types["body"].model_copy(update={"cut": "unmeasured-face"}),
            }
        }
    )
    with pytest.raises(ContractError) as raised:
        check_style_fonts(printed)
    assert "has no metrics id" in str(raised.value)


# --- 5. the mood contract ----------------------------------------------------------------


def test_the_neutral_mood_is_the_default_every_shape_can_read() -> None:
    """A style with no mood row is the paper the engine prints today."""
    mood = Mood()
    assert mood.saturation == mood.density == mood.playfulness == NEUTRAL_PARAMETER
    assert mood.is_neutral
    assert mood.reason() == Reason(
        kind="mood",
        code=NEUTRAL_CODE,
        params=dict.fromkeys(("saturation", "density", "playfulness"), NEUTRAL_PARAMETER),
    )


def test_the_magazine_states_the_neutral_row() -> None:
    """The row is data, so a reader sees the parameters before anything measures the day."""
    style = load_style()
    assert style.mood.is_neutral
    assert style.mood.code == "mood.neutral"


def test_a_parameter_outside_its_bounds_is_refused() -> None:
    """A parameter is a bounded number: the shape that reads it needs no range check."""
    for parameter in ("saturation", "density", "playfulness"):
        for value in (-0.1, 1.1):
            with pytest.raises(ValidationError):
                Mood.model_validate({parameter: value})


def test_a_day_can_state_a_loud_mood_and_its_reason_carries_the_numbers() -> None:
    """A measured day states other numbers, and the reason states them back."""
    mood = Mood.model_validate(
        {"saturation": 0.9, "density": 0.8, "playfulness": 1.0, "code": "mood.premiere"}
    )
    assert not mood.is_neutral
    reason = mood.reason()
    assert reason.kind == "mood" and reason.code == "mood.premiere"
    assert reason.params["playfulness"] == 1.0


def test_the_committed_face_role_wire_matches_the_style_rows() -> None:
    """The reader's FaceRole union and page role list are generated from faces.role_names."""
    wire = ROOT / "frontend/src/lib/curated/faces-wire.ts"
    assert wire.read_text() == export.export_wire(load_style())
    assert "PAGE_FACE_ROLES" in wire.read_text()


def test_a_face_role_is_data_and_an_undeclared_role_refuses_with_fix() -> None:
    """A style adds a face role by extending role_names, its font rows and its mapping."""
    document = _document()
    document["faces"]["role_names"].append("caption")
    document["fonts"]["fraunces-600-opsz44"]["roles"].append("caption")
    document["faces"]["roles"][HOUSE_SCOPE]["caption"] = "fraunces-600-opsz44"
    style = Style.model_validate(document)
    assert "--curated-face-caption:" in export.export(style)
    wire = export.export_wire(style)
    assert '"caption"' in wire.split("PAGE_FACE_ROLES")[1]
    bad = _document()
    bad["faces"]["roles"]["watching"]["caption"] = "archivo-narrow-600"
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(bad)
    message = str(raised.value)
    assert "faces.role_unknown" in message
    assert "caption" in message
    assert "Fix:" in message
