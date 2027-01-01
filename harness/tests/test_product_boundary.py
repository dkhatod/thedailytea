"""Product repository boundary: no personal agent workflow, skills or local workflow harness.

The product repo contains product runtime, contracts, tests, product docs and product-owned
verification harness only. Personal skills, owner methodology and the local agent workflow path
stay outside product: no tracked file may name that workflow path or its token, including
comments, docstrings, tests, reports and scripts. Product-owned verification harness
(`harness/`, `scripts/`, `tools/`) and neutral product-local data directories are allowed.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

PERSONAL_PATH_PREFIXES = (
    ".agents/",
    "harness-local/",
)

PERSONAL_MARKERS = (
    "be-" + "ambitious",
    "test-" + "driven-" + "development",
    "~/" + ".agents",
    ".agents/" + "skills",
    "the brief " + "standard",
    "every lane, " + "every time",
    "PIONEER-" + "STANDARD",
    "MANAGER" + ".md",
    "SELF-" + "IMPROVE",
    "flow_" + "scheduler",
    "slot_" + "lease",
    "owner-" + "inbox",
    "OWNER-" + "QUEUE",
)

MARKER_HISTORY_FILES = ("scripts/doc_heading_allows.toml",)

WORKFLOW_DIR = "harness-local/" + "agent-" + "workflow"
WORKFLOW_TOKEN = "agent-" + "workflow"
FORBIDDEN_MODULES = (
    "flow_" + "scheduler",
    "slot_" + "lease",
    "owner_" + "inbox",
    "lane_" + "ledger",
)

RUNTIME_DIRS = (
    "backend/app/",
    "frontend/src/",
    "plugins/",
    "harness/bin/",
    "harness/core/",
    "tools/",
)

CONTROL_FILES = (
    ".ignore",
    ".worktreeinclude",
    "Makefile",
    "pyproject.toml",
    "harness/harness.toml",
    "harness/selftest.toml",
)

DOC_FILES = (
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "harness/README.md",
    "harness/CONTEXT.md",
    "backend/AGENTS.md",
    "frontend/AGENTS.md",
)


def tracked_files(root: Path) -> list[str]:
    """Every path in the git index: the product repository's tracked surface, not disk litter."""
    ran = proc.run(["git", "-C", str(root), "ls-files"], cwd=root, timeout=60)
    if ran.code != 0:
        raise RuntimeError(f"git ls-files did not run in {root}: {ran.stderr.strip()}")
    return [line for line in ran.stdout.splitlines() if line]


def _python_runtime_violations(rel: str, text: str) -> list[str]:
    """Executable string constants and imports in Python product runtime code.

    Comments and docstrings are historical citations, not behavior: they are skipped. Any other
    string constant naming the local workflow directory, or an import of a workflow module, is a
    product runtime dependency.
    """
    found: list[str] = []
    tree = ast.parse(text, filename=rel)
    docstrings = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ):
            value = node.value.replace("\\", "/")
            if WORKFLOW_DIR in value or WORKFLOW_TOKEN in value:
                found.append(f"{rel}: runtime string names the local workflow harness ({value!r})")
            for module in FORBIDDEN_MODULES:
                if module in value:
                    found.append(f"{rel}: runtime string names workflow module {module!r}")
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [alias.name for alias in node.names]
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            for name in names:
                if WORKFLOW_TOKEN in name or any(
                    name == module or name.endswith("." + module) for module in FORBIDDEN_MODULES
                ):
                    found.append(f"{rel}: runtime imports workflow module {name!r}")
    return found


def boundary_violations(root: Path) -> list[str]:
    """Every product-boundary violation in the tracked tree, deterministic and read-only."""
    found: list[str] = []
    for rel in tracked_files(root):
        if rel.startswith(PERSONAL_PATH_PREFIXES):
            found.append(
                f"{rel}: personal agent/workflow path is tracked in the product repository"
            )
            continue
        path = root / rel
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        lower = text.lower()
        if rel not in MARKER_HISTORY_FILES:
            for marker in PERSONAL_MARKERS:
                if marker.lower() in lower:
                    found.append(f"{rel}: forbidden personal workflow marker {marker!r}")
        if WORKFLOW_TOKEN.lower() in lower or WORKFLOW_DIR.lower() in lower:
            found.append(f"{rel}: tracked product file references the personal agent workflow")
        in_docs = rel.startswith("docs/") or rel in DOC_FILES
        if in_docs and (WORKFLOW_DIR.lower() in lower or WORKFLOW_TOKEN.lower() in lower):
            found.append(f"{rel}: product doc links to the local workflow harness")
        if rel in CONTROL_FILES and WORKFLOW_TOKEN.lower() in lower:
            found.append(f"{rel}: product control file depends on the local workflow harness")
        if rel.startswith(RUNTIME_DIRS):
            if rel.endswith(".py"):
                try:
                    found.extend(_python_runtime_violations(rel, text))
                except SyntaxError as exc:
                    found.append(f"{rel}: runtime module did not parse ({exc})")
            else:
                if WORKFLOW_DIR.lower() in lower or WORKFLOW_TOKEN.lower() in lower:
                    found.append(f"{rel}: product runtime references the local workflow harness")
                for module in FORBIDDEN_MODULES:
                    if module.lower() in lower:
                        found.append(
                            f"{rel}: product runtime references workflow module {module!r}"
                        )
    return found


def _repo(tmp_path: Path, files: dict[str, str]) -> Path:
    """A real git repository holding exactly `files` in its index."""
    ran = proc.run(["git", "init", "-q", str(tmp_path)])
    assert ran.code == 0, ran.stderr
    for name, body in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    ran = proc.run(["git", "-C", str(tmp_path), "add", "-A"])
    assert ran.code == 0, ran.stderr
    return tmp_path


def test_the_product_repository_respects_the_boundary() -> None:
    violations = boundary_violations(ROOT)
    assert not violations, "product repository boundary violations:\n" + "\n".join(violations)


def test_a_clean_synthetic_product_tree_passes(tmp_path: Path) -> None:
    files = {
        "README.md": "# Product\n",
        "docs/README.md": "# Docs\n",
        "backend/app/main.py": 'DATA = "harness-local/corpus"\n',
        "frontend/src/app.ts": "export const x = 1;\n",
        "harness/bin/harness.py": 'ROOT = "harness-tests-only"\n',
        "harness/tests/test_thing.py": "def test_ok():\n    assert True\n",
        "scripts/check_thing.py": (
            "# comment naming harness-local/corpus is local data, not workflow\n"
        ),
        "Makefile": "check:\n\tuv run pytest\n",
    }
    root = _repo(tmp_path, files)
    assert boundary_violations(root) == []


@pytest.mark.parametrize(
    "path",
    [
        ".agents/" + "skills/be-" + "ambitious/SKILL.md",
        ".agents/" + "skills/test-" + "driven-" + "development/SKILL.md",
        "harness-local/" + "agent-" + "workflow/notes.md",
    ],
)
def test_a_tracked_personal_skill_or_workflow_path_is_red(tmp_path: Path, path: str) -> None:
    root = _repo(tmp_path, {path: "personal notes\n"})
    violations = boundary_violations(root)
    assert any("personal agent/workflow path" in one for one in violations), violations


@pytest.mark.parametrize(
    "marker",
    [
        "The brief " + "standard (every " + "lane, every time)",
        "apply be-" + "ambitious and test-" + "driven-" + "development",
        "see ~/" + ".agents/" + "skills/example",
        "the PIONEER-" + "STANDARD law",
    ],
)
def test_forbidden_personal_workflow_markers_are_red(tmp_path: Path, marker: str) -> None:
    root = _repo(tmp_path, {"docs/guide.md": f"{marker}\n"})
    violations = boundary_violations(root)
    assert any("forbidden personal workflow marker" in one for one in violations), violations


def test_runtime_path_into_local_workflow_harness_is_red(tmp_path: Path) -> None:
    files = {
        "backend/app/probe.py": (
            'DEFAULT = "harness-local/" "agent-' + 'workflow/evidence/judge"\n'
        )
    }
    root = _repo(tmp_path, files)
    violations = boundary_violations(root)
    assert any("runtime string names the local workflow harness" in one for one in violations), (
        violations
    )


def test_runtime_comment_and_docstring_citations_are_red(tmp_path: Path) -> None:
    files = {
        "backend/app/probe.py": (
            '"""Measured in harness-local/" "agent-" "workflow/evidence/study."""\n'
            "# see harness-local/"
            "agent-"
            "workflow/evidence/study.md\n"
            "VALUE = 1\n"
        )
    }
    root = _repo(tmp_path, files)
    violations = boundary_violations(root)
    assert any("personal agent workflow" in one for one in violations), violations


@pytest.mark.parametrize(
    "path",
    ["scripts/probe.py", "scripts/tests/test_probe.py", "harness/report/report.md"],
)
def test_any_tracked_file_naming_the_workflow_path_is_red(tmp_path: Path, path: str) -> None:
    root = _repo(
        tmp_path,
        {path: "historical note: harness-local/" + "agent-" + "workflow/evidence/study.md\n"},
    )
    violations = boundary_violations(root)
    assert any("personal agent workflow" in one for one in violations), violations


def test_control_file_depending_on_workflow_harness_is_red(tmp_path: Path) -> None:
    files = {"Makefile": ("lint:\n\tpython harness-local/agent-" + "workflow/briefs/lint.py\n")}
    root = _repo(tmp_path, files)
    violations = boundary_violations(root)
    assert any("product control file depends" in one for one in violations), violations


def test_product_doc_linking_to_workflow_harness_is_red(tmp_path: Path) -> None:
    files = {
        "docs/README.md": ("See [study](../harness-local/agent-" + "workflow/reports/study.md).\n")
    }
    root = _repo(tmp_path, files)
    violations = boundary_violations(root)
    assert any("product doc links to the local workflow harness" in one for one in violations), (
        violations
    )
