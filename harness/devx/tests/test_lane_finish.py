"""Red-first proofs for the lane finish gate: order, writes, receipts and refusals.

Every test builds a real scratch git repo so tracked-ness and context-map freshness are measured
by git itself, not stubbed. The subprocess boundary is one injected runner; context-map commands
reach the real scripts/context_map.py, and derived pins are the one injected writer.
"""

from __future__ import annotations

import contextlib
import io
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
from scripts import context_map  # noqa: E402

GOOD_LOG = """# probe — work log

## LOG

```jsonl
{"t": "2026-12-20T03:00:00Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make explain", "exit": 0, "why": "started"}
```

## 10. Tools I did not use, and why

- `make cost` — `not_needed`: no heavy run.
"""


def _git(root: Path, *args: str) -> str:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)
    return ran.stdout.strip()


def _write_map(root: Path) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        assert context_map.main(["--root", str(root), "--write"]) == 0


def _map_check(root: Path) -> int:
    with contextlib.redirect_stdout(io.StringIO()):
        return context_map.main(["--root", str(root), "--check"])


def _repo(tmp_path: Path, *, log_text: str = GOOD_LOG, stale: bool = False) -> tuple[Path, str]:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "docs").mkdir()
    (root / "docs" / "a.md").write_text("# A\n\nbase page\n", encoding="utf-8")
    worklog = root / "evidence" / "worklogs" / "lanes" / "probe.md"
    worklog.parent.mkdir(parents=True)
    worklog.write_text(log_text, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    base = _git(root, "rev-parse", "HEAD")
    _write_map(root)
    _git(root, "add", "evidence/context-map.json")
    _git(root, "commit", "-qm", "map")
    if stale:
        (root / "docs" / "a.md").write_text(
            "# A\n\nbase page\n\nchanged after map\n", encoding="utf-8"
        )
        _git(root, "add", "docs/a.md")
        _git(root, "commit", "-qm", "edit after map")
    return root, base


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

    def __call__(self, argv, *, cwd=None, timeout=None, env=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        if any(str(a).endswith("static_changed.py") for a in argv):
            self.events.append("static_changed")
            return Ran(self.base_code, self.base_text, "refused", argv)
        if any(str(a).endswith("context_map.py") for a in argv):
            index = next(i for i, a in enumerate(argv) if str(a).endswith("context_map.py"))
            args = list(argv[index + 1 :])
            write = "--write" in args
            self.events.append("context-map-write" if write else "context-map-check")
            box = io.StringIO()
            with contextlib.redirect_stdout(box):
                code = context_map.main([*args, "--root", str(self.root)])
            return Ran(code, box.getvalue(), "", argv)
        if any(str(a).endswith("worklog_lint.py") for a in argv):
            self.events.append("log-lint")
            return Ran(self.codes.get("log-lint", 0), "LOG: ok", "", argv)
        if "verify-static-changed" in argv:
            self.events.append("verify-static-changed")
            return Ran(
                self.codes.get("verify-static-changed", 0), "verify-static-changed: green", "", argv
            )
        raise AssertionError(argv)


def _pins(events: list[str], result: tuple[int, str] = (0, "pins unchanged")):
    def call(root: Path):
        events.append("derived-pins")
        return result

    return call


def test_stale_map_is_refreshed_last_then_red_until_committed_and_green_after(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path, stale=True)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    assert events == [
        "static_changed",
        "derived-pins",
        "context-map-write",
        "log-lint",
        "verify-static-changed",
        "context-map-check",
    ]
    out = capsys.readouterr().out
    assert "context-map-write" in out and "commit" in out.lower()
    assert "lane-finish: green" not in out
    assert _map_check(root) == 0
    _git(root, "add", "evidence/context-map.json")
    _git(root, "commit", "-qm", "map last")
    events.clear()
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 0
    assert events == [
        "static_changed",
        "derived-pins",
        "context-map-write",
        "log-lint",
        "verify-static-changed",
        "context-map-check",
    ]
    out = capsys.readouterr().out
    assert "lane-finish: green" in out
    assert _git(root, "status", "--porcelain", "--untracked-files=no") == ""


LOG_ONLY = GOOD_LOG.split("## 10.")[0]
S10_ONLY = GOOD_LOG.split("## LOG")[0] + GOOD_LOG[GOOD_LOG.index("## 10.") :]


@pytest.mark.parametrize(("log_text", "needle"), [(LOG_ONLY, "## 10"), (S10_ONLY, "`## LOG`")])
def test_missing_worklog_blocks_are_caught_before_any_write(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    log_text: str,
    needle: str,
) -> None:
    root, base = _repo(tmp_path, log_text=log_text, stale=True)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    before = (root / "evidence" / "context-map.json").read_bytes()
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    out = capsys.readouterr().out
    assert needle in out
    assert "make lane-start" in out and "docs/harness/WORKLOG.md" in out
    assert events == []
    assert (root / "evidence" / "context-map.json").read_bytes() == before


def test_an_untracked_worklog_is_not_a_finished_tip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    worklog = root / "evidence" / "worklogs" / "lanes" / "probe.md"
    _git(root, "rm", "-q", "evidence/worklogs/lanes/probe.md")
    _git(root, "commit", "-qm", "drop worklog")
    worklog.parent.mkdir(parents=True, exist_ok=True)
    worklog.write_text(GOOD_LOG, encoding="utf-8")
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    out = capsys.readouterr().out
    assert "not tracked" in out and "context-map indexes tracked files only" in out
    assert events == []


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


def test_tracked_edit_after_map_is_caught_by_check_only_without_writing(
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
    assert events == ["static_changed", "log-lint", "verify-static-changed", "context-map-check"]
    assert "check-only" in capsys.readouterr().out
    (root / "docs" / "a.md").write_text("# A\n\nedited after map\n", encoding="utf-8")
    _git(root, "add", "docs/a.md")
    _git(root, "commit", "-qm", "tracked edit after map")
    before = (root / "evidence" / "context-map.json").read_bytes()
    events.clear()
    assert (
        lane_finish.main(["--lane", "probe", "--base", base, "--check-only"], root=root, run=run)
        == 1
    )
    out = capsys.readouterr().out
    assert "STALE" in out and "context-map-check" in out
    assert "lane-finish: green" not in out
    assert events == ["static_changed", "log-lint", "verify-static-changed", "context-map-check"]
    assert (root / "evidence" / "context-map.json").read_bytes() == before
    assert _git(root, "status", "--porcelain", "--untracked-files=no") == ""


def test_no_changes_is_green_with_a_receipt_and_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 0
    out = capsys.readouterr().out
    assert "lane-finish: green" in out
    assert f"make lane-finish LANE=probe BASE={base}" in out
    assert "context-map-check" in out and "verify-static-changed" in out and "log-lint" in out
    assert _git(root, "status", "--porcelain", "--untracked-files=no") == ""


@pytest.mark.parametrize("step", ["log-lint", "verify-static-changed"])
def test_a_failed_check_is_reported_and_never_green(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    step: str,
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events, codes={step: 1})
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    out = capsys.readouterr().out
    assert f"{step}<" in out or f"{step} " in out
    assert "exit 1" in out and "lane-finish: red" in out
    assert "lane-finish: green" not in out


def test_failed_derived_pins_block_the_map_refresh_and_stay_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path, stale=True)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(
        lane_finish, "derived_pins", _pins(events, (1, "a pin needs a hand decision"))
    )
    before = (root / "evidence" / "context-map.json").read_bytes()
    assert lane_finish.main(["--lane", "probe", "--base", base], root=root, run=run) == 1
    out = capsys.readouterr().out
    assert "derived-pins" in out and "exit 1" in out and "lane-finish: red" in out
    assert "context-map-write" not in events
    assert (root / "evidence" / "context-map.json").read_bytes() == before


def test_dry_run_plans_without_writing_or_checking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path, stale=True)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    before = (root / "evidence" / "context-map.json").read_bytes()
    assert (
        lane_finish.main(["--lane", "probe", "--base", base, "--dry-run"], root=root, run=run) == 0
    )
    out = capsys.readouterr().out
    assert "dry-run" in out and "context_map.py --write" in out and "verify-static-changed" in out
    assert events == ["static_changed"]
    assert (root / "evidence" / "context-map.json").read_bytes() == before
    assert _map_check(root) == 1


def test_exit_codes_distinguish_usage_refusal_and_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, base = _repo(tmp_path)
    events: list[str] = []
    run = Harness(root, base, events)
    monkeypatch.setattr(lane_finish, "derived_pins", _pins(events))
    assert lane_finish.main(["--lane", "../escape"], root=root, run=run) == 2
    invalid = capsys.readouterr().out.lower()
    assert "usage" in invalid or "filename" in invalid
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
