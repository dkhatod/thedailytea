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
    assert "scripts/rederive.py --check" in out and "git diff --check" in out, out
    assert "scripts/check_examples.py --no-run" in out, out
    assert "not reproduced locally" in out, out
    assert "gh workflow run nightly.yml --ref revamp/backend-revamp" in out, out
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
    assert callable(seen[0][1].get("run")), seen
    assert "prepush: green" in capsys.readouterr().out


def test_read_only_run_converts_only_the_rederive_pin_call_to_check() -> None:
    run = FakeRun()
    wrapped = prepush.read_only_run(run)
    wrapped((sys.executable, "scripts/rederive.py"), cwd=REPO, timeout=600)
    assert run.calls[-1] == (sys.executable, "scripts/rederive.py", "--check"), run.calls
    wrapped(("git", "diff", "--name-only", BASE), cwd=REPO, timeout=60)
    assert run.calls[-1] == ("git", "diff", "--name-only", BASE), run.calls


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
    no_count = prepush.docs_examples(REPO, FakeRun(examples=(2, "write failed\n")))
    assert no_count[0] == prepush.RED and "exit 2" in no_count[1], no_count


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


NIGHTLY_FIXTURE = """name: nightly
run-name: ${{ github.event.inputs.ref || github.ref_name }}
on:
  schedule:
    - cron: "17 8 * * *"
  workflow_dispatch:
    inputs:
      ref:
        description: explicit ref
        default: ""
        type: string
concurrency:
  group: nightly-${{ github.event.inputs.ref || github.ref_name }}
jobs:
  e2e:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.inputs.ref || github.sha }}
  coverage:
    runs-on: ubuntu-latest
    concurrency:
      group: nightly-lake-${{ github.event.inputs.ref || github.ref_name }}
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.inputs.ref || github.sha }}
      - name: Find previous nightly lake
        env:
          REF_NAME: ${{ github.event.inputs.ref || github.ref_name }}
        run: |
          jq -r --arg branch "$REF_NAME" \
            '.workflow_runs[] | select(.display_title == $branch) | .id'
  slow-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.inputs.ref || github.sha }}
  drills:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.inputs.ref || github.sha }}
  schemathesis:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.inputs.ref || github.sha }}
"""

VERIFY_FIXTURE = """name: verify
on:
  workflow_dispatch:
  pull_request:
  push:
    branches: [main, "land/**"]
concurrency:
  group: verify-${{ github.event_name }}-${{ github.ref }}
jobs:
  backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha || github.sha }}
  static:
    runs-on: ubuntu-latest
    steps: []
  frontend:
    runs-on: ubuntu-latest
    steps: []
  e2e:
    runs-on: ubuntu-latest
    steps: []
  security:
    runs-on: ubuntu-latest
    steps: []
  docker-boot:
    runs-on: ubuntu-latest
    steps: []
  env-matrix:
    runs-on: ubuntu-latest
    steps: []
  land-suite:
    runs-on: ubuntu-latest
    steps: []
"""


def _workflows(tmp_path: Path, nightly: str, verify: str) -> Path:
    folder = tmp_path / ".github" / "workflows"
    folder.mkdir(parents=True)
    (folder / "nightly.yml").write_text(nightly, encoding="utf-8")
    (folder / "verify.yml").write_text(verify, encoding="utf-8")
    return tmp_path


def test_workflow_audit_accepts_explicit_revamp_dispatch_and_no_duplicate_triggers(
    tmp_path: Path,
) -> None:
    root = _workflows(tmp_path, NIGHTLY_FIXTURE, VERIFY_FIXTURE)
    code, lines = prepush.audit_workflows(root)
    assert code == 0, lines
    text = "\n".join(lines)
    assert "workflow_dispatch" in text and "ref" in text
    assert "gh workflow run nightly.yml --ref revamp/backend-revamp" in text
    assert "lane push absent" in text


def test_workflow_audit_flags_duplicate_lane_push_and_missing_dispatch_ref(tmp_path: Path) -> None:
    nightly = NIGHTLY_FIXTURE.replace('default: ""', "default: main")
    verify = VERIFY_FIXTURE.replace('branches: [main, "land/**"]', 'branches: [main, "lane/**"]')
    root = _workflows(tmp_path, nightly, verify)
    code, lines = prepush.audit_workflows(root)
    assert code == prepush.RED, lines
    text = "\n".join(lines)
    assert "lane/**" in text
    assert "ref input" in text


def test_workflow_audit_rejects_old_split_ref_fallback(tmp_path: Path) -> None:
    nightly = NIGHTLY_FIXTURE.replace(
        "group: nightly-${{ github.event.inputs.ref || github.ref_name }}",
        "group: nightly-${{ github.event.inputs.ref || github.ref }}",
    ).replace(
        "group: nightly-lake-${{ github.event.inputs.ref || github.ref_name }}",
        "group: nightly-lake-${{ github.event.inputs.ref || github.ref }}",
    )
    root = _workflows(tmp_path, nightly, VERIFY_FIXTURE)
    code, lines = prepush.audit_workflows(root)
    assert code == prepush.RED, lines
    text = "\n".join(lines)
    assert "canonical ref key" in text


def test_workflow_audit_rejects_head_branch_lake_lineage(tmp_path: Path) -> None:
    nightly = NIGHTLY_FIXTURE.replace(
        "select(.display_title == $branch)", "select(.head_branch == $branch)"
    )
    root = _workflows(tmp_path, nightly, VERIFY_FIXTURE)
    code, lines = prepush.audit_workflows(root)
    assert code == prepush.RED, lines
    assert "canonical ref key" in "\n".join(lines)


def test_workflow_audit_rejects_missing_run_name_ref_key(tmp_path: Path) -> None:
    nightly = NIGHTLY_FIXTURE.replace(
        "run-name: ${{ github.event.inputs.ref || github.ref_name }}", "run-name: nightly"
    )
    root = _workflows(tmp_path, nightly, VERIFY_FIXTURE)
    code, lines = prepush.audit_workflows(root)
    assert code == prepush.RED, lines
    assert "run-name" in "\n".join(lines)


def test_workflow_audit_rejects_missing_schedule_and_unguarded_push(tmp_path: Path) -> None:
    no_schedule = NIGHTLY_FIXTURE.replace('  schedule:\n    - cron: "17 8 * * *"\n', "")
    root = _workflows(tmp_path, no_schedule, VERIFY_FIXTURE)
    code, lines = prepush.audit_workflows(root)
    assert code == prepush.RED, lines
    text = "\n".join(lines)
    assert "no schedule cron trigger" in text and "MISSING cron trigger" in text
    bare_push = VERIFY_FIXTURE.replace('  push:\n    branches: [main, "land/**"]\n', "  push:\n")
    root = _workflows(tmp_path / "bare", NIGHTLY_FIXTURE, bare_push)
    code, lines = prepush.audit_workflows(root)
    assert code == prepush.RED, lines
    assert "branch filters" in "\n".join(lines)


def test_dry_run_fails_on_workflow_audit_finding(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _workflows(
        tmp_path,
        NIGHTLY_FIXTURE.replace(
            "ref: ${{ github.event.inputs.ref || github.sha }}", "ref: ${{ github.sha }}"
        ),
        VERIFY_FIXTURE,
    )
    called: list[object] = []
    code = prepush.main(
        ["--base", BASE, "--dry-run"],
        root=root,
        run=FakeRun(),
        floor=lambda *a, **k: called.append(a) or 0,
    )
    assert code == prepush.RED
    assert not called
    assert "FINDING" in capsys.readouterr().out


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
