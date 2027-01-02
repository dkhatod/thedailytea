"""Unified derived layer: one manifest, read-only check, atomic commit, per-wall refresh."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
import derived_conflict  # noqa: E402  # pyrefly: ignore[missing-import]
import land_train  # noqa: E402  # pyrefly: ignore[missing-import]
import merge_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive  # noqa: E402  # pyrefly: ignore[missing-import]
import test_tip_stamps as ts  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def _boom(*_args: object, **_kwargs: object) -> object:
    raise AssertionError("read-only mode must not call a refresh writer")


def test_manifest_is_canonical_and_covers_every_writer() -> None:
    rows = derive_manifest.manifest()
    assert [row.name for row in rows] == [
        "size pins",
        "concepts",
        "scripts inventory",
        "style rows",
        "face css",
        "script count",
        "reachable",
        "openapi codegen",
        "schema doc",
        "report page",
        "wall stamps",
    ]
    assert all(row.check and row.refresh and row.timeout > 0 for row in rows)
    assert {
        "docs/concepts.md",
        "scripts/concepts.json",
        "scripts/size_budgets.json",
        "scripts/tests/test_check_sizes_write_tree.py",
        "scripts/scripts_inventory.json",
        "scripts/tests/test_script_cli_imports.py",
        "scripts/reachable_pins.json",
        "frontend/src/lib/settingsV5/generated/styleRows.ts",
        "frontend/src/lib/generated/kindPolicy.ts",
        "frontend/src/lib/curated/curated-fonts.css",
        "frontend/static/fonts/curated/shipped-assets-pins.json",
        "openapi.json",
        "frontend/src/lib/api/generated/client.ts",
        "harness/report/report.md",
        "harness/report/report.html",
        "scripts/tip_stamps.json",
    } == derive_manifest.DERIVED_PATHS
    walls = rows[-1].walls
    assert {wall.name for wall in walls} == {wall.name for wall in tip_audit.WALLS}
    assert all(wall.refresh.endswith(f"--wall {wall.name}") for wall in walls)
    names = [row.name for row in rows]
    assert names.index("openapi codegen") < names.index("wall stamps")
    classes = {row.path: row.ownership_class for row in derive_manifest.OWNERSHIP}
    assert set(classes.values()) == {
        "tree",
        "line",
        "codegen",
        "commit",
        "section",
        "hand",
        "union",
    }
    assert classes[derive_manifest.STYLE_ROWS] == "tree"
    assert classes[derive_manifest.KIND_ROWS] == "tree"
    assert classes[derive_manifest.CURATED_FONTS] == "tree"
    assert classes[derive_manifest.CURATED_ASSET_PINS] == "tree"
    assert classes[derive_manifest.SCHEMA_DOC] == "section"
    assert derive_manifest.SCHEMA_DOC not in derive_manifest.DERIVED_PATHS
    assert {derive_manifest.SCHEMA_DOC} == derive_manifest.SECTION_PATHS
    assert derive_manifest.owner_for("scripts/export_style_rows.py") is None
    assert derive_manifest.ownership_class("frontend/src/lib/settingsV5/generated/new.ts") is None
    assert (
        classes["openapi.json"] == classes["frontend/src/lib/api/generated/client.ts"] == "codegen"
    )
    assert classes["scripts/view.py"] == classes["backend/vulture_baseline.txt"] == "hand"
    assert "docs/projection-layer-design.md" not in classes
    view = derive_manifest.owner_for("scripts/view.py")
    assert view is not None and view.owner == "source/scripts" and view.writer == "source"
    assert view.refresh == "" and view.check == ""
    codegen = derive_manifest.owner_for("openapi.json")
    assert codegen is not None and codegen.writer == "make docs-openapi"
    assert codegen.check == "make docs-drift" and codegen.refresh == "make docs-openapi"
    assert {
        "scripts/view.py",
        "backend/vulture_baseline.txt",
    } == derive_manifest.HAND_PATHS
    assert not (derive_manifest.HAND_PATHS & derive_manifest.DERIVED_PATHS)
    assert derive_manifest.changed_lines_are_pinned(
        "scripts/tests/test_script_cli_imports.py", ["EXPECTED = 199"]
    )
    assert not derive_manifest.changed_lines_are_pinned(
        "scripts/tests/test_script_cli_imports.py", ["def test_hand(): pass"]
    )
    assert derived_conflict.conflict_text_is_pinned(
        "scripts/tests/test_script_cli_imports.py",
        "<<<<<<< ours\nEXPECTED = 198\n=======\nEXPECTED = 199\n>>>>>>> theirs\n",
    )
    assert not derived_conflict.conflict_text_is_pinned(
        "scripts/tests/test_script_cli_imports.py",
        "<<<<<<< ours\nEXPECTED = 198\n=======\nEXPECTED = 199\ndef test_hand(): pass\n"
        ">>>>>>> theirs\n",
    )


def _git(repo: Path, *args: str) -> str:
    done = proc.run(("git", *args), cwd=repo)
    assert done.code == 0, done.stderr
    return str(done.stdout).strip()


def test_line_conflict_pinned_git_recognizes_two_pinned_hunks(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    rel = "scripts/tests/test_check_sizes_write_tree.py"

    def write(rows: str, written: str) -> None:
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            f'PINNED_ROWS_50 = "{rows}"\nSEPARATOR = 1\nPINNED_WRITTEN_50 = "{written}"\n',
            encoding="utf-8",
        )

    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "a@b.c")
    _git(repo, "config", "user.name", "t")
    write("1" * 64, "2" * 64)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    base = _git(repo, "rev-parse", "HEAD")
    _git(repo, "checkout", "-q", "-b", "ours", base)
    write("3" * 64, "4" * 64)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "ours")
    ours = _git(repo, "rev-parse", "HEAD")
    _git(repo, "checkout", "-q", "-b", "theirs", base)
    write("5" * 64, "6" * 64)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "theirs")
    theirs = _git(repo, "rev-parse", "HEAD")

    assert derived_conflict.line_conflict_pinned_git(repo, ours, theirs, rel) is True


def test_schema_section_keeps_hand_prose_and_owns_generated_block() -> None:
    begin, end = derive_manifest.SCHEMA_BEGIN, derive_manifest.SCHEMA_END
    schema = derive_manifest.owner_for(derive_manifest.SCHEMA_DOC)
    assert schema is not None and schema.markers == (begin, end)
    assert schema.pr_may_edit is True and schema.writer == "scripts/gen_schema_doc.py"
    before = f"# Schema\n\n{begin}\nold ddl\n{end}\n\nhand tail\n"
    after = f"# Schema\n\n{begin}\nnew ddl\n{end}\n\nhand tail\n"
    assert derive_manifest.section_hand_text(derive_manifest.SCHEMA_DOC, before) == (
        "# Schema\n\n\n\nhand tail\n"
    )
    assert (
        derive_manifest.section_generated_changed(derive_manifest.SCHEMA_DOC, before, after) is True
    )
    assert (
        derive_manifest.section_generated_changed(
            derive_manifest.SCHEMA_DOC, after, after + "\nmore hand\n"
        )
        is False
    )
    assert derive_manifest.section_hand_text(derive_manifest.SCHEMA_DOC, "no markers") is None


def test_documented_generated_paths_are_owned() -> None:
    documented = derive_manifest.documented_generated_paths(REPO)
    assert {
        "docs/concepts.md",
        "docs/schema.md",
        derive_manifest.STYLE_ROWS,
        derive_manifest.CURATED_FONTS,
        derive_manifest.CURATED_ASSET_PINS,
    } <= documented
    assert "docs/tooling.md" not in documented
    for path in documented:
        row = derive_manifest.owner_for(path)
        assert row is not None and row.ownership_class != derive_manifest.HAND_CLASS, path
    assert derive_manifest.manifest_problems(REPO) == []


def test_section_conflict_stops_and_unlisted_generated_path_stops(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "schema.md").write_text(
        f"{derive_manifest.SCHEMA_BEGIN}\nold\n{derive_manifest.SCHEMA_END}\n",
        encoding="utf-8",
    )
    assert derived_conflict.conflict_disposition(tmp_path, derive_manifest.SCHEMA_DOC)[0] == "stop"
    assert "section" in derived_conflict.predicted_label(derive_manifest.SCHEMA_DOC)
    unlisted = "frontend/src/lib/settingsV5/generated/newRows.ts"
    assert derived_conflict.conflict_disposition(tmp_path, unlisted) == ("stop", "NOT derived")


def test_the_drifted_derived_lists_are_gone() -> None:
    assert not hasattr(land_train, "DERIVED")
    assert not hasattr(merge_audit, "DERIVED")
    assert not hasattr(merge_audit, "DERIVED_LINES")
    assert "scripts/view.py" not in derive_manifest.DERIVED_PATHS
    assert "backend/vulture_baseline.txt" not in derive_manifest.DERIVED_PATHS
    assert "docs/projection-layer-design.md" not in derive_manifest.DERIVED_PATHS


def test_manifest_cli_prints_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert rederive.main(["--manifest"]) == 0
    data = json.loads(capsys.readouterr().out)
    stamps = data["artifacts"][-1]
    assert stamps["name"] == "wall stamps"
    assert {wall["name"] for wall in stamps["walls"]} == {wall.name for wall in tip_audit.WALLS}
    assert data["ownership"]["classes"] == [
        "tree",
        "line",
        "codegen",
        "commit",
        "section",
        "hand",
        "union",
    ]
    assert data["ownership"]["section_paths"] == [derive_manifest.SCHEMA_DOC]
    assert "scripts/view.py" in data["ownership"]["hand_paths"]
    assert rederive.main(["--ownership"]) == 0
    ownership = json.loads(capsys.readouterr().out)
    assert ownership["derived_paths"] == sorted(derive_manifest.DERIVED_PATHS)
    assert ownership["line_patterns"] == {
        path: list(patterns) for path, patterns in derive_manifest.LINE_PATTERNS.items()
    }


def test_check_runs_in_order_and_never_calls_a_refresh_writer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order: list[str] = []
    monkeypatch.setattr(rederive, "_clean", lambda root: True)
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    for name in (
        "_docs_check",
        "_script_count_check",
        "_reachable_check",
        "_openapi_codegen",
        "_schema_doc",
        "_report_check",
        "_stamps_check",
    ):
        monkeypatch.setattr(
            derive_manifest,
            name,
            lambda *args, step=name, **kwargs: (
                order.append(step) or (1 if step == "_reachable_check" else 0)
            ),
        )
    for name in (
        "_docs",
        "_script_count",
        "_reachable",
        "_openapi_codegen",
        "_schema_doc",
        "_report",
        "_stamps",
    ):
        monkeypatch.setattr(rederive, name, _boom)
    assert rederive.main(["--check"], root=Path(".")) == 1
    assert order == [
        "_docs_check",
        "_script_count_check",
        "_reachable_check",
        "_openapi_codegen",
        "_schema_doc",
        "_report_check",
        "_stamps_check",
    ]


def test_script_count_check_names_drift_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path
    (root / "scripts" / "tests").mkdir(parents=True)
    (root / "scripts" / "one.py").write_text("A = 1\n", encoding="utf-8")
    (root / "scripts" / "two.py").write_text("B = 2\n", encoding="utf-8")
    guard = root / "scripts" / "tests" / "test_script_cli_imports.py"
    guard.write_text("EXPECTED = 1\n", encoding="utf-8")
    before = guard.read_text(encoding="utf-8")
    assert derive_manifest._script_count_check(root) == 1
    assert guard.read_text(encoding="utf-8") == before
    assert "DRIFT EXPECTED 1 -> 2" in capsys.readouterr().out


def _git_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        assert tip_audit.git(*args, root=root) is not None
    for rel in (
        "scripts/scripts_inventory.json",
        "scripts/tip_stamps.json",
        "harness/report/report.md",
        "harness/report/report.html",
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("old\n", encoding="utf-8")
    (root / "README.md").write_text("base\n", encoding="utf-8")
    assert tip_audit.git("add", "-A", root=root) is not None
    assert tip_audit.git("commit", "-qm", "base", root=root) is not None
    return root


def _log(root: Path) -> list[str]:
    return list((tip_audit.git("log", "--oneline", root=root) or "").splitlines())


def _amend_head_dates(root: Path, author: str, committer: str) -> str:
    done = proc.run(
        ("git", "commit", "--amend", "--no-edit", "--date", author),
        cwd=root,
        env={**os.environ, "GIT_AUTHOR_DATE": author, "GIT_COMMITTER_DATE": committer},
    )
    assert done.code == 0, (done.stdout, done.stderr)
    return str(proc.run(("git", "show", "-s", "--format=%aI|%cI", "HEAD"), cwd=root).stdout).strip()


def test_commit_stamps_each_derived_commit_with_head_author_and_committer_dates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _git_repo(tmp_path)
    stamp = _amend_head_dates(root, "2020-01-11T08:00:00+00:00", "2020-01-12T09:30:00+00:00")
    assert stamp == "2020-01-11T08:00:00Z|2020-01-12T09:30:00Z"
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    monkeypatch.setattr(derive_manifest, "_openapi_codegen", lambda root, write: 0)
    monkeypatch.setattr(derive_manifest, "_schema_doc", lambda root, write: 0)
    monkeypatch.setattr(rederive, "_docs", lambda root, say: 0)
    monkeypatch.setattr(rederive, "_script_count", lambda root: 0)

    def reachable(root: Path) -> int:
        (root / "scripts" / "scripts_inventory.json").write_text("new\n", encoding="utf-8")
        return 0

    def report(root: Path, clean: bool) -> int:
        assert clean is True
        (root / "harness" / "report" / "report.md").write_text("new\n", encoding="utf-8")
        return 0

    def stamps(root: Path, clean: bool) -> int:
        assert clean is True
        (root / "scripts" / "tip_stamps.json").write_text("new\n", encoding="utf-8")
        return 0

    monkeypatch.setattr(rederive, "_reachable", reachable)
    monkeypatch.setattr(rederive, "_report", report)
    monkeypatch.setattr(rederive, "_stamps", stamps)
    monkeypatch.setattr(rederive, "_clean", lambda root: True)

    assert rederive.main(["--commit"], root=root) == 0
    commits = _log(root)
    assert len(commits) == 4
    for line in commits[:3]:
        sha = line.split()[0]
        made = proc.run(("git", "show", "-s", "--format=%aI|%cI", sha), cwd=root).stdout.strip()
        assert made == stamp
        who = proc.run(("git", "show", "-s", "--format=%an|%ae", sha), cwd=root).stdout.strip()
        assert who == "t|a@b.c"


def test_commit_refuses_when_head_date_provenance_is_unreadable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        assert tip_audit.git(*args, root=root) is not None
    for rel in (
        "scripts/scripts_inventory.json",
        "harness/report/report.md",
        "harness/report/report.html",
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("new\n", encoding="utf-8")
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    monkeypatch.setattr(derive_manifest, "_openapi_codegen", lambda root, write: 0)
    monkeypatch.setattr(derive_manifest, "_schema_doc", lambda root, write: 0)
    monkeypatch.setattr(rederive, "_docs", lambda root, say: 0)
    monkeypatch.setattr(rederive, "_script_count", lambda root: 0)
    monkeypatch.setattr(rederive, "_reachable", lambda root: 0)
    monkeypatch.setattr(rederive, "_report", lambda root, clean: 0)
    monkeypatch.setattr(rederive, "_stamps", lambda root, clean: 0)
    monkeypatch.setattr(rederive, "_clean", lambda root: True)

    assert rederive.main(["--commit"], root=root) == rederive.REFUSED
    assert "commit date provenance unreadable" in capsys.readouterr().out
    assert proc.run(("git", "rev-parse", "--verify", "--quiet", "HEAD"), cwd=root).code != 0
    assert proc.run(("git", "diff", "--cached", "--name-only"), cwd=root).stdout.strip() == ""


def test_commit_refreshes_and_commits_all_derived_in_one_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _git_repo(tmp_path)
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    monkeypatch.setattr(derive_manifest, "_openapi_codegen", lambda root, write: 0)
    monkeypatch.setattr(derive_manifest, "_schema_doc", lambda root, write: 0)
    monkeypatch.setattr(rederive, "_docs", lambda root, say: 0)
    monkeypatch.setattr(rederive, "_script_count", lambda root: 0)

    def reachable(root: Path) -> int:
        (root / "scripts" / "scripts_inventory.json").write_text("new\n", encoding="utf-8")
        return 0

    def report(root: Path, clean: bool) -> int:
        assert clean is True
        (root / "harness" / "report" / "report.md").write_text("new\n", encoding="utf-8")
        return 0

    def stamps(root: Path, clean: bool) -> int:
        assert clean is True
        (root / "scripts" / "tip_stamps.json").write_text("new\n", encoding="utf-8")
        return 0

    monkeypatch.setattr(rederive, "_reachable", reachable)
    monkeypatch.setattr(rederive, "_report", report)
    monkeypatch.setattr(rederive, "_stamps", stamps)
    monkeypatch.setattr(rederive, "_clean", lambda root: True)

    assert rederive.main(["--commit"], root=root) == 0
    out = capsys.readouterr().out
    assert "committed 3 derived refresh commit(s) in one run" in out
    assert len(_log(root)) == 4
    assert tip_audit.git("status", "--porcelain", root=root) == ""

    monkeypatch.setattr(rederive, "_reachable", lambda root: 0)
    monkeypatch.setattr(rederive, "_report", lambda root, clean: 0)
    monkeypatch.setattr(rederive, "_stamps", lambda root, clean: 0)
    head = _log(root)[0]
    assert rederive.main(["--commit"], root=root) == 0
    assert "nothing to commit" in capsys.readouterr().out
    assert _log(root)[0] == head


def test_schema_doc_step_is_fail_closed_and_part_of_manifest_checks(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    row = next(artifact for artifact in derive_manifest.manifest() if artifact.name == "schema doc")
    assert "--fresh-db" in row.check and "--fresh-db" in row.refresh
    import tools.schema_doc as schema_gate  # pyrefly: ignore[missing-import]

    monkeypatch.setattr(
        schema_gate,
        "run",
        lambda *args, **kwargs: (2, "[schema-doc] NOT MEASURED: no database reachable"),
    )
    assert derive_manifest._schema_doc(Path("."), write=False) == 2
    said = capsys.readouterr().out
    assert "NOT MEASURED" in said and "no database reachable" in said


def test_commit_refuses_and_writes_nothing_when_schema_doc_is_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _git_repo(tmp_path)
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    monkeypatch.setattr(rederive, "_docs", lambda root, say: 0)
    monkeypatch.setattr(rederive, "_script_count", lambda root: 0)
    monkeypatch.setattr(rederive, "_reachable", lambda root: 0)
    monkeypatch.setattr(derive_manifest, "_openapi_codegen", lambda root, write: 0)
    monkeypatch.setattr(derive_manifest, "_schema_doc", lambda root, write: 2)
    head = _log(root)[0]
    assert rederive.main(["--commit"], root=root) == 2
    assert _log(root)[0] == head


def test_commit_includes_schema_doc_writer_output_and_refuses_hand_edit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _git_repo(tmp_path)
    schema = root / "docs" / "schema.md"
    schema.parent.mkdir(parents=True)
    schema.write_text("# Schema\n<!-- GENERATED-DDL: begin -->\nold\n<!-- GENERATED-DDL: end -->\n")
    assert tip_audit.git("add", "-A", root=root) is not None
    assert tip_audit.git("commit", "-qm", "schema base", root=root) is not None
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    monkeypatch.setattr(rederive, "_docs", lambda root, say: 0)
    monkeypatch.setattr(rederive, "_script_count", lambda root: 0)
    monkeypatch.setattr(rederive, "_reachable", lambda root: 0)
    monkeypatch.setattr(rederive, "_report", lambda root, clean: 0)
    monkeypatch.setattr(rederive, "_stamps", lambda root, clean: 0)
    monkeypatch.setattr(rederive, "_clean", lambda root: True)

    monkeypatch.setattr(derive_manifest, "_openapi_codegen", lambda root, write: 0)

    def schema_write(root: Path, write: bool) -> int:
        assert write is True
        (root / "docs" / "schema.md").write_text(
            "# Schema\n<!-- GENERATED-DDL: begin -->\nnew\n<!-- GENERATED-DDL: end -->\n"
        )
        return 0

    monkeypatch.setattr(derive_manifest, "_schema_doc", schema_write)
    assert rederive.main(["--commit"], root=root) == 0
    assert "new" in schema.read_text()
    assert tip_audit.git("status", "--porcelain", root=root) == ""
    schema.write_text("hand edit\n")
    assert rederive.main(["--commit"], root=root) == 2
    assert schema.read_text() == "hand edit\n"


def test_commit_refuses_non_derived_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _git_repo(tmp_path)
    monkeypatch.setattr(derive_manifest, "manifest_problems", lambda root=None: [])
    (root / "README.md").write_text("lane edit\n", encoding="utf-8")
    monkeypatch.setattr(rederive, "_docs", _boom)
    head = _log(root)[0]
    assert rederive.main(["--commit"], root=root) == 2
    assert "README.md" in capsys.readouterr().out
    assert _log(root)[0] == head


def test_wall_selector_refreshes_only_named_stale_wall(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = ts._repo(tmp_path, monkeypatch)
    ts._table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), ts._reader(root, "sabotage")),
        ("parity", ("other.py",), ts._reader(root, "parity")),
    )
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    ts._commit(root, "second wall")
    assert ts._sign(root) == 0
    ts._commit(root, "certificate")
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    ts._commit(root, "both moved")
    ran = root.parent / "ran.log"

    assert tip_stamps.refresh(root, walls=frozenset({"sabotage"})) == 0
    out = capsys.readouterr().out
    assert "still stale" in out and "parity" in out
    assert ran.read_text(encoding="utf-8").splitlines() == ["sabotage"]
    assert ts._stamps(root)["sabotage"]["state"] == "green"
    ts._commit(root, "partial certificate")
    assert tip_stamps.refresh(root) == 0
    assert ran.read_text(encoding="utf-8").splitlines() == ["sabotage", "parity"]


def test_unknown_wall_selector_and_per_wall_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(tip_stamps, "RUN_CAP", 2.0)
    monkeypatch.setattr(tip_stamps, "WALL_CAPS", {"sabotage": 1.0})
    assert tip_stamps.wall_cap("sabotage") == 1.0
    assert tip_stamps.wall_cap("parity") == 2.0
    monkeypatch.setattr(tip_stamps, "RUN_CAP", 0.5)
    assert tip_stamps.wall_cap("sabotage") == 0.5

    root = ts._repo(tmp_path, monkeypatch)
    assert tip_stamps.main(["--refresh", "--wall", "nope"], root=root) == 2
    assert "unknown wall" in capsys.readouterr().err

    ts._table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), ts._reader(root, "sabotage", sleep=1.2)),
    )
    assert ts._sign(root) == 0
    ts._commit(root, "certificate")
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    ts._commit(root, "moved")
    monkeypatch.setattr(tip_stamps, "RUN_CAP", 900.0)
    monkeypatch.setattr(tip_stamps, "WALL_CAPS", {"sabotage": 0.2})
    assert tip_stamps.refresh(root, walls=frozenset({"sabotage"})) == 2
    assert "sabotage" in capsys.readouterr().err
