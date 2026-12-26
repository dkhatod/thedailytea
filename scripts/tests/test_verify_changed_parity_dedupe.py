"""Parity-trio ownership: the floor drops those files from owner-tests, standalone keeps them."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from scripts import verify_changed
from scripts.impact import Selection

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

PARITY = "scripts/tests/test_static_argv_parity.py"
OTHER = "scripts/tests/test_mod.py"
FRONT = "frontend/src/routes/home/covers.e2e.ts"
OWNED_ENV = "TDTOBS_PARITY_TRIO_OWNED"
NO_FE = Selection(base="origin/main", changed=(), tests=(), universe=0, importers=0)


@pytest.fixture(autouse=True)
def _isolated_visibility(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv(OWNED_ENV, raising=False)
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)


class Recorder:
    def __init__(self, *codes: int) -> None:
        self.codes = list(codes)
        self.calls: list[tuple[str, str]] = []

    def __call__(
        self, argv: tuple[str, ...], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append((argv[0], " ".join(argv[1:])))
        return subprocess.CompletedProcess(list(argv), self.codes.pop(0), stdout="", stderr="")


def _selection(
    *,
    base: str = "origin/main",
    changed: tuple[str, ...] = ("scripts/mod.py",),
    tests: tuple[str, ...] = (OTHER,),
    universe: int = 700,
    importers: int = 1,
    runner: str = "pytest",
    fallback: str = "",
    reasons: tuple[tuple[str, str], ...] = (),
) -> Selection:
    return Selection(
        base=base,
        changed=changed,
        tests=tests,
        universe=universe,
        importers=importers,
        runner=runner,
        fallback=fallback,
        reasons=reasons,
    )


def _no_fe(_root: Path, _base: str) -> Selection:
    return NO_FE


def test_standalone_verify_changed_still_selects_parity_trio_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = Recorder(0, 0)
    found = _selection(tests=(PARITY, OTHER))
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: found
    )
    assert code == 0
    assert run.calls[-1] == ("make", f"tests FILES={PARITY} {OTHER}"), run.calls
    assert "not repeated in owner-tests" not in capsys.readouterr().out


def test_floor_owned_flag_drops_only_parity_files_and_names_them(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(OWNED_ENV, "1")
    run = Recorder(0, 0)
    found = _selection(tests=(PARITY, OTHER))
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: found
    )
    assert code == 0
    assert run.calls[-1] == ("make", f"tests FILES={OTHER}"), run.calls
    out = capsys.readouterr().out
    assert "parity trio stage owns 1 selected file(s)" in out, out
    assert PARITY in out, out


def test_floor_owned_flag_with_only_parity_selection_does_not_fall_back_to_suite(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(OWNED_ENV, "1")
    run = Recorder(0)
    found = _selection(changed=(PARITY,), tests=(PARITY,))
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: found
    )
    assert code == 0
    assert run.calls == [("make", "verify-static-changed BASE=HEAD")], run.calls
    out = capsys.readouterr().out
    assert "parity trio stage" in out and "nothing repeated" in out, out
    assert "verify-fast" not in out, out


def test_floor_owned_flag_never_filters_frontend_or_fallback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(OWNED_ENV, "1")
    front = _selection(
        base="origin/main",
        changed=("frontend/src/routes/home/+page.svelte",),
        tests=(FRONT,),
        universe=10,
        importers=0,
        runner="frontend",
    )
    run = Recorder(0, 0)
    parity_only = _selection(changed=(PARITY,), tests=(PARITY,))
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=lambda _root, _base: front,
        select=lambda _root, _base: parity_only,
    )
    assert code == 0
    assert run.calls[-1] == ("make", f"tests-fe FILES={FRONT}"), run.calls
    assert "verify-fast" not in run.calls, run.calls
    capsys.readouterr()

    fallback = _selection(tests=(PARITY,), fallback="no importer: scripts/mod.py")
    run = Recorder(0, 0)
    assert (
        verify_changed.main(
            ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: fallback
        )
        == 0
    )
    assert run.calls[-1] == ("make", "verify-fast"), run.calls
    assert "parity trio stage owns" not in capsys.readouterr().out


def test_dedupe_keeps_reasons_for_remaining_tests_and_drops_owner_reasons() -> None:
    found = _selection(
        tests=(PARITY, OTHER),
        reasons=((PARITY, "imports"), (OTHER, "imports")),
        universe=12,
    )
    kept, dropped = found.drop_owned((PARITY,))
    assert dropped == (PARITY,)
    assert kept.tests == (OTHER,)
    assert kept.reasons == ((OTHER, "imports"),)
    assert kept.universe == 12
    assert found.tests == (PARITY, OTHER)
