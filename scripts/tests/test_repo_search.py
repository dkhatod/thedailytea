"""`make search` must name the binary it used, or refuse — and a fake `rg` is how that is proved.

The defect: bare `rg` returned 127 in three lanes in one night while `command -v rg` succeeded, so
`rg "rank" .` printed nothing and read exactly like "no file mentions rank". Empty stdout that
came from a tool which never ran is the answer this test makes impossible to fake: a stub `rg` that
exits 127 must be *skipped by running the next candidate*, and a tree with no working binary must
refuse with exit 2 instead of printing "no matches".

Real trees, not mocks. The tool's whole input is what a binary walks and what it hides, so a mocked
walk would test the mock: `git init` is enough for the ignore rules to apply.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

PHRASE = "single cost rule"  # `check_search_truth.PRESENT_PHRASE`: the control, one owner
KNOWN = "backend/app/curated/contracts/minutes.py"  # …and the file that holds it


def load() -> Any:
    """`scripts/repo_search.py` is a script, not a package module: load it by path."""
    spec = importlib.util.spec_from_file_location(
        "repo_search_under_test", ROOT / "scripts" / "repo_search.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def tree(tmp_path: Path, files: dict[str, str]) -> Path:
    """A git repository holding exactly `files`, so the walk is real over a real ignore set."""
    module = load()
    module.proc.run(["git", "init", "-q", str(tmp_path)])
    for name, body in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return tmp_path


def stub(directory: Path, name: str, code: int) -> str:
    """A binary that exists, resolves, and does not run — the 127 the whole file is about."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(f"#!/bin/sh\nexit {code}\n", encoding="utf-8")
    path.chmod(0o755)
    return str(path)


def run_search(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    *,
    candidates: str | None = None,
) -> SimpleNamespace:
    """`main()` as a lane typed it: argv, the environment, and the two streams it read."""
    module = load()
    if candidates is not None:
        monkeypatch.setenv("TDTOBS_SEARCH_TOOLS", candidates)
    code = module.main(argv)
    captured = capsys.readouterr()
    return SimpleNamespace(code=code, out=captured.out, err=captured.err, module=module)


def working_rg(module: Any) -> str:
    """The absolute `rg` this host has, or a skip: a fallback test needs one real binary."""
    if not Path(module.ABS_RG).is_file():
        pytest.skip(f"no {module.ABS_RG} on this host")
    return module.ABS_RG


def test_a_fake_rg_that_exits_127_falls_through_and_names_the_binary_it_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The incident itself: `rg` resolves and exits 127, and the next candidate answers."""
    module = load()
    fake = stub(tmp_path / "bin", "rg", 127)
    real = working_rg(module)
    root = tree(tmp_path / "repo", {KNOWN: f"This is the {PHRASE}: one sentence.\n"})

    monkeypatch.chdir(root)
    told = run_search(monkeypatch, capsys, [PHRASE], candidates=f"{fake}:{real}")

    assert told.code == 0, told.err
    assert "skipped rg" in told.err, told.err  # (a) the stub failed and was skipped
    assert f"using rg ({real})" in told.err, told.err  # (b) the one it used, named
    assert PHRASE in told.out and KNOWN in told.out, told.out  # (c) the phrase was found


def test_with_no_working_binary_it_refuses_and_never_says_no_matches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Silence is not an answer: exit 2, one sentence, and not the word a miss would use."""
    stubs = ":".join(stub(tmp_path / "bin", name, 127) for name in ("rg", "git", "grep"))
    root = tree(tmp_path / "repo", {KNOWN: f"This is the {PHRASE}.\n"})
    monkeypatch.chdir(root)

    told = run_search(monkeypatch, capsys, [PHRASE], candidates=stubs)

    assert told.code == 2, told.out + told.err
    assert "the search did not run" in told.err, told.err
    assert "found nothing" not in told.out + told.err, told.out + told.err
    assert "no matches" not in told.out + told.err.lower(), told.out + told.err
    assert told.out == "", f"a refusal printed an answer: {told.out!r}"


def test_a_miss_is_refused_unless_the_same_binary_finds_the_control(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A tree where the control cannot be found is a blind tree, and blindness is not absence."""
    module = load()
    real = working_rg(module)
    root = tree(tmp_path / "repo", {"docs/other.md": "nothing to see here\n"})
    monkeypatch.chdir(root)

    told = run_search(monkeypatch, capsys, ["zz-from-nowhere-zz"], candidates=real)

    assert told.code == 2, told.out + told.err
    assert "the search did not run" in told.err, told.err
    assert "found nothing" not in told.out, told.out
    assert KNOWN in told.err, f"the refusal does not name the witness it could not find: {told.err}"


def test_a_proved_miss_says_found_nothing_and_names_the_control_that_held(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The other half: with the control found, an absence is an answer and exits 0."""
    module = load()
    real = working_rg(module)
    root = tree(tmp_path / "repo", {KNOWN: f"This is the {PHRASE}.\n"})
    monkeypatch.chdir(root)

    told = run_search(monkeypatch, capsys, ["zz-from-nowhere-zz"], candidates=real)

    assert told.code == 0, told.err
    assert "found nothing (searched" in told.out, told.out
    assert KNOWN in told.out and PHRASE in told.out, told.out


def test_it_names_what_it_hides_before_it_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The `harness-local/` lesson: a hidden tree nobody mentions is the defect, not the hygiene."""
    module = load()
    real = working_rg(module)
    root = tree(tmp_path / "repo", {KNOWN: f"This is the {PHRASE}.\n"})
    monkeypatch.chdir(root)

    told = run_search(monkeypatch, capsys, [PHRASE], candidates=real)

    assert told.code == 0, told.err
    assert ".gitignore" in told.err and ".ignore" in told.err, told.err
    assert "harness-local/" in told.err, told.err
    assert "--no-ignore" in told.err, f"the honour line offers no way out: {told.err}"
