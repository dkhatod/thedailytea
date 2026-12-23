"""The prepush gate's wiring and behaviour: compose owners, print every stage, bound failures.

The gate is a thin entrypoint over existing owners, so these tests drive the real signatures:
a fake runner answers the two local stages and the base check, a fake floor stands in for
land_check where the question is prepush's own ordering, and one test pins the default floor
to land_check.run_checks with the corpus stage off.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]
import prepush  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_changed  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts.impact import Selection  # noqa: E402  # pyrefly: ignore[missing-import]

BASE = "7e6fecb9d"


class FakeRun:
    """Answers by command prefix and records every call."""

    def __init__(self, **codes: int | tuple[int, str]) -> None:
        self.codes = codes
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: object) -> Ran:
        words = tuple(str(word) for word in argv)
        self.calls.append(words)
        answer: int | tuple[int, str] = 0
        if "rev-parse" in words:
            answer = self.codes.get("revparse", 0)
        elif words[:3] == ("git", "diff", "--check"):
            answer = self.codes.get("diff", 0)
        elif any("check_examples.py" in word for word in words):
            answer = self.codes.get(
                "examples", (3, "113 examples, 0 ran, 0 unrunnable, 0 disagreed\n")
            )
        elif any("size_pins.py" in word for word in words):
            answer = self.codes.get("size_pins", 0)
        elif any("tip_stamps.py" in word for word in words):
            answer = self.codes.get("tip_stamps", 0)
        else:
            answer = self.codes.get("other", 0)
        code, out = answer if isinstance(answer, tuple) else (int(answer), "")
        return Ran(code, out, "", words)


def _no_fe(_root: Path, _base: str) -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def test_makefile_prepush_target_wires_script_base_and_args() -> None:
    """Make is the one caller of the new entrypoint and passes BASE only when typed."""
    text = (REPO / "Makefile").read_text(encoding="utf-8")
    recipe = text.split("\nprepush:\n", 1)[1].split("\n\n", 1)[0]
    assert "uv run python scripts/prepush.py" in recipe, recipe
    assert "$(CALLER_BASE_ARG)" in recipe and "$(ARGS)" in recipe, recipe
    row = explain_targets.non_gate("prepush")
    assert row is not None, "prepush needs one classification in explain_targets/explain_non_gates"
    provenance = {item.target for item in explain_targets.PROVENANCE}
    assert "prepush" in provenance, "every make target needs one PROVENANCE row"


def test_makefile_verify_fast_keeps_local_fail_fast_and_gives_fallback_all_failures() -> None:
    """The selected path is already non-x; the whole-suite fallback exports 0 to drop -x."""
    text = (REPO / "Makefile").read_text(encoding="utf-8")
    assert "VERIFY_FAIL_FAST ?= 1" in text
    assert "$(if $(filter 0,$(VERIFY_FAIL_FAST)),,-x)" in text


def test_dry_run_resolves_base_and_lists_stages_without_running_checks(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = FakeRun()
    called: list[tuple[object, ...]] = []

    def floor(*args: object, **kwargs: object) -> int:
        called.append((args, kwargs))
        return 0

    code = prepush.main(["--base", BASE, "--dry-run"], run=run, floor=floor)
    assert code == 0
    out = capsys.readouterr().out
    assert f"prepush: dry-run — base {BASE}" in out, out
    for stage in prepush.land_check.CHECK_STAGES:
        if stage == "corpus-quality":
            assert "corpus-quality · skipped" in out, out
        else:
            assert stage in out, out
    assert "scripts/rederive.py" in out and "git diff --check" in out, out
    assert "scripts/check_examples.py --no-run" in out, out
    assert not called, "dry-run must not call the floor"
    assert not any("check_examples" in " ".join(call) for call in run.calls), run.calls


def test_no_base_refusal_is_not_measured(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        prepush.static_changed,
        "base_for",
        lambda explicit: ("", "no upstream configured — pass BASE=<sha>", "merge-base"),
    )
    called: list[object] = []
    code = prepush.main([], run=FakeRun(), floor=lambda *a, **k: called.append(a) or 0)
    assert code == prepush.NOT_MEASURED
    assert not called
    captured = capsys.readouterr()
    assert "NOT MEASURED" in captured.err and "no upstream configured" in captured.err


def test_invalid_base_is_not_measured_not_red(capsys: pytest.CaptureFixture[str]) -> None:
    called: list[object] = []
    code = prepush.main(
        ["--base", "HEAD"], run=FakeRun(), floor=lambda *a, **k: called.append(a) or 0
    )
    assert code == prepush.NOT_MEASURED
    assert not called
    assert "not a commit sha" in capsys.readouterr().err
    missing = prepush.main(
        ["--base", BASE], run=FakeRun(revparse=2), floor=lambda *a, **k: called.append(a) or 0
    )
    assert missing == prepush.NOT_MEASURED and not called


def test_all_stages_run_and_a_red_beats_a_not_measured_floor(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = FakeRun(
        diff=(2, "docs/x.md:11: blank line at end of file\n"),
        examples=(
            3,
            "113 examples, 0 ran, 1 unrunnable, 0 disagreed\n"
            "docs/x.md  make nope  -  0  unrunnable\n",
        ),
    )
    seen: list[tuple[str, dict[str, Any]]] = []

    def floor(base: str, **kwargs: Any) -> int:
        seen.append((base, kwargs))
        return prepush.NOT_MEASURED

    code = prepush.main(["--base", BASE], run=run, floor=floor)
    assert code == prepush.RED
    assert [call[0] for call in seen] == [BASE]
    out = capsys.readouterr().out
    assert "prepush: diff-check" in out and "exit 1" in out, out
    assert "git exit 2" in out, out
    assert "diff: docs/x.md:11: blank line at end of file" in out, out
    assert "prepush: docs-examples" in out and "1 documented command(s) unrunnable" in out
    assert "example: " in out, out
    assert "prepush: corpus-quality · skipped" in out, out
    assert "prepush: floor" in out and "exit 2" in out, out
    assert "prepush: red — 2 stage(s) red (diff-check, docs-examples)" in out, out
    assert "also NOT MEASURED: floor" in out, out
    assert "scripts/rederive.py" in out, out


def test_floor_not_measured_alone_returns_two_and_says_not_measured(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = FakeRun(examples=(3, "113 examples, 0 ran, 0 unrunnable, 0 disagreed\n"))
    code = prepush.main(["--base", BASE], run=run, floor=lambda *a, **k: prepush.NOT_MEASURED)
    assert code == prepush.NOT_MEASURED
    out = capsys.readouterr().out
    assert "prepush: exit 2 — NOT MEASURED: floor" in out, out
    assert "prepush: red" not in out, out


def test_default_floor_is_land_check_without_the_slow_corpus_stage(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen: list[tuple[tuple[object, ...], dict[str, Any]]] = []

    def run_checks(*args: object, **kwargs: object) -> int:
        seen.append((args, kwargs))
        return 0

    monkeypatch.setattr(prepush.land_check, "run_checks", run_checks)
    run = FakeRun(examples=(3, "113 examples, 0 ran, 0 unrunnable, 0 disagreed\n"))
    assert prepush.main(["--base", BASE], run=run) == 0
    assert seen and seen[0][0][0] == BASE, seen
    assert seen[0][1].get("include_corpus") is False, seen
    assert "prepush: green" in capsys.readouterr().out


@pytest.mark.parametrize("git_code", [1, 2])
def test_diff_check_maps_any_git_nonzero_to_red(git_code: int) -> None:
    code, detail = prepush.diff_check(
        BASE, REPO, FakeRun(diff=(git_code, "docs/x.md:3: trailing whitespace.\n"))
    )
    assert code == prepush.RED
    assert f"git exit {git_code}" in detail, detail
    assert "whitespace/EOF red" in detail, detail
    assert "diff: docs/x.md:3: trailing whitespace." in detail, detail
    clean = prepush.diff_check(BASE, REPO, FakeRun())
    assert clean[0] == 0 and "clean" in clean[1]
    missing = prepush.diff_check(BASE, REPO, FakeRun(diff=(127, "no such tool: git\n")))
    assert missing[0] == prepush.NOT_MEASURED and "NOT MEASURED" in missing[1], missing


def test_docs_examples_unexpected_exit_is_red_not_not_measured() -> None:
    code, detail = prepush.docs_examples(
        REPO,
        FakeRun(examples=(2, "113 examples, 0 ran, 0 unrunnable, 0 disagreed\nwrite failed\n")),
    )
    assert code == prepush.RED and "exit 2" in detail, detail


def test_docs_examples_refuses_unrunnable_and_never_passes_unmeasured() -> None:
    green = prepush.docs_examples(
        REPO, FakeRun(examples=(3, "113 examples, 0 ran, 0 unrunnable, 0 disagreed\n"))
    )
    assert green[0] == 0 and "0 unrunnable" in green[1]
    red = prepush.docs_examples(
        REPO,
        FakeRun(
            examples=(
                3,
                "113 examples, 0 ran, 2 unrunnable, 0 disagreed\n"
                "docs/a.md  make nope  -  0  unrunnable\n",
            )
        ),
    )
    assert red[0] == prepush.RED and "2 documented command(s) unrunnable" in red[1]
    unknown = prepush.docs_examples(REPO, FakeRun(examples=(3, "no summary here\n")))
    assert unknown[0] == prepush.NOT_MEASURED and "no unrunnable count" in unknown[1]


@pytest.mark.parametrize(
    ("content", "needle"),
    [
        ("ok \n", "trailing whitespace"),
        ("ok\n\n", "new blank line at EOF"),
    ],
)
def test_real_git_diff_check_red_fails_prepush_nonzero_non_two(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    content: str,
    needle: str,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args: str) -> str:
        done = proc.run(("git", *args), cwd=repo, timeout=30)
        assert done.code == 0, done.stderr
        return str(done.stdout).strip()

    git("init", "-q")
    (repo / "a.txt").write_text("ok\n", encoding="utf-8")
    git("add", "a.txt")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    (repo / "a.txt").write_text(content, encoding="utf-8")

    def real_git_green_examples(argv: tuple[str, ...], **kwargs: object) -> Ran:
        words = tuple(str(word) for word in argv)
        if any("check_examples.py" in word for word in words):
            return Ran(3, "113 examples, 0 ran, 0 unrunnable, 0 disagreed\n", "", words)
        if any("size_pins.py" in word for word in words):
            return Ran(0, "size-pins: fixture green\n", "", words)
        return proc.run(argv, **kwargs)

    code = prepush.main(
        ["--base", base],
        root=repo,
        run=real_git_green_examples,
        floor=lambda *a, **k: 0,
    )
    assert code == prepush.RED, code
    out = capsys.readouterr().out
    assert "prepush: diff-check" in out and "exit 1" in out, out
    assert "whitespace/EOF red" in out and "git exit 2" in out, out
    assert needle in out, out
    assert "prepush: red — 1 stage(s) red (diff-check)" in out, out


def test_derived_selection_runs_both_light_gates_without_base_or_floor(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = FakeRun(
        size_pins=(
            1,
            "size-pins: scripts/size_budgets.json: scripts/check_doc_citations.py recorded"
            " 410 -> merged 409 lines (filtered --write)\n",
        ),
        tip_stamps=(
            0,
            "wall-signal: 4 wall(s) current at abcdef123 — scripts/tip_stamps.json matches"
            " every wall's input digest\n",
        ),
    )
    seen_floor: list[object] = []
    code = prepush.main(
        ["--derived"], run=run, floor=lambda *a, **k: seen_floor.append((a, k)) or 0
    )
    assert code == prepush.RED
    assert not seen_floor, "the light selection never touches the heavy floor"
    assert run.calls == [
        (sys.executable, "scripts/size_pins.py", "--check"),
        (sys.executable, "scripts/tip_stamps.py", "--signal"),
    ], run.calls
    out = capsys.readouterr().out
    assert "prepush: size-pins" in out and "exit 1" in out, out
    assert "check_doc_citations.py recorded 410 -> merged 409" in out, out
    assert "prepush: wall-signal" in out and "exit 0" in out, out
    assert "prepush: red — 1 stage(s) red (size-pins)" in out, out


def test_derived_selection_maps_size_pin_refusal_to_red_and_shallow_signal_to_not_measured(
    capsys: pytest.CaptureFixture[str],
) -> None:
    refused = FakeRun(
        size_pins=(2, "size-pins: REFUSED — merged 410 exceeds recorded 409\n"),
        tip_stamps=(0, "wall-signal: 4 wall(s) current at abcdef123\n"),
    )
    code = prepush.main(["--derived"], run=refused, floor=lambda *a, **k: 0)
    assert code == prepush.RED
    out = capsys.readouterr().out
    assert "prepush: size-pins" in out and "exit 1" in out, out
    assert "REFUSED" in out, out

    shallow = FakeRun(
        size_pins=(0, "size-pins: budgets match\n"),
        tip_stamps=(2, "wall-signal: NOT MEASURED at abc — shallow checkout\n"),
    )
    code = prepush.main(["--derived"], run=shallow, floor=lambda *a, **k: 0)
    assert code == prepush.NOT_MEASURED
    out = capsys.readouterr().out
    assert "prepush: wall-signal" in out and "exit 2" in out, out
    assert "NOT MEASURED" in out, out


def test_derived_dry_run_prints_owners_and_runs_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = FakeRun()
    seen_floor: list[object] = []
    code = prepush.main(
        ["--derived", "--dry-run"], run=run, floor=lambda *a, **k: seen_floor.append(a) or 0
    )
    assert code == 0
    assert run.calls == [] and not seen_floor
    out = capsys.readouterr().out
    assert "prepush: dry-run — derived selection" in out, out
    assert "scripts/size_pins.py --check" in out, out
    assert "scripts/tip_stamps.py --signal" in out, out
    assert "heavy lock" in out.lower(), out


def test_full_prepush_runs_size_pins_early_and_leaves_wall_signal_to_the_floor(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = FakeRun(examples=(3, "113 examples, 0 ran, 0 unrunnable, 0 disagreed\n"))
    seen: list[tuple[str, dict[str, Any]]] = []
    code = prepush.main(
        ["--base", BASE],
        run=run,
        floor=lambda base, **kwargs: seen.append((base, kwargs)) or 0,
    )
    assert code == 0
    assert seen and seen[0][0] == BASE, seen
    assert (sys.executable, "scripts/size_pins.py", "--check") in run.calls, run.calls
    assert not [call for call in run.calls if "tip_stamps.py" in " ".join(call)], (
        "the floor owns wall-signal in a full run; prepush must not run it twice"
    )
    out = capsys.readouterr().out
    assert "prepush: size-pins" in out, out


def test_derived_size_pins_catches_a_real_stale_budget_red_then_green(tmp_path: Path) -> None:
    import test_size_pins as size_fixture  # pyrefly: ignore[missing-import]

    root = size_fixture._fixture(tmp_path)
    probe = root / "backend/tests/probe.py"
    probe.write_text(size_fixture._lines(90, "P"), encoding="utf-8")
    red_rows = prepush.run_derived(root, proc.run, entries=(prepush.SIZE_PINS,))
    assert len(red_rows) == 1
    name, code, detail = red_rows[0]
    assert name == "size-pins" and code == prepush.RED, red_rows
    assert "probe.py" in detail and "100" in detail and "90" in detail, detail
    probe.write_text(size_fixture._lines(100, "P"), encoding="utf-8")
    green_rows = prepush.run_derived(root, proc.run, entries=(prepush.SIZE_PINS,))
    assert green_rows[0][0] == "size-pins" and green_rows[0][1] == 0, green_rows


def test_verify_changed_whole_suite_fallback_exports_no_fail_fast(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(verify_changed, "_record_shadow", lambda *a, **k: None)
    monkeypatch.setattr(verify_changed, "_record_selection", lambda *a, **k: None)
    calls: list[tuple[tuple[str, ...], dict[str, Any]]] = []

    def runner(argv: tuple[str, ...], **kwargs: Any) -> SimpleNamespace:
        calls.append((tuple(argv), kwargs))
        return SimpleNamespace(returncode=0)

    selection = Selection(
        base="HEAD",
        changed=("scripts/mod.py",),
        tests=(),
        universe=10,
        importers=0,
        fallback="no importer: nothing static reaches scripts/mod.py",
    )
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=runner,
        select_fe=_no_fe,
        select=lambda _root, _base: selection,
    )
    assert code == 0
    fallback = [kwargs for argv, kwargs in calls if argv == ("make", "verify-fast")]
    assert fallback, calls
    assert fallback[-1]["env"]["VERIFY_FAIL_FAST"] == "0", fallback[-1]
