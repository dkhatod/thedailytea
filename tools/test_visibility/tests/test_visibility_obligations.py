"""Changed-path obligations: config validation, selection, merge dedupe and gate integration."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import impact, impact_frontend, verify_changed  # noqa: E402

from tools.test_visibility import config, obligations, proc  # noqa: E402
from tools.test_visibility.selection import Selection  # noqa: E402

VISIBILITY = '[tool.tdt.visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'


def _git(root: Path, *args: str) -> None:
    done = proc.run(("git", *args), cwd=root, timeout=30)
    assert done.ok, done.stderr


def _write(root: Path, rel: str, text: str = "") -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _entry(
    ident: str,
    *,
    lane: str = "fast",
    globs: tuple[str, ...] = ("scripts/unit.py",),
    tests: tuple[str, ...] = ("scripts/tests/test_unit.py",),
    checks: tuple[str, ...] = (),
    owner: str = "scripts/tests/test_unit.py",
    why: str = "The unit witness answers the change.",
) -> str:
    lines = [
        "[[tool.tdt.obligations.entry]]",
        f'id = "{ident}"',
        f'lane = "{lane}"',
        f'claim = "The {ident} obligation holds."',
        "applies_to = [" + ", ".join(f'"{one}"' for one in globs) + "]",
    ]
    if tests:
        lines.append("tests = [" + ", ".join(f'"{one}"' for one in tests) + "]")
    if checks:
        lines.append("checks = [" + ", ".join(f'"{one}"' for one in checks) + "]")
    lines += [f'owner = "{owner}"', f'why = "{why}"']
    return "\n".join(lines) + "\n"


def _manifest(root: Path, *entries: str, visibility: bool = True) -> None:
    text = (VISIBILITY if visibility else "") + "[tool.tdt.obligations]\nversion = 1\n\n"
    text += "\n".join(entries)
    _write(root, "pyproject.toml", text)


def _repo(tmp_path: Path, *entries: str, files: dict[str, str] | None = None) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _write(root, "scripts/__init__.py", "")
    _write(root, "scripts/tests/__init__.py", "")
    _write(root, "scripts/tests/test_unit.py", "def test_ok():\n    assert True\n")
    _write(root, "scripts/unit.py", "VALUE = 1\n")
    for rel, text in (files or {}).items():
        _write(root, rel, text)
    _manifest(root, *entries)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "obligations@test.invalid")
    _git(root, "config", "user.name", "Obligations Test")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def _entry_error(root: Path, *entries: str) -> str:
    _manifest(root, *entries)
    with pytest.raises(config.ConfigError) as caught:
        obligations.load(root)
    return str(caught.value)


def test_absent_manifest_is_empty_and_apply_is_a_noop(tmp_path: Path) -> None:
    selection = Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)
    manifest = obligations.load(tmp_path)
    assert manifest.entries == ()
    assert obligations.explain_lines(obligations.Evaluation()) == ()
    assert obligations.apply(selection, obligations.Evaluation(), "pytest") is selection


def test_malformed_manifest_rows_are_refused_with_the_path(tmp_path: Path) -> None:
    _write(tmp_path, "pyproject.toml", "[tool.tdt.obligations]\nversion = 0\n")
    with pytest.raises(config.ConfigError, match=r"version"):
        obligations.load(tmp_path)
    _write(tmp_path, "pyproject.toml", "[tool.tdt.obligations]\nversion = 1\n")
    with pytest.raises(config.ConfigError, match=r"declares no"):
        obligations.load(tmp_path)
    _write(tmp_path, "pyproject.toml", '[tool.tdt]\nobligations = "bad"\n')
    with pytest.raises(config.ConfigError, match=r"\[tool\.tdt\.obligations\]"):
        obligations.load(tmp_path)


@pytest.mark.parametrize(
    ("entry", "match"),
    [
        (_entry("Bad_ID"), "kebab-case"),
        (_entry("bad-lane", lane="mobile"), "lane 'mobile'"),
        (_entry("missing-witness", tests=("scripts/tests/test_missing.py",)), "not a file"),
        (_entry("glob-witness", tests=("scripts/tests/*.py",)), "exact repo-relative"),
        (_entry("dir-witness", tests=("scripts/tests",)), "not a test file"),
        (_entry("conftest-witness", tests=("scripts/tests/conftest.py",)), "not a test file"),
        (_entry("non-test-witness", tests=("scripts/unit.py",)), "not a test file"),
        (_entry("empty-owner", owner=""), "owner"),
        (_entry("empty-why", why=""), "why"),
        (_entry("no-witness", tests=(), checks=()), "neither tests nor checks"),
    ],
)
def test_each_malformed_entry_shape_refuses(tmp_path: Path, entry: str, match: str) -> None:
    root = _repo(tmp_path)
    _write(root, "scripts/tests/test_unit.py", "def test_ok():\n    assert True\n")
    assert match in _entry_error(root, entry)


def test_duplicate_entry_ids_are_refused(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    error = _entry_error(root, _entry("same"), _entry("same"))
    assert "duplicate obligation id 'same'" in error


def test_selected_and_skipped_entries_explain_paths_and_reasons(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        _entry("unit-fast", globs=("scripts/unit.py",)),
        _entry(
            "docs-static",
            lane="docs-static",
            globs=("docs/**",),
            tests=("scripts/tests/test_unit.py",),
        ),
        _entry(
            "db-migration",
            lane="db",
            globs=("backend/migrations/**",),
            tests=("scripts/tests/test_unit.py",),
        ),
        files={"docs/a.md": "one\n"},
    )
    _write(root, "docs/a.md", "two\n")
    manifest = obligations.load(root)
    result = obligations.evaluate_changed(manifest, root, "HEAD")
    assert [m.entry.id for m in result.selected] == ["docs-static"]
    assert result.selected[0].matched == ("docs/a.md",)
    assert [m.entry.id for m in result.skipped] == ["unit-fast", "db-migration"]
    lines = obligations.explain_lines(result)
    assert "1 selected / 2 skipped of 3 declared" in lines[0]
    assert any("selected docs-static [docs-static] <- docs/a.md" in line for line in lines)
    skipped = next(line for line in lines if line.lstrip().startswith("skipped"))
    assert "unit-fast [fast]: no changed path matches scripts/unit.py" in skipped
    assert "db-migration [db]: no changed path matches backend/migrations/**" in skipped


def test_merge_unions_witnesses_once_and_preserves_the_existing_selection(
    tmp_path: Path,
) -> None:
    root = _repo(
        tmp_path,
        _entry("one", globs=("scripts/unit.py",), tests=("scripts/tests/test_unit.py",)),
        _entry("two", globs=("scripts/unit.py",), tests=("scripts/tests/test_unit.py",)),
    )
    _write(root, "scripts/unit.py", "VALUE = 2\n")
    result = obligations.evaluate_changed(obligations.load(root), root, "HEAD")
    existing = Selection(
        base="HEAD",
        changed=("scripts/unit.py",),
        tests=("scripts/tests/test_other.py", "scripts/tests/test_unit.py"),
        universe=10,
        importers=1,
        rule="imports",
    )
    merged = obligations.apply(existing, result, "pytest")
    assert merged.tests == ("scripts/tests/test_other.py", "scripts/tests/test_unit.py")
    assert merged.tests.count("scripts/tests/test_unit.py") == 1
    assert "obligations (1 witness file(s) from 2 obligation(s), 0 added)" in merged.rule
    reasons = dict(merged.reasons)
    assert reasons["scripts/tests/test_unit.py"] == "imports; obligation:one,two"


def test_a_docs_change_adds_doc_witnesses_without_erasing_doc_only_honesty(
    tmp_path: Path,
) -> None:
    root = _repo(
        tmp_path,
        _entry(
            "docs-static",
            lane="docs-static",
            globs=("docs/**",),
            tests=("scripts/tests/test_doc.py",),
        ),
        files={"docs/a.md": "one\n", "scripts/tests/test_doc.py": "def test_doc():\n    pass\n"},
    )
    _write(root, "docs/a.md", "two\n")
    found = impact.select(root, "HEAD")
    assert found.changed == ()
    assert found.fallback == ""
    assert found.tests == ("scripts/tests/test_doc.py",)
    assert found.rule.startswith("obligations (1 witness file(s) from 1 obligation(s), 1 added)")
    assert verify_changed.route(found) == verify_changed.SELECTED
    plan = "\n".join(verify_changed.plan_lines(found))
    assert "selected docs-static [docs-static] <- docs/a.md" in plan
    assert "scripts/tests/test_doc.py" in plan


def test_frontend_obligation_witness_is_selected_from_a_backend_change(
    tmp_path: Path,
) -> None:
    root = _repo(
        tmp_path,
        _entry(
            "notebook-browser",
            lane="browser",
            globs=("backend/app/notes.py",),
            tests=("frontend/tests/notebook/basics.e2e.ts",),
        ),
        files={
            "backend/app/notes.py": "VALUE = 1\n",
            "frontend/tests/notebook/basics.e2e.ts": "export {};\n",
        },
    )
    _write(root, "backend/app/notes.py", "VALUE = 2\n")
    found = impact_frontend.select(root, "HEAD")
    assert found.changed == ()
    assert found.fallback == ""
    assert found.tests == ("frontend/tests/notebook/basics.e2e.ts",)
    assert "obligations (1 witness file(s) from 1 obligation(s), 1 added)" in found.rule
    assert verify_changed.route(found) == verify_changed.SELECTED


def test_a_conftest_change_adds_no_obligation_witness_and_is_not_a_witness(
    tmp_path: Path,
) -> None:
    root = _repo(
        tmp_path,
        _entry(
            "docs-static",
            lane="docs-static",
            globs=("docs/**",),
            tests=("scripts/tests/test_doc.py",),
        ),
        files={
            "scripts/tests/test_doc.py": "def test_doc():\n    pass\n",
            "scripts/tests/conftest.py": "",
        },
    )
    _write(root, "scripts/tests/conftest.py", "import pytest\n")
    result = obligations.evaluate_changed(obligations.load(root), root, "HEAD")
    assert result.selected == ()
    assert {m.entry.id for m in result.skipped} == {"docs-static"}
    error = _entry_error(root, _entry("bad", tests=("scripts/tests/conftest.py",)))
    assert "not a test file" in error


def test_selection_is_deterministic_without_lake_or_cache(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        _entry(
            "docs-static",
            lane="docs-static",
            globs=("docs/**",),
            tests=("scripts/tests/test_doc.py",),
        ),
        files={"docs/a.md": "one\n", "scripts/tests/test_doc.py": "def test_doc():\n    pass\n"},
    )
    _write(root, "docs/a.md", "two\n")
    manifest = obligations.load(root)
    first = obligations.evaluate_changed(manifest, root, "HEAD")
    second = obligations.evaluate_changed(manifest, root, "HEAD")
    assert first == second
    assert first.tests_for("pytest") == ("scripts/tests/test_doc.py",)


def test_real_manifest_covers_every_lane_and_each_glob_matches_the_tree() -> None:
    manifest = obligations.load(ROOT)
    assert manifest.entries
    assert set(obligations.LANES) <= {entry.lane for entry in manifest.entries}
    listed = proc.run(
        ("git", "ls-files", "--cached", "--others", "--exclude-standard"), cwd=ROOT, timeout=60
    )
    assert listed.ok, listed.stderr
    files = [line.strip() for line in str(listed.stdout).splitlines() if line.strip()]
    for entry in manifest.entries:
        for test in entry.tests:
            assert (ROOT / test).is_file(), (entry.id, test)
        for glob in entry.applies_to:
            assert any(Path(path).full_match(glob) for path in files), (entry.id, glob)


def test_plan_prints_one_obligation_block_for_a_shared_evaluation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    entry = obligations.Entry(
        id="one",
        lane="fast",
        claim="The unit obligation holds.",
        applies_to=("scripts/unit.py",),
        tests=("scripts/tests/test_unit.py",),
        checks=(),
        owner="scripts/tests/test_unit.py",
        why="The unit witness answers the change.",
    )
    evaluation = obligations.evaluate(obligations.Manifest((entry,)), ["scripts/unit.py"])
    found = Selection(
        base="HEAD",
        changed=("scripts/unit.py",),
        tests=("scripts/tests/test_unit.py",),
        universe=2,
        importers=1,
        obligation_eval=evaluation,
    )
    frontend = Selection(
        base="HEAD",
        changed=(),
        tests=(),
        universe=2,
        importers=0,
        runner="frontend",
        obligation_eval=evaluation,
    )
    assert verify_changed.print_plan(found, frontend) == 0
    out = capsys.readouterr().out
    assert out.count("obligations: 1 selected / 0 skipped of 1 declared") == 1, out


def test_print_edition_change_selects_both_python_and_frontend_witnesses(
    tmp_path: Path,
) -> None:
    root = _repo(
        tmp_path,
        _entry(
            "print-edition",
            lane="print-a11y",
            globs=("scripts/unit.py",),
            tests=(
                "backend/tests/test_print.py",
                "frontend/src/lib/reader/PrintEdition.render.test.ts",
            ),
        ),
        files={
            "scripts/tests/test_unit.py": (
                "from scripts.unit import VALUE\n\ndef test_value():\n    assert VALUE == 1\n"
            ),
            "backend/tests/test_print.py": "def test_print():\n    pass\n",
            "frontend/src/lib/reader/PrintEdition.render.test.ts": "export {};\n",
        },
    )
    _write(root, "scripts/unit.py", "VALUE = 2\n")
    result = obligations.evaluate_changed(obligations.load(root), root, "HEAD")
    assert result.tests_for("pytest") == ("backend/tests/test_print.py",)
    assert result.tests_for("frontend") == ("frontend/src/lib/reader/PrintEdition.render.test.ts",)
    python = impact.select(root, "HEAD")
    assert "scripts/tests/test_unit.py" in python.tests
    assert "backend/tests/test_print.py" in python.tests
    assert "frontend/src/lib/reader/PrintEdition.render.test.ts" not in python.tests
    frontend = impact_frontend.select(root, "HEAD")
    assert frontend.tests == ("frontend/src/lib/reader/PrintEdition.render.test.ts",)
