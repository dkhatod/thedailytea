"""`rederive_docs`: check first, write only on drift, verify, and refuse loudly.

The seam is `_step(root, say, name, script, paths, verify)` with a fake writer recording its argv:
green check runs nothing else; drift runs write then a verify check; a refusing check, a failed
writer and a still-drifted file each return 2 and name why. `PATHS` is what the train derives.
"""

from __future__ import annotations

import json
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

FAKE = """{codes!r}
"""


def _writer(root: Path, check: int, write: int, verify: int) -> str:
    """`scripts/fake_writer.py`: logs its argv and exits with the code for the mode."""
    script = root / "scripts" / "fake_writer.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "args = sys.argv[1:]\n"
        "with Path('calls.txt').open('a', encoding='utf-8') as log:\n"
        "    log.write(' '.join(args) + '\\n')\n"
        "codes = "
        + repr(check)
        + " if args == ['--check'] else "
        + repr(verify)
        + " if '--check' in args else "
        + repr(write)
        + "\n"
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
    }
    assert owned == rederive_docs.PATHS
    assert rederive_docs.PATHS <= land_train.DERIVED, "the train must resolve each owned path"
    assert rederive.DOC_PINS == rederive_docs.PATHS


def test_a_new_catalogue_row_moves_the_derived_tip_audit_pin(tmp_path: Path) -> None:
    """A row added in another lane moves the walls denominator; the writer derives the new pin.

    Red first against the hand-recorded constant: census.py wrote the old count unchanged while
    the page the tree prints moved by one, so the strengthened test_view guard red on the lane's
    dirty tree and the lane had to hand-edit census.py + quotes + census.json. With the pin
    derived from `tip_audit.checked_count`, one fake catalogue row in a scratch tree makes
    census.py write the old pin plus one and projection_quotes re-quote the doc from it.
    """
    sys.path.insert(0, str(REPO))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from git_fixtures import head_tree  # pyrefly: ignore[missing-import]
    from harness.core import proc  # pyrefly: ignore[missing-import]

    census_json = REPO / "evidence" / "projection" / "census.json"
    before = json.loads(census_json.read_text(encoding="utf-8"))["byte_baselines"]
    assert isinstance(before["tip-audit checks"], int)
    with head_tree(tmp_path) as tree:
        catalogue = tree / "scripts" / "sabotage_catalogue.py"
        text = catalogue.read_text(encoding="utf-8")
        marker = "ENTRIES: tuple[Entry, ...] = (*ENTRIES, *GATE_ENTRIES)"
        assert marker in text, "the catalogue tail moved; update this writer test's marker"
        fake = (
            marker
            + "\nENTRIES = (\n    *ENTRIES,\n    Entry(\n"
            '        name="auto-pin-fake-probe",\n'
            '        guard="scripts/sabotage.py::test_never_run",\n'
            '        target="missing-auto-pin-probe.txt",\n'
            '        create="# one extra catalogue row\\n",\n'
            '        gate="true",\n'
            '        expect="probe",\n'
            '        note="moves the walls denominator by one",\n'
            "    ),\n)"
        )
        catalogue.write_text(text.replace(marker, fake, 1), encoding="utf-8")
        ran = proc.run([sys.executable, "evidence/projection/census.py"], cwd=tree, timeout=300)
        assert ran.code == 0, ran.stderr
        out = json.loads(
            (tree / "evidence" / "projection" / "census.json").read_text(encoding="utf-8")
        )
        after = out["byte_baselines"]["tip-audit checks"]
        assert after == before["tip-audit checks"] + 1, (
            f"a new sabotage row must move the derived pin: {before} -> {after}"
        )
        quoted = proc.run(
            [sys.executable, "scripts/projection_quotes.py", "--write"], cwd=tree, timeout=120
        )
        assert quoted.code == 0, quoted.stderr
        doc = (tree / "docs" / "projection-layer-design.md").read_text(encoding="utf-8")
        assert f"{after} checks" in doc, "projection_quotes did not re-quote the moved pin"


def test_a_green_check_runs_nothing_else(tmp_path: Path) -> None:
    script = _writer(tmp_path, check=0, write=0, verify=0)
    said: list[tuple[str, str]] = []
    assert rederive_docs._step(tmp_path, lambda s, m: said.append((s, m)), "x", script, ("p",)) == 0
    assert _calls(tmp_path) == ["--check"]
    assert "unchanged" in said[0][1]


def test_drift_writes_then_verifies_with_the_working_copy_check(tmp_path: Path) -> None:
    script = _writer(tmp_path, check=1, write=0, verify=0)
    said: list[tuple[str, str]] = []
    code = rederive_docs._step(
        tmp_path, lambda s, m: said.append((s, m)), "concepts", script, ("p",), ("--worktree",)
    )
    assert code == 0
    assert _calls(tmp_path) == ["--check", "--write", "--check --worktree"]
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
    assert names == ["size pins", "adr index", "concepts", "projection quotes"]
    concepts = next(step for step in rederive_docs.STEPS if step[0] == "concepts")
    assert concepts[3] == ("--worktree",), "concepts --check reads HEAD, the verify reads the copy"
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
