"""Behind-base PRs diff their own branch changes, while base-derived checks stay exact."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import base_refusal  # noqa: E402  # pyrefly: ignore[missing-import]
import check_comments  # noqa: E402  # pyrefly: ignore[missing-import]
import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import impact  # noqa: E402  # pyrefly: ignore[missing-import]
import impact_deletion  # noqa: E402  # pyrefly: ignore[missing-import]
import impact_frontend  # noqa: E402  # pyrefly: ignore[missing-import]
import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import quick_affected  # noqa: E402  # pyrefly: ignore[missing-import]
import static_changed  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_sources  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_tally  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

FOO = "backend/app/core/foo.py"
DOC_CONCEPTS = "docs/concepts.md"
CONCEPTS_JSON = "scripts/concepts.json"
PIN_TEST = "scripts/tests/test_script_cli_imports.py"
WALL_TEST = "scripts/tests/test_wall_certificate_truth.py"
GROW = "backend/tests/grow.py"
BUDGETS = "scripts/size_budgets.json"
REASONS = "scripts/size_debt_reasons.json"
FRONT_SRC = "frontend/src/lib/weather/format.ts"
FRONT_TEST = "frontend/src/lib/weather/format.test.ts"
PIN_CODE = "EXPECTED = 209\n\ndef test_hand():\n    pass\n"
PIN_NEXT = "EXPECTED = 210\n\ndef test_hand():\n    pass\n"
WALL_CODE = "def test_wall_fixture():\n    assert True\n"
BASE_DOC = "base concepts\n"
BASE_BUDGETS = json.dumps({GROW: 100}, indent=2, sort_keys=True) + "\n"
FORK_BUDGETS = json.dumps({GROW: 60}, indent=2, sort_keys=True) + "\n"
FORK_REASONS = json.dumps({GROW: "fork reason"}, indent=2, sort_keys=True) + "\n"
PYPROJECT = (
    '[tool.tdt.visibility]\npath_roots = ["scripts/", "backend/"]\n'
    'scan_roots = ["scripts", "backend"]\n'
)


def _lines(count: int) -> str:
    return "".join(f"VALUE_{index} = {index}\n" for index in range(count))


def _git(root: Path, *args: str) -> str:
    done = proc.run(
        ("git", "-c", "user.email=fixture@example.invalid", "-c", "user.name=Fixture", *args),
        cwd=root,
        timeout=120,
    )
    assert done.code == 0, (args, done.stdout, done.stderr)
    return str(done.stdout).strip()


def _write(root: Path, rel: str, text: str | None) -> None:
    path = root / rel
    if text is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", message)
    return _git(root, "rev-parse", "HEAD")


def _diverged(
    tmp_path: Path,
    *,
    branch_edits: dict[str, str | None] | None = None,
    base_edits: dict[str, str | None] | None = None,
) -> tuple[Path, str, str, str]:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _write(root, "pyproject.toml", PYPROJECT)
    _write(root, "scripts/__init__.py", "")
    _write(root, "scripts/tests/__init__.py", "")
    _write(root, FOO, "VALUE = 1\n")
    _write(root, DOC_CONCEPTS, "fork concepts\n")
    _write(root, CONCEPTS_JSON, '{"fork": 1}\n')
    _write(root, PIN_TEST, PIN_CODE)
    _write(root, "scripts/view.py", "VALUE = 1\n")
    _write(root, "scripts/gone.py", "VALUE = 1\n")
    _write(root, GROW, _lines(60))
    _write(root, BUDGETS, FORK_BUDGETS)
    _write(root, REASONS, FORK_REASONS)
    _write(root, FRONT_SRC, "export const f = 1;\n")
    _write(root, FRONT_TEST, "test('format', () => {});\n")
    fork = _commit(root, "fork")
    _git(root, "checkout", "-qb", "lane")
    for rel, text in {
        FOO: "VALUE = 2\n",
        FRONT_SRC: "export const f = 2;\n",
        **(branch_edits or {}),
    }.items():
        _write(root, rel, text)
    head = _commit(root, "lane change")
    _git(root, "checkout", "-qb", "base", fork)
    for rel, text in {
        WALL_TEST: WALL_CODE,
        DOC_CONCEPTS: BASE_DOC,
        CONCEPTS_JSON: '{"base": 2}\n',
        BUDGETS: BASE_BUDGETS,
        FRONT_TEST: "test('format base', () => {});\n",
        **(base_edits or {}),
    }.items():
        _write(root, rel, text)
    base = _commit(root, "base advance")
    _git(root, "checkout", "-q", "lane")
    return root, fork, base, head


def test_diff_ref_is_merge_base_behind_base_and_base_itself_on_ancestor(tmp_path: Path) -> None:
    root, fork, base, _head = _diverged(tmp_path)
    assert base_refusal.diff_ref(root, base) == fork
    assert base_refusal.diff_ref(root, fork) == fork


def test_diverged_base_only_files_are_not_flagged_by_any_changed_path_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, fork, base, _head = _diverged(tmp_path)
    monkeypatch.setattr(check_sizes, "ROOT", root)
    assert base_refusal.diff_ref(root, base) == fork
    assert derive_gate._changed_paths(root, base) == {FOO, FRONT_SRC}
    assert derive_gate.derived_path_problems(root, base) == []
    assert derive_gate.size_problems(root, base) == []
    assert WALL_TEST not in " ".join(derive_gate.size_problems(root, base))
    assert set(check_sizes.changed_files(base)) == {FOO, FRONT_SRC}
    assert verify_tally.changed_paths(base, root=root) == [FOO]
    assert quick_affected.changed_files(root, base) == [FOO]
    assert static_changed.changed_python(base, root) == [FOO]
    assert impact.changed(root, base) == [FOO]
    assert impact_deletion.deletions(root, base) == []
    assert impact_deletion.renames(root, base) == []
    assert impact_frontend._changed(root, base) == [FRONT_SRC]
    assert impact_frontend._deletions(root, base) == []
    found_fe = impact_frontend.select(root, base, vitest=lambda _root, _base: ((FRONT_TEST,), ""))
    assert found_fe.changed == (FRONT_SRC,)
    assert found_fe.tests == (FRONT_TEST,)
    found = impact.select(root, base)
    assert found.changed == (FOO,)
    assert "deletion" not in found.fallback


def test_real_branch_edit_or_delete_of_integration_owned_path_is_still_red_on_diverged_base(
    tmp_path: Path,
) -> None:
    root, fork, base, _head = _diverged(tmp_path)
    _write(root, DOC_CONCEPTS, "branch concepts\n")
    _write(root, CONCEPTS_JSON, None)
    _write(root, PIN_TEST, PIN_NEXT)
    _write(root, "scripts/gone.py", None)
    _commit(root, "real branch edits and deletions")
    assert base_refusal.diff_ref(root, base) == fork
    changed = derive_gate._changed_paths(root, base)
    assert {DOC_CONCEPTS, CONCEPTS_JSON, PIN_TEST, "scripts/gone.py"} <= changed
    problems = derive_gate.derived_path_problems(root, base)
    assert any(DOC_CONCEPTS in one and "integration-owned tree" in one for one in problems)
    assert any(CONCEPTS_JSON in one and "integration-owned" in one for one in problems)
    assert any(PIN_TEST in one and "integration-owned line" in one for one in problems)
    assert impact_deletion.deletions(root, base) == ["scripts/gone.py"]
    assert "scripts/gone.py" in verify_tally.changed_paths(base, root=root)


def test_base_derived_comparisons_keep_exact_base(tmp_path: Path) -> None:
    root, fork, base, _head = _diverged(
        tmp_path,
        branch_edits={GROW: _lines(90), DOC_CONCEPTS: BASE_DOC},
        base_edits={DOC_CONCEPTS: BASE_DOC},
    )
    assert base_refusal.diff_ref(root, base) == fork
    assert derive_gate.size_problems(root, base) == []
    assert derive_gate.derived_path_problems(root, base) == []
    _write(root, GROW, _lines(110))
    problems = derive_gate.size_problems(root, base)
    assert any(GROW in one and "no fresh written reason" in one for one in problems), problems
    _write(root, DOC_CONCEPTS, "branch concepts\n")
    derived = derive_gate.derived_path_problems(root, base)
    assert any(DOC_CONCEPTS in one and "integration-owned tree" in one for one in derived)


def test_merge_base_unavailable_falls_back_to_exact_base(tmp_path: Path) -> None:
    root = tmp_path / "unrelated"
    root.mkdir()
    _git(root, "init", "-q")
    _write(root, "a.py", "VALUE = 1\n")
    base = _commit(root, "base")
    _git(root, "checkout", "--orphan", "other")
    _git(root, "rm", "-q", "-f", "a.py")
    _write(root, "b.py", "VALUE = 2\n")
    _commit(root, "unrelated")
    assert base_refusal.diff_ref(root, base) == base
    assert base_refusal.diff_ref(root, "0" * 40) == "0" * 40
    assert "b.py" in derive_gate._changed_paths(root, base)


def test_push_ancestor_base_semantics_unchanged(tmp_path: Path) -> None:
    root = tmp_path / "linear"
    root.mkdir()
    _git(root, "init", "-q")
    _write(root, "scripts/__init__.py", "")
    _write(root, "scripts/mod.py", "VALUE = 1\n")
    base = _commit(root, "base")
    _write(root, "scripts/mod.py", "VALUE = 2\n")
    _commit(root, "lane")
    assert base_refusal.diff_ref(root, base) == base
    assert derive_gate._changed_paths(root, base) == {"scripts/mod.py"}
    assert verify_tally.changed_paths(base, root=root) == ["scripts/mod.py"]


def test_changed_comment_gate_ignores_base_only_comment_files_behind_base(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _write(root, "backend/app/legacy.py", "# a fork-only comment\nVALUE = 1\n")
    _write(root, "backend/app/mod.py", "VALUE = 1\n")
    fork = _commit(root, "fork")
    _git(root, "checkout", "-qb", "lane")
    _write(root, "backend/app/mod.py", "VALUE = 2\n")
    _commit(root, "lane change")
    _git(root, "checkout", "-qb", "base", fork)
    _write(root, "backend/app/legacy.py", None)
    base = _commit(root, "base removed the old file")
    _git(root, "checkout", "-q", "lane")
    assert base_refusal.diff_ref(root, base) == fork
    assert check_comments.main(["--changed", base], root=root) == 0
    assert "backend/app/legacy.py" not in capsys.readouterr().out
    _write(root, "backend/app/mod.py", "VALUE = 2\n# new branch prose\n")
    assert check_comments.main(["--changed", base], root=root) == 1
    assert "backend/app/mod.py:2: unmarked comment added" in capsys.readouterr().out


def test_floor_size_stage_keeps_exact_base_argument() -> None:
    assert land_check._sizes_stage("py", "base", source=True) == (
        "py",
        "scripts/derive_gate.py",
        "sizes",
        "--base",
        "base",
    )
    assert land_check._sizes_stage("py", "base", source=False) == (
        "py",
        *verdict_sources.sizes_argv("base"),
    )
