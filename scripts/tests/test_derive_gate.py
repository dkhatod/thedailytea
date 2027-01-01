"""Source-only derived gate: no per-PR derived edits, real source defects still red."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def _git(root: Path, *args: str, input: str | None = None) -> str:
    done = proc.run(
        (
            "git",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "user.name=Dhruv Khatod",
            *args,
        ),
        cwd=root,
        input=input,
        timeout=120,
    )
    assert done.code == 0, (args, done.stdout, done.stderr)
    return str(done.stdout)


def _commit(root: Path, message: str = "fixture") -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", message)
    return _git(root, "rev-parse", "HEAD").strip()


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "docs").mkdir()
    (root / "scripts" / "tests").mkdir(parents=True)
    (root / "scripts" / "view.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "scripts" / "scripts_inventory.json").write_text("{}\n", encoding="utf-8")
    (root / "docs" / "concepts.md").write_text("old concepts\n", encoding="utf-8")
    (root / "scripts" / "tests" / "test_script_cli_imports.py").write_text(
        "EXPECTED = 209\n\ndef test_hand():\n    pass\n", encoding="utf-8"
    )
    begin = "<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->"
    end = "<!-- GENERATED-DDL: end -->"
    (root / "docs" / "schema.md").write_text(
        f"# Schema\n{begin}\nold ddl\n{end}\nhand prose\n", encoding="utf-8"
    )
    return root


def test_derived_path_rejects_tree_line_pin_and_section_but_allows_hand(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    base = _commit(root)
    (root / "scripts" / "view.py").write_text("VALUE = 2\n", encoding="utf-8")
    (root / "scripts" / "tests" / "test_script_cli_imports.py").write_text(
        "EXPECTED = 209\n\ndef test_hand():\n    assert True\n", encoding="utf-8"
    )
    (root / "docs" / "schema.md").write_text(
        "# Schema\n<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->\nold ddl\n"
        "<!-- GENERATED-DDL: end -->\nhand prose changed\n",
        encoding="utf-8",
    )
    assert derive_gate.derived_path_problems(root, base) == []

    (root / "docs" / "concepts.md").write_text("new concepts\n", encoding="utf-8")
    problems = derive_gate.derived_path_problems(root, base)
    assert any("docs/concepts.md" in one and "integration-owned tree" in one for one in problems)
    assert any("integration/wave regenerate" in one for one in problems)
    (root / "docs" / "concepts.md").write_text("old concepts\n", encoding="utf-8")

    (root / "scripts" / "tests" / "test_script_cli_imports.py").write_text(
        "EXPECTED = 210\n\ndef test_hand():\n    assert True\n", encoding="utf-8"
    )
    problems = derive_gate.derived_path_problems(root, base)
    assert any("test_script_cli_imports.py" in one and "line" in one for one in problems)
    (root / "scripts" / "tests" / "test_script_cli_imports.py").write_text(
        "EXPECTED = 209\n\ndef test_hand():\n    assert True\n", encoding="utf-8"
    )

    (root / "docs" / "schema.md").write_text(
        "# Schema\n<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->\nnew ddl\n"
        "<!-- GENERATED-DDL: end -->\nhand prose changed\n",
        encoding="utf-8",
    )
    problems = derive_gate.derived_path_problems(root, base)
    assert any("docs/schema.md" in one and "section" in one for one in problems)


def _size_repo(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "sizes"
    (root / "backend" / "tests").mkdir(parents=True)
    (root / "scripts").mkdir()
    (root / "backend" / "tests" / "grow.py").write_text(
        "\n".join(f"VALUE_{n} = {n}" for n in range(60)) + "\n", encoding="utf-8"
    )
    (root / "scripts" / "size_budgets.json").write_text(
        json.dumps({"backend/tests/grow.py": 60}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (root / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/grow.py": "old reason"}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    return root, _git(root, "rev-parse", "HEAD").strip()


def test_source_size_requires_a_fresh_reason_only_above_the_recorded_budget(
    tmp_path: Path,
) -> None:
    root, base = _size_repo(tmp_path)
    (root / "backend" / "tests" / "new_file.py").write_text(
        "\n".join(f"NEW_{n} = {n}" for n in range(60)) + "\n", encoding="utf-8"
    )
    assert derive_gate.size_problems(root, base) == []

    grown = "\n".join(f"VALUE_{n} = {n}" for n in range(70)) + "\n"
    (root / "backend" / "tests" / "grow.py").write_text(grown, encoding="utf-8")
    problems = derive_gate.size_problems(root, base)
    assert len(problems) == 1 and "fresh written reason" in problems[0]

    reasons = {"backend/tests/grow.py": "added measured fields; within the 700 ceiling"}
    (root / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps(reasons, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    assert derive_gate.size_problems(root, base) == []


def test_source_size_refuses_a_new_over_ceiling_file_even_with_a_fresh_reason(
    tmp_path: Path,
) -> None:
    root, base = _size_repo(tmp_path)
    huge = "\n".join(f"HUGE_{n} = {n}" for n in range(706)) + "\n"
    (root / "backend" / "tests" / "huge.py").write_text(huge, encoding="utf-8")
    (root / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/huge.py": "fresh reason for a new over-ceiling file"}) + "\n",
        encoding="utf-8",
    )
    problems = derive_gate.size_problems(root, base)
    assert any("huge.py" in one and "over ceiling 700" in one for one in problems)
    assert any("split by responsibility" in one for one in problems)


def test_source_size_fails_over_ceiling_growth_and_unscoped_changed_code(tmp_path: Path) -> None:
    root, base = _size_repo(tmp_path)
    huge = "\n".join(f"HUGE_{n} = {n}" for n in range(705)) + "\n"
    (root / "backend" / "tests" / "grow.py").write_text(huge, encoding="utf-8")
    (root / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/grow.py": "new reason"}) + "\n", encoding="utf-8"
    )
    problems = derive_gate.size_problems(root, base)
    assert any("over ceiling 700" in one and "split by responsibility" in one for one in problems)

    (root / "backend" / "tests" / "grow.py").write_text(
        "\n".join(f"VALUE_{n} = {n}" for n in range(60)) + "\n", encoding="utf-8"
    )
    (root / "docs").mkdir()
    (root / "docs" / "loose.py").write_text("\n".join(f"L{n} = {n}" for n in range(60)) + "\n")
    problems = derive_gate.size_problems(root, base)
    assert any("outside every size scope" in one for one in problems)


def test_source_size_accepts_a_deleted_code_file(tmp_path: Path) -> None:
    root, _ = _size_repo(tmp_path)
    (root / "docs").mkdir()
    (root / "docs" / "gone.py").write_text("GONE = 1\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "gone")
    base = _git(root, "rev-parse", "HEAD").strip()
    (root / "docs" / "gone.py").unlink()
    assert derive_gate.size_problems(root, base) == []


def test_rollback_env_selects_integration_and_source_env_selects_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    assert derive_gate.requested_mode() == "source"
    assert derive_gate.child_env("abc") == {
        derive_gate.MODE_ENV: "source",
        derive_gate.BASE_ENV: "abc",
    }
    monkeypatch.setenv(derive_gate.SOURCE_ONLY_ENV, "0")
    assert derive_gate.requested_mode() == "integration"
    wrapped = derive_gate.env_runner(
        lambda argv, **kwargs: kwargs, {derive_gate.MODE_ENV: "source"}
    )
    assert wrapped(("ok",))["env"][derive_gate.MODE_ENV] == "source"


def test_pull_request_child_env_is_integration_for_wave_or_derived_only_pr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setattr(derive_gate, "pull_request_source", lambda base: False)
    assert derive_gate.child_env("abc") == {derive_gate.MODE_ENV: "integration"}
    monkeypatch.setattr(derive_gate, "pull_request_source", lambda base: True)
    assert derive_gate.child_env("abc") == {
        derive_gate.MODE_ENV: "source",
        derive_gate.BASE_ENV: "abc",
    }


def test_pull_request_targeting_main_runs_integration_floor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_BASE_REF", "main")
    assert derive_gate.pull_request_source("abc") is False


@pytest.fixture
def source_tree(tmp_path: Path):
    target = tmp_path / "tree"
    base = _git(REPO, "rev-parse", "HEAD").strip()
    added = proc.run(("git", "worktree", "add", "--detach", str(target), base), cwd=REPO)
    assert added.code == 0, added.stderr
    diff = _git(REPO, "diff", "--binary", "HEAD")
    if diff:
        applied = proc.run(("git", "apply", "--index", "-"), cwd=target, input=diff)
        assert applied.code == 0, applied.stderr
    extra = [
        rel
        for rel in _git(REPO, "ls-files", "--others", "--exclude-standard").splitlines()
        if rel.strip()
    ]
    for rel in extra:
        source = REPO / rel
        if source.is_file():
            destination = target / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    yield target, base
    proc.run(("git", "worktree", "remove", "--force", str(target)), cwd=REPO)
    shutil.rmtree(target, ignore_errors=True)


def _copy_untracked(target: Path) -> None:
    for rel in ("scripts/derive_gate.py", "scripts/tests/test_derive_gate.py"):
        if (REPO / rel).is_file() and not (target / rel).is_file():
            shutil.copy2(REPO / rel, target / rel)


def test_source_only_tree_passes_source_gate_and_real_defects_fail(source_tree) -> None:
    tree, base = source_tree
    _copy_untracked(tree)
    assert derive_gate.source_checks(tree, base) == 0

    source = tree / "backend" / "app" / "core" / "ingest_versions.py"
    original = source.read_text(encoding="utf-8")
    source.write_text(original + "\n" * 700, encoding="utf-8")
    assert derive_gate.source_checks(tree, base) == 1
    source.write_text(original, encoding="utf-8")
    assert derive_gate.size_problems(tree, base) == []

    derived = tree / "docs" / "concepts.md"
    derived.write_text(derived.read_text(encoding="utf-8") + "\nsource edit\n", encoding="utf-8")
    assert derive_gate.derived_path_problems(tree, base)


def test_source_gate_defers_schema_doc_without_touching_a_database(
    source_tree, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    tree, base = source_tree
    _copy_untracked(tree)
    import tools.schema_doc as schema_gate  # pyrefly: ignore[missing-import]

    def boom(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("the source gate must not require a database for the schema doc")

    monkeypatch.setattr(schema_gate, "run", boom)
    assert derive_gate.source_checks(tree, base) == 0
    out = capsys.readouterr().out
    assert "deferred to integration/wave" in out and "schema doc" in out


def test_source_gate_rejects_derived_path_edits_and_source_inventory_defects(source_tree) -> None:
    tree, base = source_tree
    _copy_untracked(tree)
    extra = tree / "scripts" / "zz_unregistered_probe.py"
    extra.write_text('"""probe."""\n', encoding="utf-8")
    assert derive_gate.inventory_problems(tree)
    extra.unlink()

    path = tree / "scripts" / "verify_tally.py"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace("from __future__ import annotations", "MUTATED_AWAY", 1), encoding="utf-8"
    )
    assert derive_gate.wall_problems(tree)
    assert derive_gate.source_checks(tree, base) == 1
