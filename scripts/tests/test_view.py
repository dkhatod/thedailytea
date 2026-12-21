"""`make view`: one read verb, two views byte-identical to the pages they stand in for.

The census brief is `explain`'s brief, the census `--full` is `explain --map`, and the walls page
is `tip-audit`'s page. The refusals are the other half: an unknown view and an empty store exit 2
with the absence named, never an empty table with exit 0.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
for _path in (str(SCRIPTS), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import explain  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_gates  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import view  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def _run(script: str, *args: str) -> proc.Ran:
    return proc.run([sys.executable, script, *args], cwd=ROOT, timeout=180)


def test_census_brief_is_explain_brief_byte_for_byte() -> None:
    got = _run("scripts/view.py", "census")
    want = _run("scripts/explain.py")
    assert got.code == want.code == 0, (got.stderr, want.stderr)
    assert got.stdout == want.stdout
    assert len(got.stdout.encode("utf-8")) <= view.BRIEF_BUDGET_BYTES


def test_census_full_is_explain_map_byte_for_byte() -> None:
    got = _run("scripts/view.py", "census", "--full")
    want = _run("scripts/explain.py", "--map")
    assert got.code == want.code == 0, (got.stderr, want.stderr)
    assert got.stdout == want.stdout
    assert len(got.stdout.encode("utf-8")) == view.BY_NAME["census"].full_budget_bytes


def test_walls_page_is_tip_audit_byte_for_byte() -> None:
    got = _run("scripts/view.py", "walls")
    want = _run("scripts/tip_audit.py")
    assert got.code == want.code
    assert got.stdout == want.stdout


@pytest.mark.parametrize("name", ["census", "walls"])
def test_json_is_valid_jsonl_one_object_per_row(name: str) -> None:
    ran = _run("scripts/view.py", name, "--json")
    lines = ran.stdout.splitlines()
    assert lines, f"view {name} --json printed no rows"
    rows = [json.loads(line) for line in lines]
    assert all(isinstance(row, dict) for row in rows)
    expected = {
        "census": {"kind", "id"},
        "walls": {"wall", "number", "sha", "state"},
    }[name]
    for row in rows:
        assert expected <= set(row), f"view {name} --json row lost {expected - set(row)}"
    assert len(rows) == len(view.BY_NAME[name].query())
    assert len(rows) == len({json.dumps(row, sort_keys=True) for row in rows}), "duplicate rows"


def test_census_rows_are_the_whole_explain_catalogue() -> None:
    rows = view.BY_NAME["census"].query()
    kinds = {str(row["kind"]) for row in rows}
    assert kinds == {"gate", "alias", "non-gate"}
    assert len(rows) == (
        len(explain_gates.GATES) + len(explain_targets.ALIASES) + len(explain_targets.NON_GATES)
    )


def test_unknown_view_refuses_with_exit_2(capsys: pytest.CaptureFixture[str]) -> None:
    code = view.main(["no-such-view"])
    out = capsys.readouterr()
    assert code == 2
    assert out.out == "", "a refusal must not print a page"
    assert "no-such-view" in out.err and "census" in out.err


def test_no_view_and_conflicting_flags_refuse_with_exit_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert view.main([]) == 2
    capsys.readouterr()
    with pytest.raises(SystemExit) as stopped:
        view.main(["census", "--full", "--json"])
    assert stopped.value.code == 2


def test_empty_store_refuses_rather_than_answering_empty(tmp_path: Path, capsys) -> None:
    code = view.main(["census"], root=tmp_path)
    out = capsys.readouterr()
    assert code == 2 and out.out == ""
    assert "missing" in out.err and "Makefile" in out.err

    for rel in view.BY_NAME["census"].reads:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    code = view.main(["census"], root=tmp_path)
    out = capsys.readouterr()
    assert code == 2 and out.out == ""
    assert "empty" in out.err and "nothing to read" in out.err


@pytest.mark.parametrize("name", sorted(view.BY_NAME))
@pytest.mark.parametrize(
    "mode,flags", [("brief", ()), ("full", ("--full",)), ("json", ("--json",)), ("map", ("--map",))]
)
def test_every_mode_carries_the_tools_exit_code(
    name: str,
    mode: str,
    flags: tuple[str, ...],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if name == "census":
        monkeypatch.setattr(explain, "render_census", lambda *a, **k: (3, "drifted"))
        expected = 3
    else:
        audit = tip_audit.Audit()
        audit.red("anchors", "probe", f"red store probe ({mode})")
        audit.walls.append(("sabotage", "60", "0" * 12, "red", f"red probe ({mode})"))
        audit.staleness_checked = True
        monkeypatch.setattr(view, "_audit", lambda: audit)
        expected = 1
    assert view.main([name, *flags]) == expected, f"{name} {mode} dropped the tool's exit code"
    assert capsys.readouterr().out != ""


def test_walls_json_empty_rows_refuse_with_named_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    audit = tip_audit.Audit()
    audit.staleness_checked = True
    calls: list[int] = []
    monkeypatch.setattr(view, "_audit", lambda: calls.append(1) or audit)
    assert view.main(["walls", "--json"]) == 2
    out = capsys.readouterr()
    assert len(calls) == 1
    assert out.out == ""
    assert "walls has no rows to print" in out.err
