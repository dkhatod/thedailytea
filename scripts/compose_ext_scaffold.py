"""Checked pack recipes, scaffolding, example drift and docs drift behind scripts/compose_ext.py."""

# ruff: noqa: E402

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "backend")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.style_packs import check_house_ids

RECIPE_DIR = ROOT / "scripts" / "compose_ext_recipe" / "desk"
STYLE_RECIPE_DIR = ROOT / "scripts" / "compose_ext_recipe" / "style"
SECTION_EXAMPLES = (
    ("record_room", "release-led", "plate_hero"),
    ("night_out", "essay-led", "essay_lead"),
)
RECIPE_BASE_STYLE = "magazine"
EXAMPLE_DIR = ROOT / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_desk"
STYLE_EXAMPLE_DIR = ROOT / "backend" / "tests" / "fixtures" / "compose_packs" / "recipe_style"
DOCS = ROOT / "docs" / "composition-packs.md"
PACK_ID = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
DEMO_ID = "recipe_desk"
DEMO_NAME = "Recipe Desk"
STYLE_DEMO_ID = "recipe_style"
STYLE_DEMO_NAME = "Recipe Style"
DEMO_OWNER = "Edition/Compiler"
DOC_MARKERS = (
    "scripts/compose_ext.py",
    "scripts/compose_ext_recipe/desk",
    "scripts/compose_ext_recipe/style",
    "backend/tests/fixtures/compose_packs/recipe_desk",
    "backend/tests/fixtures/compose_packs/recipe_style",
    "backend/app/curated/packs/essays",
    "backend/app/curated/packs/longform",
    "backend/app/curated/packs/evening_paper",
    "backend/app/curated/packs/record_room",
    "backend/app/curated/packs/night_out",
    "docs/procedural-sections.md",
    "make compose-ext",
    "new section",
    "copy an installed section pack",
    "frontend/node_modules/playwright",
    "--bundle",
    "--render",
)
DOC_CODES = (
    "id_dir_mismatch",
    "schema_version_mismatch",
    "docs_drift",
    "example_drift",
    "font_metrics_missing",
    "forbidden_core_name",
    "hand_mirror",
    "id_house_vocabulary",
    "style_tokens_missing",
    "token_override_unknown",
    "token_override_refused",
    "token_override_shape",
    "token_override_invalid",
    "pack_frame_absent",
    "pack_page_unfit",
    "render_broken_picture",
    "render_page_missing",
    "render_error",
    "section_contract_invalid",
    "section_preview_invalid",
    "day_unsupported",
    "preview_refused",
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


def section_refusal(pack_id: str) -> str:
    shown = pack_id if PACK_ID.match(pack_id) else "<id>"
    lines = [
        "kind 'section' has no checked recipe and no section generator is planned.",
        *(
            f"  path: backend/app/curated/packs/{name} ({mode}, {form})"
            for name, mode, form in SECTION_EXAMPLES
        ),
        f"  fix: copy an installed section pack folder to backend/app/curated/packs/{shown}/ "
        "and edit only its data files (pack.json, section.json, preview.json, words.json, "
        "README.md); no core/engine edits.",
        f'  check: make compose-ext ARGS="check {shown}"',
        f'  preview: make compose-ext ARGS="preview {shown}"',
        "  limits: preview composes the preview.json fixture only; --day is refused as "
        "day_unsupported. --render needs npm and frontend/node_modules/playwright "
        "(run npm ci in frontend); use --bundle <dir> to write station plans without drawing.",
    ]
    return "\n".join(lines)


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
    pack_id: str,
    *,
    name: str | None = None,
    owner: str = DEMO_OWNER,
    recipe_dir: Path | None = None,
    kind: str = "desk",
) -> dict[str, str]:
    if kind == "section":
        raise ExtError("bad_kind", section_refusal(pack_id), 1)
    if kind not in ("desk", "style"):
        raise ExtError("bad_kind", f"kind {kind!r} has no checked recipe", 1)
    pack_id, title = validate_name(pack_id, name)
    collision = check_house_ids(RECIPE_BASE_STYLE, [("pack id", pack_id)])
    if collision is not None:
        raise ExtError(collision.code, f"{collision.message} Fix: {collision.fix}", 1)
    if not owner.strip() or not owner.isprintable() or "\n" in owner:
        raise ExtError("bad_owner", f"owner {owner!r} is not printable single-line text", 1)
    if recipe_dir is None:
        recipe_dir = RECIPE_DIR if kind == "desk" else STYLE_RECIPE_DIR
    if not recipe_dir.is_dir():
        raise ExtError("missing_recipe", f"recipe folder {recipe_dir} is missing", 2)
    sentence = f"{title} prints articles of ten minutes or more on a one-page briefing desk."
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
    if kind == "section":
        raise ExtError("bad_kind", section_refusal(pack_id), 1)
    if kind not in ("desk", "style"):
        raise ExtError("bad_kind", f"kind {kind!r} has no checked recipe; use desk or style", 1)
    if not PACK_ID.match(pack_id):
        raise ExtError("bad_id", f"id {pack_id!r} must match {PACK_ID.pattern}", 1)
    if directory.resolve() == ROOT.resolve():
        raise ExtError("bad_destination", "the repository root is never scaffolded into", 1)
    target = directory / pack_id
    if target.exists():
        raise ExtError("target_exists", f"{target} already exists; scaffolding never overwrites", 1)
    files = render_recipe(pack_id, name=name, owner=owner, kind=kind)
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


def check_example(
    *,
    recipe_dir: Path | None = None,
    example_dir: Path | None = None,
    root: Path = ROOT,
    kind: str = "desk",
) -> list[Finding]:
    if kind == "section":
        raise ExtError("bad_kind", section_refusal("<id>"), 1)
    if kind not in ("desk", "style"):
        raise ExtError("bad_kind", f"kind {kind!r} has no checked recipe", 1)
    if recipe_dir is None:
        recipe_dir = RECIPE_DIR if kind == "desk" else STYLE_RECIPE_DIR
    if example_dir is None:
        example_dir = EXAMPLE_DIR if kind == "desk" else STYLE_EXAMPLE_DIR
    demo_id = DEMO_ID if kind == "desk" else STYLE_DEMO_ID
    demo_name = DEMO_NAME if kind == "desk" else STYLE_DEMO_NAME
    command = (
        f"uv run python scripts/compose_ext.py new {kind} {demo_id} "
        f'--dir {display(root, example_dir.parent)} --name "{demo_name}" '
        f"--owner {DEMO_OWNER}"
    )
    if not recipe_dir.is_dir():
        return [
            finding(
                "missing_recipe",
                display(root, recipe_dir),
                f"the {kind} recipe folder is missing",
                f"Restore scripts/compose_ext_recipe/{kind} from version control.",
            )
        ]
    try:
        expected = render_recipe(
            demo_id,
            name=demo_name,
            owner=DEMO_OWNER,
            recipe_dir=recipe_dir,
            kind=kind,
        )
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
                f"Run: {command}",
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
                f"Delete {display(root, example_dir)} and run: {command}",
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
