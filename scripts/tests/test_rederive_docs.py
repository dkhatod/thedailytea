"""`rederive_docs`: check first, write only on drift, verify, and refuse loudly.

The seam is `_step(root, say, name, script, paths, verify)` with a fake writer recording its argv:
green check runs nothing else; drift runs write then a verify check; a refusing check, a failed
writer and a still-drifted file each return 2 and name why. `PATHS` is what the train derives.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_train  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive_docs  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

def _writer(root: Path, check: int, write: int, verify: int) -> str:
    """`scripts/fake_writer.py`: logs its argv and exits with the code for the mode."""
    script = root / "scripts" / "fake_writer.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(
        "import sys\nfrom pathlib import Path\nargs = sys.argv[1:]\n"
        "log = Path('calls.txt')\n"
        "seen = log.read_text(encoding='utf-8').splitlines() if log.exists() else []\n"
        "with log.open('a', encoding='utf-8') as handle:\n"
        "    handle.write(' '.join(args) + '\\n')\n"
        "codes = " + repr(write) + " if '--write' in args else "
        + repr(verify) + " if any('--write' in one for one in seen) else " + repr(check) + "\n"
        "raise SystemExit(codes)\n",
        encoding="utf-8",
    )
    return "scripts/fake_writer.py"


def _calls(root: Path) -> list[str]:
    return (root / "calls.txt").read_text(encoding="utf-8").splitlines()


def test_paths_are_the_generated_docs_and_the_train_derives_them() -> None:
    owned = {
        "docs/adr/README.md",
        "docs/concepts.md",
        "docs/projection-layer-design.md",
        "scripts/concepts.json",
        "scripts/view.py",
        "scripts/size_budgets.json",
        "scripts/tests/test_check_sizes_write_tree.py",
        "scripts/scripts_inventory.json",
    }
    assert owned == rederive_docs.PATHS
    assert rederive_docs.PATHS <= land_train.DERIVED, "the train must resolve each owned path"
    assert rederive.DOC_PINS == rederive_docs.PATHS


def test_a_green_check_runs_nothing_else(tmp_path: Path) -> None:
    script = _writer(tmp_path, check=0, write=0, verify=0)
    said: list[tuple[str, str]] = []
    assert rederive_docs._step(tmp_path, lambda s, m: said.append((s, m)), "x", script, ("p",)) == 0
    assert _calls(tmp_path) == ["--check"]
    assert "unchanged" in said[0][1]


def test_drift_checks_writes_and_verifies_with_the_same_tree_source(tmp_path: Path) -> None:
    script = _writer(tmp_path, check=1, write=0, verify=0)
    said: list[tuple[str, str]] = []
    code = rederive_docs._step(
        tmp_path, lambda s, m: said.append((s, m)), "concepts", script, ("p",), ("--worktree",)
    )
    assert code == 0
    assert _calls(tmp_path) == [
        "--check --worktree",
        "--write --worktree",
        "--check --worktree",
    ]
    assert "updated" in said[0][1]


def test_a_refusing_check_names_the_reason_and_never_writes(tmp_path: Path, capsys: object) -> None:
    script = _writer(tmp_path, check=2, write=0, verify=0)
    said: list[tuple[str, str]] = []
    code = rederive_docs._step(tmp_path, lambda s, m: said.append((s, m)), "adr", script, ("p",))
    assert code == 2
    assert _calls(tmp_path) == ["--check"]
    assert "refused" in said[0][1]


def test_a_failed_writer_or_a_still_drifted_file_returns_refused(tmp_path: Path) -> None:
    script = _writer(tmp_path, check=1, write=2, verify=0)
    said: list[tuple[str, str]] = []
    assert rederive_docs._step(tmp_path, lambda s, m: said.append((s, m)), "x", script, ("p",)) == 2
    assert _calls(tmp_path) == ["--check", "--write"]
    assert "writer failed" in said[0][1]

    other = tmp_path / "second"
    other.mkdir()
    script = _writer(other, check=1, write=0, verify=1)
    said.clear()
    code = rederive_docs._step(other, lambda s, m: said.append((s, m)), "x", script, ("p",))
    assert code == 2
    assert _calls(other) == ["--check", "--write", "--check"]
    assert "still drifted" in said[0][1]


def test_the_steps_are_size_pins_then_adr_then_concepts_then_projection_quotes() -> None:
    names = [step[0] for step in rederive_docs.STEPS]
    assert names == [
        "size pins",
        "adr index",
        "concepts",
        "scripts inventory",
        "projection quotes",
    ]
    concepts = next(step for step in rederive_docs.STEPS if step[0] == "concepts")
    assert concepts[3] == ("--worktree",), "concepts measures the working index in every mode"
    pins = next(step for step in rederive_docs.STEPS if step[0] == "size pins")
    assert pins[1] == "scripts/size_pins.py"
    assert pins[2] == (
        "scripts/size_budgets.json",
        "scripts/tests/test_check_sizes_write_tree.py",
    )


def test_run_rewrites_docs_before_census_and_quotes_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(
        rederive_docs, "_run", lambda root, say, steps: calls.append(steps[0][0]) or 0
    )
    code = rederive_docs.run(Path("."), lambda *_: None, lambda: calls.append("census") or 0)
    assert code == 0
    assert calls == ["size pins", "census", "projection quotes"]


def test_the_sibling_scripts_import_in_a_child_with_no_pythonpath(tmp_path: Path) -> None:
    """A new script must import cleanly with only its own directory on sys.path."""
    for name in ("projection_quotes.py", "projection_doc.py", "rederive_docs.py", "size_pins.py"):
        ran = proc.run(
            [
                sys.executable,
                "-c",
                f"import runpy; runpy.run_path({str(REPO / 'scripts' / name)!r})",
            ],
            cwd=tmp_path,
            timeout=60,
        )
        assert ran.code == 0, f"{name}: {ran.stderr}"
