"""Red-first proofs for the lane finish gate: order, writes, receipts and refusals.

Every test builds a real scratch git repo so cleanliness is measured by git itself, not stubbed.
The subprocess boundary is one injected runner; tree-derived pins are one injected writer.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lane_finish  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402
from harness.core.ran import Ran  # noqa: E402


def _git(root: Path, *args: str) -> str:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)
    return ran.stdout.strip()


def _repo(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "docs").mkdir()
    (root / "docs" / "a.md").write_text("# A\n\nbase page\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root, _git(root, "rev-parse", "HEAD")


class Harness:
    def __init__(
        self, root: Path, base: str, events: list[str], codes: dict[str, int] | None = None
    ):
        self.root = root
        self.base = base
        self.events = events
        self.codes = dict(codes or {})
        self.base_code = 0
        self.base_text = base + "\n"
        self.touch: str | None = None

    def __call__(self, argv, *, cwd=None, timeout=None, env=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        if any(str(a).endswith("static_changed.py") for a in argv):
            self.events.append("static_changed")
            return Ran(self.base_code, self.base_text, "refused", argv)
        if "verify-static-changed" in argv:
            self.events.append("verify-static-changed")
            if self.touch is not None:
                (self.root / self.touch).write_text("derived\n", encoding="utf-8")
            return Ran(
                self.codes.get("verify-static-changed", 0), "verify-static-changed: green", "", argv
            )
        raise AssertionError(argv)


def _pins(events: list[str], result: tuple[int, str] = (0, "pins unchanged")):
    def call(root: Path):
        events.append("derived-pins")
        return result

    return call


def test_clean_finish_runs_pins_then_static_gate_and_is_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 0
    out = capsys.readouterr().out
    assert events == ["static_changed", "derived-pins", "verify-static-changed"]
    assert "lane-finish: green" in out
    assert f"make lane-finish LANE=probe BASE={base}" in out
    assert _git(root, "status", "--porcelain", "--untracked-files=no") == ""


def test_dirty_tracked_edits_refuse_before_derived_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    (root / "docs" / "a.md").write_text("uncommitted edit\n", encoding="utf-8")
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    out = capsys.readouterr().out
    assert "commit" in out.lower() and "dirty" in out.lower()
    assert events == []


def test_check_only_runs_no_pins_and_does_not_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert (
        lane_finish.main(["--lane", "probe", "--base", base, "--check-only"], root=root, run=run)
        == 0
    )
    assert events == ["static_changed", "verify-static-changed"]
    assert "check-only" in capsys.readouterr().out


def test_uncommitted_derived_file_after_gate_is_red_until_committed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events)
    run.touch = "docs/a.md"
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    out = capsys.readouterr().out
    assert "uncommitted derived file" in out and "docs/a.md" in out
    assert "lane-finish: green" not in out


def test_a_failed_check_is_reported_and_never_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    step = "verify-static-changed"
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events, codes={step: 1})
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    out = capsys.readouterr().out
    assert f"{step}<" in out or f"{step} " in out
    assert "exit 1" in out and "lane-finish: red" in out
    assert "lane-finish: green" not in out


def test_failed_derived_pins_stay_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(
        lane_finish, "derived_pins", _pins(events, (1, "a pin needs a hand decision"))
    )
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    out = capsys.readouterr().out
    assert "derived-pins" in out and "exit 1" in out and "lane-finish: red" in out


def test_dry_run_plans_without_writing_or_checking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert (
        lane_finish.main(["--lane", "probe", "--base", base, "--dry-run"], root=root, run=run) == 0
    )
    out = capsys.readouterr().out
    assert "dry-run" in out and "verify-static-changed" in out
    assert events == ["static_changed"]


def test_exit_codes_distinguish_usage_refusal_and_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "../escape"], root=root, run=run) == 2
    assert "usage" in capsys.readouterr().out.lower()
    with pytest.raises(SystemExit) as caught:
        lane_finish.main([], root=root, run=run)
    assert caught.value.code == 2
    run.base_code = 2
    run.base_text = ""
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 2
    assert "NOT MEASURED" in capsys.readouterr().out
    run.base_code = 0
    run.base_text = "not-a-commit\n"
    assert lane_finish.main(["--lane", "probe", "--base", "not-a-commit"], root=root, run=run) == 2
    assert "not a commit" in capsys.readouterr().out
    run.base_code = 0
    run.base_text = base + "\n"
    run.codes["verify-static-changed"] = 2
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 2
    assert "NOT MEASURED" in capsys.readouterr().out
