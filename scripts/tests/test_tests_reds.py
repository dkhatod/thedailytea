"""A red selected run names its counts and its failing tests — never only `selected N of M`."""

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import tests_cmd  # noqa: E402  # pyrefly: ignore[missing-import]
import tests_reds  # noqa: E402  # pyrefly: ignore[missing-import]

TAIL = (
    "F..\nFAILED a/test_one.py::test_bad - AssertionError: 1 == 2\n"
    "ERROR a/test_two.py::test_err - fixture 'db' not found\n1 failed, 2 passed in 0.5s\n"
)
BAD = "   FAILED a/test_one.py::test_bad - AssertionError: 1 == 2"
ERR = "   ERROR a/test_two.py::test_err - fixture 'db' not found"


def test_the_red_lines_are_pytests_own_indented_once_each_and_capped() -> None:
    assert tests_reds.red_lines(TAIL + TAIL) == [BAD, ERR], "pytest's lines, once each, no counts"
    many = "".join(f"FAILED a/test_x.py::test_{i} - no\n" for i in range(30))
    assert len(tests_reds.red_lines(many)) == tests_reds.RED_SHOWN
    assert tests_reds.red_lines("2 passed in 0.1s\n") == [], "a green run has no red line"


def test_a_red_selected_run_also_prints_bounded_assertion_excerpts() -> None:
    text = (
        TAIL
        + "E   AssertionError: 41 != 15\n"
        + "\n".join(f"E   assert {index} == {index}" for index in range(10))
        + "\n"
    )
    lines = tests_reds.red_lines(text)
    assert BAD in lines and ERR in lines
    caught = [line for line in lines if line.startswith("   AssertionError") or "assert " in line]
    assert any("41 != 15" in line for line in caught), lines
    assert len(caught) == tests_reds.ASSERTION_SHOWN, lines
    assert all(len(line) <= tests_reds.ASSERTION_WIDTH + 3 for line in caught), lines


def test_the_observers_hidden_logs_are_read_and_plain_output_is_left_alone(tmp_path: Path) -> None:
    logs = tmp_path / "run1" / "logs"
    logs.mkdir(parents=True)
    (logs / "stdout.log").write_text(TAIL, encoding="utf-8")
    seen = tests_reds.with_observer_logs(f"verdict=unknown\nsummary={logs.parent}/summary.json\n")
    assert tests_reds.red_lines(seen, 1) == [BAD], "observe captures the child's lines; read them"
    assert tests_reds.with_observer_logs("no observer\n") == "no observer\n"


def test_a_red_selected_run_prints_every_nodeid_pytest_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    probe = tmp_path / "test_probe.py"
    probe.write_text("".join(f"def test_b{i}(): assert 0\n" for i in range(3)), encoding="utf-8")
    assert tests_cmd.main(["--files", str(probe), "--mem", "1500", "--timeout", "120"]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("tests: 0 passed, 3 failed"), out
    failed = [one for one in out[1:] if one.startswith("   FAILED ")]
    assert len(failed) == 3 and all("test_probe.py::test_b" in one for one in failed), out
