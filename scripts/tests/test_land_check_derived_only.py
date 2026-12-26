"""Integration-owned derived-only PRs run the exact integration floor, never a skip.

PR #280 changed nine derived paths and no source. A pull_request floor forced source mode and
false-redded on docs/concepts.md. The detector reads the real changed paths vs base and manifest
ownership; any source, hand, mixed or unknown path stays source mode (fail-closed), while a
derived-only change set runs the exact checks and still reds on stale derived artifacts.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

BEGIN = "<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->"
END = "<!-- GENERATED-DDL: end -->"
PIN_TEST = (
    'PINNED_ROWS_50 = "' + "0" * 64 + '"\n'
    'PINNED_WRITTEN_50 = "' + "0" * 64 + '"\n'
    'PINNED_BUDGETS = "' + "0" * 64 + '"\n'
    "\n"
    "def test_hand():\n"
    "    pass\n"
)
PIN_TEST_NEXT = (
    'PINNED_ROWS_50 = "' + "1" * 64 + '"\n'
    'PINNED_WRITTEN_50 = "' + "1" * 64 + '"\n'
    'PINNED_BUDGETS = "' + "1" * 64 + '"\n'
    "\n"
    "def test_hand():\n"
    "    pass\n"
)
IMPORTS_TEST = "EXPECTED = 212\n\ndef test_hand():\n    pass\n"
IMPORTS_TEST_NEXT = "EXPECTED = 213\n\ndef test_hand():\n    pass\n"
IMPORTS_TEST_HAND = "EXPECTED = 212\n\ndef test_hand():\n    assert True\n"
IMPORTS_TEST_NEXT_HAND = "EXPECTED = 213\n\ndef test_hand():\n    assert True\n"
PIN_TEST_NEXT_HAND = PIN_TEST_NEXT.replace("    pass\n", "    assert True\n")
BASE_FILES: dict[str, str] = {
    "docs/concepts.md": "old concepts\n",
    "scripts/concepts.json": '{"old": 1}\n',
    "scripts/reachable_pins.json": '{"pinned": {"old": 1}}\n',
    "scripts/scripts_inventory.json": '{"old": 1}\n',
    "scripts/size_budgets.json": '{"old": 1}\n',
    "scripts/size_debt_reasons.json": '{"scripts/land_check.py": "old reason"}\n',
    "scripts/tests/test_check_sizes_write_tree.py": PIN_TEST,
    "scripts/tests/test_script_cli_imports.py": IMPORTS_TEST,
    "scripts/tip_stamps.json": '{"old": 1}\n',
    "docs/schema.md": f"# Schema\n{BEGIN}\nold ddl\n{END}\nhand prose\n",
    "scripts/view.py": "VALUE = 1\n",
    "backend/vulture_baseline.txt": "old baseline\n",
    "backend/app/core/foo.py": "VALUE = 1\n",
    "docs/tooling.md": "old tooling\n",
}
PR280_CHANGES: dict[str, str] = {
    "docs/concepts.md": "new concepts\n",
    "scripts/concepts.json": '{"new": 2}\n',
    "scripts/reachable_pins.json": '{"pinned": {"new": 1}}\n',
    "scripts/scripts_inventory.json": '{"new": 2}\n',
    "scripts/size_budgets.json": '{"new": 2}\n',
    "scripts/size_debt_reasons.json": '{"scripts/land_check.py": "merged-tip refresh"}\n',
    "scripts/tests/test_check_sizes_write_tree.py": PIN_TEST_NEXT,
    "scripts/tests/test_script_cli_imports.py": IMPORTS_TEST_NEXT,
    "scripts/tip_stamps.json": '{"new": 2}\n',
}


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(root: Path, *args: str) -> str:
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
        timeout=120,
    )
    assert done.code == 0, (args, done.stdout, done.stderr)
    return str(done.stdout)


def _repo(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "repo"
    for rel, text in BASE_FILES.items():
        _write(root, rel, text)
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root, _git(root, "rev-parse", "HEAD").strip()


def _reset(root: Path) -> None:
    for rel, text in BASE_FILES.items():
        _write(root, rel, text)


def _apply_280(root: Path) -> None:
    for rel, text in PR280_CHANGES.items():
        _write(root, rel, text)


def _apply_280_plus(root: Path, rel: str, text: str) -> None:
    _apply_280(root)
    _write(root, rel, text)


def test_280_style_derived_only_changed_paths_are_integration_owned_derived_only(
    tmp_path: Path,
) -> None:
    root, base = _repo(tmp_path)
    _apply_280(root)
    assert derive_gate.integration_owned_derived_only(root, base) is True
    assert derive_gate.pull_request_source(base, root=root) is False


@pytest.mark.parametrize(
    "rel, text, expected",
    [
        ("docs/concepts.md", "new concepts\n", True),
        (
            "docs/schema.md",
            f"# Schema\n{BEGIN}\nnew ddl\n{END}\nhand prose\n",
            True,
        ),
        (
            "docs/schema.md",
            f"# Schema\n{BEGIN}\nold ddl\n{END}\nnew hand prose\n",
            False,
        ),
        ("scripts/tests/test_script_cli_imports.py", IMPORTS_TEST_NEXT, True),
        ("scripts/tests/test_script_cli_imports.py", IMPORTS_TEST_HAND, False),
        ("scripts/size_debt_reasons.json", '{"scripts/land_check.py": "new"}\n', False),
    ],
)
def test_derived_content_moves_classify_but_hand_only_or_ledger_only_stays_source(
    tmp_path: Path, rel: str, text: str, expected: bool
) -> None:
    root, base = _repo(tmp_path)
    _write(root, rel, text)
    assert derive_gate.integration_owned_derived_only(root, base) is expected


@pytest.mark.parametrize(
    "rel, text",
    [
        ("scripts/tests/test_script_cli_imports.py", IMPORTS_TEST_NEXT_HAND),
        ("scripts/tests/test_check_sizes_write_tree.py", PIN_TEST_NEXT_HAND),
        ("docs/schema.md", f"# Schema\n{BEGIN}\nnew ddl\n{END}\nnew hand prose\n"),
        ("docs/schema.md", "# Schema\nnew ddl\nhand prose\n"),
        ("docs/schema.md", f"# Schema\n{BEGIN}\n{BEGIN}\nnew ddl\n{END}\nhand prose\n"),
        ("docs/schema.md", f"# Schema\n{BEGIN}\nnew ddl\n{END}\n{END}\nhand prose\n"),
    ],
)
def test_same_path_mixed_hand_and_derived_edits_or_broken_markers_stay_source_mode(
    tmp_path: Path, rel: str, text: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    _apply_280_plus(root, rel, text)
    assert derive_gate.integration_owned_derived_only(root, base) is False
    assert derive_gate.pull_request_source(base, root=root) is True


def test_derived_path_plus_the_size_reason_ledger_is_still_derived_only(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    _write(root, "docs/concepts.md", "new concepts\n")
    _write(root, "scripts/size_debt_reasons.json", '{"scripts/land_check.py": "new"}\n')
    assert derive_gate.integration_owned_derived_only(root, base) is True


@pytest.mark.parametrize(
    "rel, text",
    [
        ("backend/app/core/foo.py", "VALUE = 2\n"),
        ("scripts/view.py", "VALUE = 2\n"),
        ("docs/tooling.md", "new tooling\n"),
    ],
)
def test_mixed_source_hand_or_unknown_path_stays_source_mode(
    tmp_path: Path, rel: str, text: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    _apply_280_plus(root, rel, text)
    assert derive_gate.integration_owned_derived_only(root, base) is False
    assert derive_gate.pull_request_source(base, root=root) is True


def test_source_pr_changing_a_derived_path_still_fails_the_source_gate(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    _apply_280(root)
    _write(root, "backend/app/core/foo.py", "VALUE = 2\n")
    problems = derive_gate.derived_path_problems(root, base)
    assert any("docs/concepts.md" in one and "source PR" in one for one in problems), problems


def test_invalid_base_or_empty_change_set_fails_closed_to_source_mode(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    assert derive_gate.integration_owned_derived_only(root, base) is False
    _apply_280(root)
    assert derive_gate.integration_owned_derived_only(root, "0" * 40) is False
    assert derive_gate.integration_owned_derived_only(root, "") is False


def test_pull_request_source_mode_routes_only_proven_derived_only_to_integration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    _apply_280(root)
    assert derive_gate.pull_request_source(base, root=root) is False
    _write(root, "backend/app/core/foo.py", "VALUE = 2\n")
    assert derive_gate.pull_request_source(base, root=root) is True
    _reset(root)
    _write(root, "backend/app/core/foo.py", "VALUE = 2\n")
    assert derive_gate.pull_request_source(base, root=root) is True
    _apply_280(root)
    monkeypatch.setenv(derive_gate.SOURCE_ONLY_ENV, "0")
    assert derive_gate.pull_request_source(base, root=root) is False
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    assert derive_gate.pull_request_source(base, root=root) is False


def test_main_selects_integration_for_derived_only_pull_request_and_source_otherwise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    seen: list[tuple[str | None, str | None, bool | None]] = []
    monkeypatch.setattr(
        land_check,
        "run_checks",
        lambda chosen, **kw: seen.append((chosen, kw.get("lane"), kw.get("source"))) or 0,
    )
    monkeypatch.setattr(derive_gate, "ROOT", root)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)
    _apply_280(root)
    assert land_check.main(["--base", base]) == 0
    assert seen[-1] == (base, None, False)
    _write(root, "backend/app/core/foo.py", "VALUE = 2\n")
    assert land_check.main(["--base", base]) == 0
    assert seen[-1] == (base, None, True)
    _reset(root)
    _apply_280(root)
    monkeypatch.setenv(derive_gate.MODE_ENV, "source")
    assert land_check.main(["--base", base]) == 0
    assert seen[-1] == (base, None, True)
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    assert land_check.main(["--base", base, "--source"]) == 0
    assert seen[-1] == (base, None, True)
    _reset(root)
    _write(root, "backend/app/core/foo.py", "VALUE = 2\n")
    assert land_check.main(["--base", base]) == 0
    assert seen[-1] == (base, None, True)


def test_derived_only_integration_floor_runs_exact_checks_and_reds_on_stale_artifacts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    calls: list[tuple[tuple[str, ...], dict[str, str]]] = []
    stale = {"on": False}

    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        joined = " ".join(argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, base + "\n", "", argv)
            if argv[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", argv)
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", argv)
            return proc.run(argv, cwd=cwd, timeout=timeout)
        calls.append((argv, dict(env or {})))
        if stale["on"] and "rederive.py" in joined:
            return Ran(
                1,
                "rederive: concepts — DRIFT docs/concepts.md -- run rederive.py\n",
                "",
                argv,
            )
        return Ran(0, "ok\n", "", argv)

    assert land_check.run_checks(base, root=root, run=fake, include_corpus=False, source=False) == 0
    joined = {" ".join(argv) for argv, _env in calls}
    assert any("tip_stamps.py" in one and "--signal" in one for one in joined), joined
    assert not any("derive_gate.py walls" in one for one in joined), joined
    assert any("verify_changed.py" in one and "--base" in one for one in joined), joined
    assert any(
        "check_sizes.py" in one and "--changed" in one and "--base" in one for one in joined
    ), joined
    assert not any("derive_gate.py sizes" in one for one in joined), joined
    assert any("rederive.py" in one and "--source-check" not in one for one in joined), joined
    assert any("tip-audit" in one and "ARGS=--require-tip" in one for one in joined), joined
    owner_env = next(env for argv, env in calls if any("verify_changed.py" in a for a in argv))
    assert owner_env.get(derive_gate.MODE_ENV) == "integration"
    out = capsys.readouterr().out
    assert "source mode: wall certificates deferred" not in out, out
    assert "land-check: green — 8 of 8 step(s) green against" in out, out
    calls.clear()
    stale["on"] = True
    assert land_check.run_checks(base, root=root, run=fake, include_corpus=False, source=False) == 1
    red = capsys.readouterr().out
    assert "land-check: pins" in red and "exit 1" in red, red
    assert "DRIFT docs/concepts.md" in red, red
    assert "red — 1 of 8 step(s) red against" in red, red


WAVE_SOURCE_MSG = "wave source-only: PR #270 @ ee1dfef2d0"
WAVE_DERIVED_MSG = "chore(derived): refresh tree-derived artifacts"


def _commit(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", message)
    return _git(root, "rev-parse", "HEAD").strip()


def _pull_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.delenv(derive_gate.MODE_ENV, raising=False)
    monkeypatch.delenv(derive_gate.SOURCE_ONLY_ENV, raising=False)


def _wave_commits(root: Path) -> None:
    _write(root, "backend/app/core/foo.py", "VALUE = 2\n")
    _commit(root, WAVE_SOURCE_MSG)
    _write(root, "docs/concepts.md", "new concepts\n")
    _write(root, "scripts/concepts.json", '{"new": 2}\n')
    _commit(root, WAVE_DERIVED_MSG)


def test_wave_materialized_source_plus_derived_pr_routes_to_integration_floor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    _wave_commits(root)
    _pull_request(monkeypatch)
    assert derive_gate.pull_request_source(base, root=root) is False
    assert derive_gate.integration_owned_derived_only(root, base) is False
    assert derive_gate.wave_materialized_derived_refresh(root, base) is True
    # why: source gate unchanged; forced source mode names the derived path · scripts/derive_gate.py
    assert any("docs/concepts.md" in one for one in derive_gate.derived_path_problems(root, base))


@pytest.mark.parametrize(
    "commits",
    [
        (
            (
                WAVE_SOURCE_MSG,
                (
                    ("backend/app/core/foo.py", "VALUE = 2\n"),
                    ("docs/concepts.md", "new concepts\n"),
                ),
            ),
        ),
        (
            (WAVE_SOURCE_MSG, (("backend/app/core/foo.py", "VALUE = 2\n"),)),
            (
                WAVE_DERIVED_MSG,
                (("scripts/tests/test_script_cli_imports.py", IMPORTS_TEST_NEXT_HAND),),
            ),
        ),
        (
            (WAVE_SOURCE_MSG, (("backend/app/core/foo.py", "VALUE = 2\n"),)),
            (
                WAVE_DERIVED_MSG,
                (
                    ("docs/concepts.md", "new concepts\n"),
                    ("backend/app/core/foo.py", "VALUE = 3\n"),
                ),
            ),
        ),
        (
            ("feat: source only", (("backend/app/core/foo.py", "VALUE = 2\n"),)),
            (
                WAVE_DERIVED_MSG,
                (
                    ("docs/concepts.md", "new concepts\n"),
                    ("scripts/concepts.json", '{"new": 2}\n'),
                ),
            ),
        ),
    ],
)
def test_real_source_pr_shapes_stay_source_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, commits: tuple
) -> None:
    root, base = _repo(tmp_path)
    for message, changes in commits:
        for rel, text in changes:
            _write(root, rel, text)
        _commit(root, message)
    _pull_request(monkeypatch)
    assert derive_gate.pull_request_source(base, root=root) is True


def test_branch_name_never_routes_a_source_pr_to_integration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    _git(root, "checkout", "-qb", "wave/source-only-e70e7fbf6")
    _write(root, "backend/app/core/foo.py", "VALUE = 2\n")
    _write(root, "docs/concepts.md", "new concepts\n")
    _commit(root, WAVE_SOURCE_MSG)
    _pull_request(monkeypatch)
    assert derive_gate.pull_request_source(base, root=root) is True
    assert any("docs/concepts.md" in one for one in derive_gate.derived_path_problems(root, base))


def test_main_selects_integration_for_wave_pr_and_source_for_real_source_pr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    seen: list[tuple[str | None, str | None, bool | None]] = []
    monkeypatch.setattr(
        land_check,
        "run_checks",
        lambda chosen, **kw: seen.append((chosen, kw.get("lane"), kw.get("source"))) or 0,
    )
    monkeypatch.setattr(derive_gate, "ROOT", root)
    _pull_request(monkeypatch)
    _wave_commits(root)
    assert land_check.main(["--base", base]) == 0
    assert seen[-1] == (base, None, False)
    _git(root, "reset", "--hard", base)
    _write(root, "backend/app/core/foo.py", "VALUE = 2\n")
    _write(root, "docs/concepts.md", "new concepts\n")
    _commit(root, "feat: source with derived path")
    assert land_check.main(["--base", base]) == 0
    assert seen[-1] == (base, None, True)
