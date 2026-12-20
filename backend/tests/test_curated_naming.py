"""Placement rules for the curated engine: stems, private core names, and stage rows.

Three facts about `backend/app/curated/` are cheap to hold now and silent when lost:

- **one stem, one stage at a time**: a new duplicate module basename means a reader cannot tell
  from a traceback or an import line which stage owns the role. The table below is a ratchet — a
  new duplicate reds, and a removal lowers the list in the same commit.
- **stages do not import private names from `app.core`**: `flow/accent.py` reaches three
  underscore helpers from `app.core.picture_quality` today. The exception is named, and the count
  may only fall; a new private edge reds. Public name imports stay allowed (the flow contract with
  its three named ignores owns the `app.core` boundary in `pyproject.toml`).
- **every stage is in the layers table or the named baseline**: the stages a reader has to be
  routed through (`flow`, `contracts`, `facts`) have a `CONTEXT.md` row in
  `docs/agent-context/README.md`; the remaining four are the baseline a new stage cannot join
  without a row and a context file.

What it cannot see: whether a name describes the role it plays, or whether two stages *should*
share a concept. This is placement and dependency hygiene, not style; it pairs with the
import-linter contracts in `pyproject.toml`, which own the dependency boundaries.
"""

from __future__ import annotations

import ast
import sys
import tomllib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CURATED = ROOT / "backend" / "app" / "curated"
INDEX = ROOT / "docs" / "agent-context" / "README.md"
PYPROJECT = ROOT / "pyproject.toml"

#: The curated contracts `pyproject.toml` must keep, by name (the editor contract was renamed in
#: the scaffolding lane: it reads facts and contracts, not the contracts alone).
REQUIRED_CURATED_CONTRACTS = {
    "The curated engine imports no app layer",
    "The curated editor imports facts and contracts only",
    "The curated flow pours with the typesetter only",
}

# why: probes/ and runtime/ are not engine stages · backend/tests/test_curated_naming.py
STAGES = ("contracts", "facts", "editor", "typeset", "flow", "critic", "styles")
NON_STAGE_DIRS = {"probes", "runtime"}

#: Duplicate module stems inside `backend/app/curated/` measured 2026-12-17. Shrink-only: a
#: removal lowers this table in the same commit; a new duplicate needs a rename instead of a row.
ALLOWED_DUPLICATE_STEMS: dict[str, int] = {
    "band": 2,
    "base": 2,
    "blocks": 2,
    "board": 2,
    "cover": 2,
    "desks": 2,
    "errors": 2,
    "form": 2,
    "form_marks": 2,
    "lead": 2,
    "ledger": 2,
    "pages": 2,
    "picture": 2,
    "pictures": 2,
    "renditions": 2,
    "rhythm": 2,
    "sections": 2,
    "shapes": 2,
    "titles": 2,
    "types": 2,
    "variety": 2,
    "words": 2,
}

#: Private `app.core` names a stage imports today: stage, module, names. Shrink-only.
ALLOWED_PRIVATE_CORE: dict[tuple[str, str], tuple[str, ...]] = {
    ("flow/accent.py", "app.core.picture_quality"): ("_contrast_hex", "_hex_rgb", "_oklch"),
}

#: Stages with no `CONTEXT.md` row in the layers table yet (the three most-confused stages got
#: one first). A new stage cannot join this baseline; removing one lowers it.
UNROWED_STAGES = {"editor", "typeset", "critic", "styles"}


def _stage_files(stage: str) -> list[Path]:
    return sorted(
        path
        for path in (CURATED / stage).rglob("*.py")
        if "__pycache__" not in path.parts and path.name != "__init__.py"
    )


def _duplicate_stems(root: Path = CURATED) -> dict[str, list[str]]:
    """stem -> relative paths, for every module stem used more than once under `root`."""
    owner: dict[str, list[str]] = {}
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts or path.name == "__init__.py":
            continue
        owner.setdefault(path.stem, []).append(path.relative_to(root).as_posix())
    return {stem: where for stem, where in owner.items() if len(where) >= 2}


def _layers_table_rows() -> list[str]:
    """The layer column of `docs/agent-context/README.md` `## Layers`."""
    text = INDEX.read_text(encoding="utf-8")
    section = text.split("## Layers", 1)[1].split("\n## ", 1)[0]
    rows: list[str] = []
    for line in section.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2 or set(cells[0]) <= {"-", ":"} or cells[0].lower().startswith("layer"):
            continue
        token = cells[0].strip("`")
        rows.append(token)
    return rows


def test_the_curated_contracts_are_named_in_pyproject() -> None:
    config = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    names = {row["name"] for row in config["tool"]["importlinter"]["contracts"]}
    missing = sorted(REQUIRED_CURATED_CONTRACTS - names)
    assert not missing, f"curated contracts missing from pyproject.toml: {missing}"


def test_duplicate_module_stems_are_a_shrink_only_ratchet() -> None:
    measured = {stem: len(where) for stem, where in _duplicate_stems().items()}
    grown = {
        stem: (ALLOWED_DUPLICATE_STEMS.get(stem), count)
        for stem, count in measured.items()
        if count > ALLOWED_DUPLICATE_STEMS.get(stem, 1)
    }
    assert not grown, (
        f"a new duplicate module stem arrived in backend/app/curated/: {grown} "
        "(allowed, measured). Qualify the new file or rename it — do not raise the allow-list."
    )
    fell = {
        stem: (ALLOWED_DUPLICATE_STEMS[stem], measured.get(stem, 0))
        for stem in ALLOWED_DUPLICATE_STEMS
        if measured.get(stem, 0) < ALLOWED_DUPLICATE_STEMS[stem]
    }
    assert not fell, (
        f"duplicate stem count fell: {fell} (allowed, measured). Lower the allow-list in this "
        "commit; the ratchet only ever shrinks."
    )


def test_a_duplicate_stem_is_reported_with_both_paths(tmp_path: Path) -> None:
    """The failure message names where the two files live, not only the stem."""
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    (tmp_path / "one" / "stem.py").write_text("")
    (tmp_path / "two" / "stem.py").write_text("")
    (tmp_path / "unique.py").write_text("")
    assert _duplicate_stems(tmp_path) == {"stem": ["one/stem.py", "two/stem.py"]}
    assert all(where for where in _duplicate_stems().values()), (
        "a duplicate with no path is not actionable"
    )


def test_no_stage_imports_a_new_private_name_from_app_core() -> None:
    found: set[tuple[str, str, str]] = set()
    for stage in STAGES:
        for path in _stage_files(stage):
            rel = path.relative_to(CURATED).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or not node.module:
                    continue
                if node.module != "app.core" and not node.module.startswith("app.core."):
                    continue
                for alias in node.names:
                    if alias.name.startswith("_"):
                        found.add((rel, node.module, alias.name))
    allowed = {
        (path, module, name)
        for (path, module), names in ALLOWED_PRIVATE_CORE.items()
        for name in names
    }
    new = sorted(found - allowed)
    assert not new, (
        f"a curated stage imports a private app.core name: {new}. Ask app.core for a public "
        "name, or add the edge to a reviewed decision — do not extend the allow-list casually."
    )
    stale = sorted(allowed - found)
    assert not stale, (
        f"allowed private app.core import(s) are gone: {stale}. Remove them from "
        "ALLOWED_PRIVATE_CORE — the exception only ever shrinks."
    )


def test_every_curated_stage_is_a_real_stage_and_rows_resolve() -> None:
    dirs = {
        path.name
        for path in CURATED.iterdir()
        if path.is_dir() and path.name not in NON_STAGE_DIRS and (path / "__init__.py").is_file()
    }
    assert dirs == set(STAGES), (
        f"curated stages drifted: missing={sorted(set(STAGES) - dirs)} "
        f"unexpected={sorted(dirs - set(STAGES))}. Add the stage to STAGES and the layers table."
    )
    rows = _layers_table_rows()
    assert "backend/app/curated/" in rows, "the layers table lost the curated engine row"
    stage_rows = {
        row.removeprefix("backend/app/curated/").rstrip("/")
        for row in rows
        if row.startswith("backend/app/curated/") and row != "backend/app/curated/"
    }
    assert stage_rows <= set(STAGES), (
        f"the layers table names a curated stage that is not a directory: "
        f"{sorted(stage_rows - set(STAGES))}"
    )
    unrowed = set(STAGES) - stage_rows
    assert unrowed <= UNROWED_STAGES, (
        f"curated stage(s) without a CONTEXT.md row in the layers table: "
        f"{sorted(unrowed - UNROWED_STAGES)}. Add the stage's CONTEXT.md and its index row."
    )
    healed = sorted(UNROWED_STAGES - unrowed)
    assert not healed, (
        f"stage(s) now have a layers row: {healed}. Remove them from UNROWED_STAGES; the "
        "baseline only ever shrinks."
    )
    counts = Counter(row.split("/")[3] for row in rows if row.startswith("backend/app/curated/"))
    assert max(counts.values(), default=0) == 1, "a stage is listed twice in the layers table"


def test_the_runtime_imports_only_contracts() -> None:
    """`runtime/` is cross-cutting: stdlib and `app.curated.contracts`, nothing else."""
    forbidden: list[tuple[str, str]] = []
    for path in sorted((CURATED / "runtime").rglob("*.py")):
        if path.name == "__init__.py":
            continue
        rel = path.relative_to(CURATED).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for name in names:
                root = name.split(".")[0]
                if root in sys.stdlib_module_names or name.startswith("app.curated.contracts"):
                    continue
                if name.startswith("app"):
                    forbidden.append((rel, name))
    assert not forbidden, f"runtime imports outside the contracts: {forbidden}"
