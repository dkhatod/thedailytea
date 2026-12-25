"""The pack contract checks, recipe render and scaffold behind scripts/compose_ext.py."""

# ruff: noqa: E402

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
import sys

for _p in (str(ROOT), str(ROOT / "backend")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import compose_ext_names  # pyrefly: ignore[missing-import]
from compose_ext_section import section_findings  # pyrefly: ignore[missing-import]
from pydantic import ValidationError

from app.curated.contracts import block_rows
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.pack import DEFAULT_CHECKS, PackError
from app.curated.contracts.rules import (
    ContractError,
    check_style_body_kinds,
    check_style_fonts,
    check_style_sections,
)
from app.curated.contracts.style import Style
from app.curated.editor import PRESETS
from app.curated.style_packs import (
    STYLES,
    check_house_ids,
    pack_paths,
    pack_style,
    read_pack,
)

RECIPE_DIR = ROOT / "scripts" / "compose_ext_recipe" / "desk"
RECIPE_BASE_STYLE = "magazine"
EXAMPLE_DIR = ROOT / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_desk"
DOCS = ROOT / "docs" / "composition-packs.md"
PACK_ID = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
DEMO_ID = "recipe_desk"
DEMO_NAME = "Recipe Desk"
DEMO_OWNER = "Edition/Compiler"
FIXTURE_FACTS = ROOT / "backend" / "tests" / "curated_fixture" / "facts.json"
DOC_MARKERS = (
    "scripts/compose_ext.py",
    "scripts/compose_ext_recipe/desk",
    "backend/tests/fixtures/compose_packs/recipe_desk",
    "backend/app/curated/packs/essays",
    "backend/app/curated/packs/longform",
    "backend/app/curated/packs/record_room",
    "backend/app/curated/packs/night_out",
    "docs/procedural-sections.md",
    "make compose-ext",
    "--bundle",
    "--render",
)
DOC_CODES = (
    "id_dir_mismatch",
    "schema_version_mismatch",
    "docs_drift",
    "example_drift",
    "forbidden_core_name",
    "hand_mirror",
    "id_house_vocabulary",
    "pack_frame_absent",
    "pack_page_unfit",
    "render_broken_picture",
    "render_page_missing",
    "render_error",
    "section_contract_invalid",
    "section_preview_invalid",
    "day_unsupported",
)


@dataclass(frozen=True)
class Finding:
    code: str
    path: str
    message: str
    fix: str

    def render(self) -> str:
        return f"{self.path}: {self.code}: {self.message}\n  fix: {self.fix}"


class ExtError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def finding(code: str, path: str, message: str, fix: str) -> Finding:
    return Finding(code, path, message, fix)


def display(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def inside(path: str) -> str | None:
    pure = PurePosixPath(path)
    if pure.is_absolute() or ".." in pure.parts or not pure.parts:
        return None
    return pure.as_posix()


def validate_name(pack_id: str, name: str | None) -> tuple[str, str]:
    if not PACK_ID.match(pack_id):
        raise ExtError("bad_id", f"id {pack_id!r} must match {PACK_ID.pattern}", 1)
    title = (name if name is not None else pack_id.replace("_", " ").title()).strip()
    if (
        not title
        or len(title) > 80
        or any(ch in title for ch in ('"', "\\", "\n", "\r"))
        or not title.isprintable()
    ):
        raise ExtError("bad_name", f"name {title!r} is not printable single-line text", 1)
    return pack_id, title


def render_recipe(
    pack_id: str, *, name: str | None = None, owner: str = DEMO_OWNER, recipe_dir: Path = RECIPE_DIR
) -> dict[str, str]:
    pack_id, title = validate_name(pack_id, name)
    collision = check_house_ids(RECIPE_BASE_STYLE, [("pack id", pack_id)])
    if collision is not None:
        raise ExtError(collision.code, f"{collision.message} Fix: {collision.fix}", 1)
    if not owner.strip() or not owner.isprintable() or "\n" in owner:
        raise ExtError("bad_owner", f"owner {owner!r} is not printable single-line text", 1)
    if not recipe_dir.is_dir():
        raise ExtError("missing_recipe", f"recipe folder {recipe_dir} is missing", 2)
    sentence = f"{title} prints the long articles this paper gives room to."
    rendered: dict[str, str] = {}
    for source in sorted(recipe_dir.glob("*.tmpl")):
        target = source.name.removesuffix(".tmpl")
        text = source.read_text(encoding="utf-8")
        for old, new in (
            ("__ID__", pack_id),
            ("__NAME__", title),
            ("__OWNER__", owner.strip()),
            ("__SENTENCE__", sentence),
            ("__SCHEMA_VERSION__", SCHEMA_VERSION),
        ):
            text = text.replace(old, new)
        rendered[target] = text
    if not rendered:
        raise ExtError("missing_recipe", f"recipe folder {recipe_dir} contains no *.tmpl files", 2)
    return rendered


def scaffold(
    kind: str,
    pack_id: str,
    *,
    directory: Path,
    name: str | None = None,
    owner: str = DEMO_OWNER,
) -> Path:
    if kind != "desk":
        raise ExtError("bad_kind", f"kind {kind!r} has no checked recipe", 1)
    if not PACK_ID.match(pack_id):
        raise ExtError("bad_id", f"id {pack_id!r} must match {PACK_ID.pattern}", 1)
    if directory.resolve() == ROOT.resolve():
        raise ExtError("bad_destination", "the repository root is never scaffolded into", 1)
    target = directory / pack_id
    if target.exists():
        raise ExtError("target_exists", f"{target} already exists; scaffolding never overwrites", 1)
    files = render_recipe(pack_id, name=name, owner=owner)
    directory.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=f".{pack_id}.", dir=directory))
    try:
        for relative, text in files.items():
            destination = temporary / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(text, encoding="utf-8")
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return target


def fixture_file_ok(value: Any, style: Style) -> tuple[bool, str]:
    if not isinstance(value, dict):
        return False, "preview fixture is not a JSON object"
    expected = {"fixture", "date", "preset", "frames"}
    if set(value) != expected:
        return False, f"preview fixture keys must be {sorted(expected)}"
    if value.get("fixture") != "curated_fixture":
        return False, 'preview.fixture must be "curated_fixture"'
    try:
        date.fromisoformat(str(value.get("date")))
    except ValueError:
        return False, "preview.date must be an ISO date (YYYY-MM-DD)"
    if value.get("preset") not in PRESETS:
        return False, f"preview.preset must be one of: {', '.join(sorted(PRESETS))}"
    frames = value.get("frames")
    known = {frame.frame_id for frame in style.frames}
    if (
        not isinstance(frames, list)
        or not frames
        or any(not isinstance(one, str) or one not in known for one in frames)
        or len(set(frames)) != len(frames)
    ):
        return False, f"preview.frames must be distinct frame ids in {sorted(known)}"
    return True, ""


def read_preview(pack_dir: Path, manifest: Any, style: Style) -> tuple[dict[str, Any], str]:
    relative = inside(manifest.preview)
    if relative is None:
        return {}, "preview path leaves the pack folder"
    path = pack_dir / relative
    if not path.is_file():
        return {}, f"missing preview fixture {relative}"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return {}, f"preview fixture is not JSON: {error}"
    ok, why = fixture_file_ok(value, style)
    return (value, "") if ok else ({}, why)


def provided_desks(manifest: Any, style: Style) -> tuple[list[str], list[str]]:
    names: list[str] = []
    errors: list[str] = []
    for capability in manifest.provides:
        kind, separator, name = capability.partition(":")
        if not separator or not name:
            errors.append(f"provides {capability!r} must be <kind>:<id>")
            continue
        if manifest.kind == "section":
            if kind != "section" or name != manifest.id:
                errors.append(
                    f"provides {capability!r} must name section:{manifest.id} for a section pack"
                )
            else:
                names.append(name)
            continue
        if kind != "desk":
            errors.append(f"provides {capability!r} must be desk:<id> for a desk pack")
        elif style.desk_row(name) is None:
            errors.append(f"provides {capability!r} names no desk row in the loaded style")
        else:
            names.append(name)
    expected = f"style:{manifest.base_style}@{manifest.schema_version}"
    for requirement in manifest.requires:
        if not requirement.startswith("style:") or requirement != expected:
            errors.append(f"requires {requirement!r} is unsupported; this pack needs {expected!r}")
    return names, errors


def _read_manifest(pack_dir: Path, shown: str) -> tuple[Any, list[Finding]]:
    try:
        manifest, _row_bytes, _rows = read_pack(pack_dir)
        return manifest, []
    except PackError as error:
        return None, [finding(error.code, shown, error.message, error.fix)]
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(one) for one in first.get("loc", ())) or "manifest"
        return None, [
            finding(
                "bad_manifest",
                shown,
                f"pack.json:{where}: {first.get('msg')}",
                "Fix pack.json to backend/app/curated/contracts/pack.py::PackManifest.",
            )
        ]


def _check_style(pack_dir: Path, manifest: Any, shown: str) -> tuple[Style | None, list[Finding]]:
    findings: list[Finding] = []
    try:
        style = pack_style(pack_dir)
    except PackError as error:
        return None, [finding(error.code, shown, error.message, error.fix)]
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(one) for one in first.get("loc", ())) or "style"
        return None, [
            finding(
                "style_invalid",
                shown,
                f"{where}: {first.get('msg')}",
                "Fix the pack row named above; the house Style contract refused it before compose.",
            )
        ]
    except (ValueError, FileNotFoundError) as error:
        return None, [
            finding(
                "style_invalid",
                shown,
                str(error),
                "Fix the pack row or base style named above; see docs/style-authoring.md.",
            )
        ]
    for check in (check_style_fonts, check_style_body_kinds, check_style_sections):
        try:
            check(style)
        except ContractError as error:
            findings.append(
                finding(
                    "style_invalid",
                    shown,
                    str(error),
                    "Fix the pack row or face/block/section it names; "
                    "the house loaders own the shape.",
                )
            )
    for reason in block_rows.check(style):
        findings.append(
            finding(
                "block_contract",
                shown,
                f"{reason.kind} {reason.code} {dict(reason.params)}",
                "Fix the block row named in the pack; the reader draws only declared primitives.",
            )
        )
    return style, findings


def _check_assets(
    pack_dir: Path, manifest: Any, style: Style | None, shown: str, root: Path
) -> list[Finding]:
    findings: list[Finding] = []
    if style is not None:
        for cut in manifest.fonts:
            font = style.fonts.get(cut)
            if font is None:
                findings.append(
                    finding(
                        "missing_font",
                        shown,
                        f"manifest fonts names {cut!r}, which the loaded style does not state",
                        "Name a cut in the style's fonts rows or remove it from manifest fonts.",
                    )
                )
            elif not (root / "frontend" / "static" / "fonts" / "curated" / font.file).is_file():
                findings.append(
                    finding(
                        "missing_font",
                        shown,
                        f"font {cut!r} names {font.file}, which does not ship",
                        "Ship the woff2 under frontend/static/fonts/curated and pin its bytes.",
                    )
                )
    for asset in manifest.assets:
        relative = inside(asset.path)
        if relative is None:
            findings.append(
                finding(
                    "asset_path",
                    shown,
                    f"asset {asset.path!r} leaves the pack folder",
                    "Use a relative path inside the pack folder.",
                )
            )
            continue
        path = pack_dir / relative
        if not path.is_file():
            findings.append(
                finding(
                    "missing_asset",
                    shown,
                    f"asset {relative} does not exist",
                    f"Add {relative} beside pack.json or remove it from manifest assets.",
                )
            )
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != asset.sha256:
            findings.append(
                finding(
                    "asset_digest_mismatch",
                    shown,
                    f"asset {relative} is {digest}, manifest pins {asset.sha256}",
                    f"Update the asset sha256 in pack.json to {digest} after reviewing the file.",
                )
            )
        if path.suffix in {".woff2", ".ttf", ".otf"} and not asset.licence.strip():
            findings.append(
                finding(
                    "missing_licence",
                    shown,
                    f"font asset {relative} states no licence",
                    "State the font's licence in the asset row beside its sha256.",
                )
            )
    for licence in manifest.licences:
        relative = inside(licence)
        if relative is None or not (pack_dir / relative).is_file():
            findings.append(
                finding(
                    "missing_licence",
                    shown,
                    f"licence {licence!r} is missing from the pack folder",
                    "Ship the licence text beside the rows and list its relative path.",
                )
            )
    return findings


def _check_docs_preview(
    pack_dir: Path, manifest: Any, style: Style | None, shown: str, root: Path
) -> list[Finding]:
    findings: list[Finding] = []
    relative_docs = inside(manifest.docs)
    docs_path = pack_dir / relative_docs if relative_docs is not None else None
    if docs_path is None or not docs_path.is_file():
        findings.append(
            finding(
                "missing_docs",
                shown,
                f"self-doc {manifest.docs!r} is missing from the pack folder",
                "Add a README.md naming the pack id, its rows and the compose-ext commands.",
            )
        )
    else:
        text = docs_path.read_text(encoding="utf-8")
        if manifest.id not in text or "compose-ext" not in text:
            findings.append(
                finding(
                    "docs_drift",
                    shown,
                    f"self-doc {manifest.docs} does not name {manifest.id!r} and compose-ext",
                    f"Update {manifest.docs} to state the pack id and the check/preview commands.",
                )
            )
    if style is not None and manifest.kind != "section":
        _value, why = read_preview(pack_dir, manifest, style)
        if why:
            findings.append(
                finding(
                    "preview_invalid",
                    shown,
                    why,
                    "Use preview.json {fixture, date, preset, frames} with curated_fixture, "
                    "an ISO date, a known preset and the style's frame ids.",
                )
            )
        elif not FIXTURE_FACTS.is_file():
            findings.append(
                finding(
                    "preview_fixture_missing",
                    shown,
                    f"curated fixture facts are absent at {display(root, FIXTURE_FACTS)}",
                    "Restore backend/tests/curated_fixture/facts.json from version control.",
                )
            )
    return findings


def _check_names(pack_dir: Path, manifest: Any, desks: Sequence[str], root: Path) -> list[Finding]:
    findings: list[Finding] = []
    names = [manifest.id, *desks]
    for path, number, line in compose_ext_names.mentioning(
        compose_ext_names.core_files(root), names
    ):
        findings.append(
            finding(
                "forbidden_core_name",
                f"{display(root, path)}:{number}",
                f"core code names a pack/desk id: {line}",
                "Move the behaviour into the pack's style rows; core code names no pack or desk "
                "id. If the id is a base style word, choose a unique pack id instead.",
            )
        )
    for path, number, line in compose_ext_names.mentioning(
        compose_ext_names.frontend_files(root), names
    ):
        findings.append(
            finding(
                "hand_mirror",
                f"{display(root, path)}:{number}",
                f"frontend code hand-mirrors the pack row: {line}",
                "Serve pack rows from style data or a generated export; delete the hand mirror.",
            )
        )
    for path in sorted(pack_dir.rglob("*")):
        if path.is_file() and path.suffix in {".py", ".ts", ".js", ".svelte", ".css"}:
            findings.append(
                finding(
                    "hand_mirror",
                    display(root, path),
                    f"pack ships code file {path.name}; data-first packs carry JSON rows only",
                    "Remove the code file; layout-form code packs are deferred "
                    "until a second real need.",
                )
            )
    return findings


def check_pack(pack_dir: Path, *, root: Path = ROOT) -> tuple[list[Finding], Style | None]:
    shown = display(root, pack_dir)
    manifest, findings = _read_manifest(pack_dir, shown)
    if manifest is None:
        return findings, None
    if manifest.id != pack_dir.name:
        findings.append(
            finding(
                "id_dir_mismatch",
                shown,
                f"manifest id {manifest.id!r} does not match folder {pack_dir.name!r}",
                f"Rename the folder to {manifest.id!r} or set id in pack.json "
                f"to {pack_dir.name!r}.",
            )
        )
    if manifest.owner.strip().casefold() in {"", "unassigned", "todo", "owner", "tbd"}:
        findings.append(
            finding(
                "owner_missing",
                shown,
                f"manifest owner {manifest.owner!r} names no accountable owner",
                "Name the team or person that answers for this pack in pack.json owner.",
            )
        )
    if not (STYLES / manifest.base_style).is_dir():
        findings.append(
            finding(
                "base_style_missing",
                shown,
                f"base style {manifest.base_style!r} has no directory under "
                "backend/app/curated/styles",
                "Set base_style to an existing style directory, e.g. magazine.",
            )
        )
        return findings, None
    required_checks = set(DEFAULT_CHECKS) - set(manifest.checks)
    if required_checks:
        findings.append(
            finding(
                "checks_incomplete",
                shown,
                f"manifest checks omits {', '.join(sorted(required_checks))}",
                "List every expected check from app.curated.contracts.pack.DEFAULT_CHECKS.",
            )
        )
    style, style_findings = _check_style(pack_dir, manifest, shown)
    findings.extend(style_findings)
    desks: list[str] = []
    if style is not None:
        desks, capability_errors = provided_desks(manifest, style)
        for message in capability_errors:
            findings.append(
                finding(
                    "capability_unknown",
                    shown,
                    message,
                    "Provide desk:<added-desk-id> for a desk pack or section:<id> for a "
                    f"section pack, and require style:{manifest.base_style}@{SCHEMA_VERSION}.",
                )
            )
    if manifest.kind == "section":
        for code, path, message, fix in section_findings(pack_dir, manifest, style, shown):
            findings.append(finding(code, path, message, fix))
    findings.extend(_check_assets(pack_dir, manifest, style, shown, root))
    findings.extend(_check_docs_preview(pack_dir, manifest, style, shown, root))
    findings.extend(_check_names(pack_dir, manifest, desks, root))
    return findings, style


def check_example(
    *, recipe_dir: Path = RECIPE_DIR, example_dir: Path = EXAMPLE_DIR, root: Path = ROOT
) -> list[Finding]:
    if not recipe_dir.is_dir():
        return [
            finding(
                "missing_recipe",
                display(root, recipe_dir),
                "the desk recipe folder is missing",
                "Restore scripts/compose_ext_recipe/desk from version control.",
            )
        ]
    try:
        expected = render_recipe(DEMO_ID, name=DEMO_NAME, owner=DEMO_OWNER, recipe_dir=recipe_dir)
    except ExtError as error:
        return [
            finding(
                error.code,
                display(root, recipe_dir),
                error.message,
                "Restore the recipe templates.",
            )
        ]
    if not example_dir.is_dir():
        return [
            finding(
                "example_drift",
                display(root, example_dir),
                "the generated recipe example folder is missing",
                f"Run: uv run python scripts/compose_ext.py new desk {DEMO_ID} "
                f'--dir {display(root, example_dir.parent)} --name "{DEMO_NAME}" '
                f"--owner {DEMO_OWNER}",
            )
        ]
    committed = {
        path.relative_to(example_dir).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(example_dir.rglob("*"))
        if path.is_file()
    }
    findings: list[Finding] = []
    missing = sorted(set(expected) - set(committed))
    extra = sorted(set(committed) - set(expected))
    drift = sorted(
        name for name in set(expected) & set(committed) if expected[name] != committed[name]
    )
    if missing or extra or drift:
        detail = []
        if missing:
            detail.append("missing " + ", ".join(missing))
        if extra:
            detail.append("extra " + ", ".join(extra))
        if drift:
            detail.append("differs " + ", ".join(drift))
        findings.append(
            finding(
                "example_drift",
                display(root, example_dir),
                "recipe and committed example disagree: " + "; ".join(detail),
                f"Delete {display(root, example_dir)} and run: "
                f"uv run python scripts/compose_ext.py new desk {DEMO_ID} "
                f'--dir {display(root, example_dir.parent)} --name "{DEMO_NAME}" '
                f"--owner {DEMO_OWNER}",
            )
        )
    return findings


def check_docs(*, docs_path: Path = DOCS, root: Path = ROOT) -> list[Finding]:
    if not docs_path.is_file():
        return [
            finding(
                "docs_drift",
                display(root, docs_path),
                "docs/composition-packs.md is missing",
                "Restore the pack front-door documentation with the command and path markers.",
            )
        ]
    text = docs_path.read_text(encoding="utf-8")
    missing = [marker for marker in (*DOC_MARKERS, *DOC_CODES) if marker not in text]
    if missing:
        return [
            finding(
                "docs_drift",
                display(root, docs_path),
                f"docs/composition-packs.md omits markers: {', '.join(missing)}",
                "Update docs/composition-packs.md: name scripts/compose_ext.py, "
                "the recipe, example, installed packs, make compose-ext and every finding code.",
            )
        ]
    return []


def check_targets(
    targets: Sequence[str],
    *,
    packs_dir: Path = ROOT / "backend" / "app" / "curated" / "packs",
    root: Path = ROOT,
) -> list[Finding]:
    paths: list[Path] = []
    if not targets:
        paths = list(pack_paths(packs_dir))
    else:
        for target in targets:
            candidate = Path(target)
            if candidate.is_dir():
                paths.append(candidate)
            elif (packs_dir / target).is_dir():
                paths.append(packs_dir / target)
            else:
                raise ExtError("pack_not_found", f"no pack folder or installed id {target!r}", 2)
    findings: list[Finding] = []
    for path in paths:
        found, _style = check_pack(path, root=root)
        findings.extend(found)
    findings.extend(check_example(root=root))
    findings.extend(check_docs(root=root))
    return findings
