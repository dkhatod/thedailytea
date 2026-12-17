"""The frozen red list of `scripts/tests` cannot grow, and cannot absorb a fix (known_reds.py).

**Why this file exists.** `scripts/tests` ran in no workflow, and 21 of its tests were red on the
tip with twelve of them — `test_sabotage.py` — red for a day. The fix is a list pinned by name
(`scripts/tests/known_reds.toml`) and a check that refuses both directions of drift. A ratchet that
is only exercised by the night it guards is a ratchet whose own refusal nobody has seen, so these
tests build the junit shape pytest emits and run the check against **the committed list**, proving
all three verdicts on one input each:

1. **the shipped list is green** — a report in which exactly the frozen ids fail reads exit 0
   (the list is empty since 16 Dec, so the report is the all-green one and the check still reads 0);
2. **a new id is red** — the same report with one extra failure is `NEW RED`;
3. **a silent fix is red** — a non-empty list whose frozen id passes is `FIXED`, because a list
   that absorbs an improvement is the defect inverted.

The report is generated here rather than committed, so a shrinking list shrinks the fixture with
it — a committed report would be a second copy of the same fact, and the first thing to drift.
"""

from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import known_reds  # noqa: E402


def _case(node_id: str, passes: bool) -> ET.Element:
    """One `<testcase>` in the shape pytest's junit writer emits: a dotted classname, no `file`."""
    file, *rest = node_id.split("::")
    classname = ".".join([*file.removesuffix(".py").split("/"), *rest[:-1]])
    case = ET.Element("testcase", {"classname": classname, "name": rest[-1]})
    if not passes:
        ET.SubElement(case, "failure", {"message": "synthetic"})
    return case


def _report(tmp_path: Path, results: dict[str, bool]) -> Path:
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", {"tests": str(len(results))})
    for node_id, passes in results.items():
        suite.append(_case(node_id, passes))
    path = tmp_path / "report.xml"
    path.write_text(ET.tostring(root, encoding="unicode"))
    return path


def test_the_shipped_list_reads_green_against_a_report_of_itself(tmp_path: Path) -> None:
    known = known_reds.load()
    # `assert known, "an empty list is legal only once the suite is green; then this test says so"`
    # was dropped in `e4b11dd43` because the list is empty since 16 Dec and this test still has to
    # read the shipped empty list green; the nightly's `NEW RED` plus a full green suite replace it.
    report = _report(
        tmp_path, dict.fromkeys(known, False) | {"scripts/tests/test_x.py::test_ok": True}
    )
    assert known_reds.main(["--report", str(report)]) == known_reds.OK


def test_a_red_that_is_not_on_the_list_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    known = known_reds.load()
    report = _report(
        tmp_path,
        dict.fromkeys(known, False) | {"scripts/tests/test_known_reds.py::test_new": False},
    )
    assert known_reds.main(["--report", str(report)]) == known_reds.FINDING
    out = capsys.readouterr().out
    assert "NEW RED  scripts/tests/test_known_reds.py::test_new" in out
    assert "1 new red(s), 0 fixed-but-listed" in out


def test_a_listed_red_that_goes_green_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A synthetic row: the shipped list is empty since 16 Dec, and the refusal must still be proved.
    fixed = "scripts/tests/test_x.py::test_frozen"
    path = tmp_path / "list.toml"
    path.write_text(f'[[red]]\nid = "{fixed}"\nreason = "a reason"\n')
    report = _report(tmp_path, {fixed: True})
    assert known_reds.main(["--list", str(path), "--report", str(report)]) == known_reds.FINDING
    out = capsys.readouterr().out
    assert f"FIXED    {fixed}" in out, "a row that stayed after its fix is the defect inverted"
    assert "delete its row in the same commit" in out


def test_zero_new_over_an_empty_report_is_not_a_green(tmp_path: Path) -> None:
    empty = tmp_path / "empty.xml"
    empty.write_text("<?xml version='1.0'?><testsuites/>")
    assert known_reds.main(["--report", str(empty)]) == known_reds.NOT_MEASURED
    assert known_reds.main(["--report", str(tmp_path / "absent.xml")]) == known_reds.NOT_MEASURED


def test_a_row_without_a_reason_is_a_config_error(tmp_path: Path) -> None:
    path = tmp_path / "list.toml"
    path.write_text('[[red]]\nid = "scripts/tests/test_x.py::test_y"\n')
    with pytest.raises(known_reds.ConfigError, match="needs `id` and `reason`"):
        known_reds.load(path)
    assert known_reds.main(["--list", str(path), "--report", str(path)]) == known_reds.CONFIG


def test_a_duplicate_id_is_a_config_error(tmp_path: Path) -> None:
    path = tmp_path / "list.toml"
    row = '[[red]]\nid = "scripts/tests/test_x.py::test_y"\nreason = "a reason"\n'
    path.write_text(row + row)
    with pytest.raises(known_reds.ConfigError, match="listed twice"):
        known_reds.load(path)


def test_a_junit_classname_resolves_to_the_node_id_pytest_prints() -> None:
    """junit carries a dotted classname and no `file`; the id is what `--deselect` prints."""
    assert known_reds.node_id("scripts.tests.test_known_reds", "test_x") == (
        "scripts/tests/test_known_reds.py::test_x"
    )


def test_the_cli_runs_as_a_child_without_pythonpath() -> None:
    """`nightly.yml` runs `uv run python scripts/known_reds.py` with no PYTHONPATH.

    Importing `known_reds` inside pytest hides the import order: pytest puts the repo root on
    `sys.path`, so `from harness.core import proc` resolves there. The nightly child has only
    `scripts/` on `sys.path`; an import above the `ROOT` insert dies with
    `ModuleNotFoundError: No module named 'harness'`.
    """
    env = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    ran = proc.run(
        [sys.executable, str(REPO / "scripts/known_reds.py"), "--help"], cwd=REPO, env=env
    )
    assert ran.code == 0, f"known_reds.py as a child: rc {ran.code}\n{ran.stderr}"
    assert "ModuleNotFoundError" not in str(ran.stderr)
    assert "usage" in str(ran.stdout).lower()


def test_the_nightly_runs_the_suite_and_keeps_its_output(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The job is the invoker: a ratchet nothing runs is a list, and an unkept run is unread."""
    workflow = yaml.safe_load((REPO / ".github/workflows/nightly.yml").read_text())
    steps = workflow["jobs"]["scripts-tests"]["steps"]
    runs = "\n".join(str(step.get("run", "")) for step in steps)
    assert "scripts/known_reds.py" in runs, "the nightly no longer runs the frozen red check"
    kept = [
        step for step in steps if str(step.get("uses", "")).startswith("actions/upload-artifact")
    ]
    assert kept, "the nightly keeps no artifact: a red the next morning cannot be read"
    assert kept[0].get("if") == "always()", "the artifact must survive the red it is evidence for"

    seen: list[tuple[str, ...]] = []

    def fake(argv, *, cwd=None, timeout=None):
        seen.append(tuple(str(a) for a in argv))
        return Ran(0, "", "", tuple(argv))

    monkeypatch.setattr(known_reds.proc, "run", fake)
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)
    assert known_reds.run(tmp_path / "report.xml") == 0
    argv = seen[-1]
    assert argv[:3] == (sys.executable, "-m", "pytest")
    assert argv[argv.index("-n") + 1] == "auto"
    assert argv[argv.index("--dist") + 1] == "loadfile"
    assert argv[argv.index("-p") + 1] == "no:randomly"
    assert any(a.startswith("--junitxml=") for a in argv)
    monkeypatch.setenv("LAND_SUITE_WORKERS", "4")
    assert known_reds.run(tmp_path / "report.xml") == 0
    assert seen[-1][seen[-1].index("-n") + 1] == "4"
    monkeypatch.setenv("LAND_SUITE_WORKERS", "two")
    assert known_reds.main([]) == known_reds.CONFIG
    assert "LAND_SUITE_WORKERS" in capsys.readouterr().err
