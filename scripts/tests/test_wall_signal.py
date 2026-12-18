"""The pre-push signal and the sha cross-check: a stale wall stamp is named before a push.

The defect this file guards (review `ci-green-after-land74-1-pass2`, followup 1 and 5): a lane
that moves a wall input -- `evidence/projection/census.json` among the sabotage wall's forty --
leaves `scripts/tip_stamps.json` stale. `rederive` refreshes it, but a refresh left uncommitted
means the pushed tip carries the old certificate and fails `test_tip_audit` and the land-check pins
*after* the push. And `tip_audit` validated the recorded inputs digest and verdict but not the
stamp's `sha`: editing only the sha kept the page green.

So every test here is a falsifier on one sentence -- *the stamp the pushed tip carries is true at
that tip, and the sha names the tree its inputs were read at* -- run on a temporary git repo whose
whole input is the file under test: the wall table and the stamp file are monkeypatched onto it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = SCRIPTS.parent / "Makefile"


def _repo(tmp_path: Path, monkeypatch) -> Path:
    """A one-file git repo whose single wall depends on that file, and nothing else."""
    root = tmp_path / "repo"
    root.mkdir()
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        tip_audit.git(*args, root=root)
    (root / "wall_dep.py").write_text("X = 1\n", encoding="utf-8")
    _commit(root, "the wall's subject")
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        (tip_audit.Wall("sabotage", "guards that bit", ("wall_dep.py",), "", "make sabotage"),),
    )
    monkeypatch.setattr(tip_stamps, "STAMPS", root / "tip_stamps.json")
    return root


def _commit(root: Path, message: str) -> None:
    """Stage everything and commit: the temp tree's whole history is these calls."""
    for args in (("add", "-A"), ("commit", "-qm", message)):
        assert tip_audit.git(*args, root=root) is not None


def _sign(root: Path) -> int:
    """Record this tree as read *with a verdict*: what `refresh` writes after a wall reported."""
    return tip_stamps.record(root, states={"sabotage": "green"})


def _stamped(root: Path) -> Path:
    """A clean tree whose HEAD carries a current, green certificate for its only wall."""
    assert _sign(root) == 0
    _commit(root, "the certificate")
    return root


def _refusals(root: Path) -> list[str]:
    """What `tip_audit.certs` says: the refusal lines only, `wall: why`."""
    audit = tip_audit.Audit()
    audit.walls = tip_audit.walls(root)
    tip_audit.certs(audit, root)
    return [f"{one.subject}: {one.why}" for one in audit.failures]


def test_an_unchanged_tree_is_green(tmp_path: Path, monkeypatch, capsys) -> None:
    """The baseline: a certificate read and committed at this tree reads current."""
    root = _stamped(_repo(tmp_path, monkeypatch))
    assert tip_stamps.signal(root) == 0
    page = capsys.readouterr().out
    assert "wall-signal: 1 wall(s) current" in page, page
    assert "scripts/tip_stamps.json" in page, page


def test_a_branch_that_moves_a_wall_input_without_a_refresh_reds_naming_all_three(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """Red first, the core case: commit a wall input and push without re-reading the wall.

    The red has to name the wall, the input that moved, and the file to commit -- a red that
    says only "stale" is what got scrolled past for three hours.
    """
    root = _stamped(_repo(tmp_path, monkeypatch))
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a wall input moved and nobody re-read the wall")

    assert tip_stamps.signal(root) == 1
    page = capsys.readouterr().out
    assert "wall-signal: RED" in page, page
    assert "sabotage" in page, f"the wall is named: {page}"
    assert "wall_dep.py" in page, f"the moved input is named: {page}"
    assert "1 of 1 input(s) have changed since" in page, f"quantified: {page}"
    assert "scripts/rederive.py" in page and "scripts/tip_stamps.json" in page, page


def test_the_refreshed_stamp_committed_is_green(tmp_path: Path, monkeypatch, capsys) -> None:
    """The neighbour on the same tree: re-read, record, commit the stamp, and the signal clears."""
    root = _stamped(_repo(tmp_path, monkeypatch))
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a wall input moved")
    assert tip_stamps.signal(root) == 1
    capsys.readouterr()

    assert _sign(root) == 0
    _commit(root, "walls-refresh at the new tree")
    assert tip_stamps.signal(root) == 0
    assert "1 wall(s) current" in capsys.readouterr().out


def test_a_refreshed_stamp_left_uncommitted_still_reds_and_names_the_file_to_commit(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """The review's exact accident: the refresh is in the checkout, the pushed tip is not.

    `HEAD` carries the old certificate, so the signal must read the stamp at `HEAD` -- not the
    working-tree copy -- and name `scripts/tip_stamps.json` as the file to commit.
    """
    root = _stamped(_repo(tmp_path, monkeypatch))
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a wall input moved")
    assert _sign(root) == 0, "precondition: the worktree refresh writes the fresh certificate"
    capsys.readouterr()

    assert tip_stamps.signal(root) == 1
    page = capsys.readouterr().out
    assert "already has the refreshed certificate" in page, page
    assert "commit scripts/tip_stamps.json" in page, page
    assert "wall_dep.py" in page, f"and still names what moved: {page}"


def test_a_wall_input_moved_in_the_working_tree_reds_before_the_commit(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """The other half: an uncommitted edit to a wall input will stale the stamp at commit time."""
    root = _stamped(_repo(tmp_path, monkeypatch))
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")

    assert tip_stamps.signal(root) == 1
    page = capsys.readouterr().out
    assert "moved in the working tree (wall_dep.py)" in page, page
    assert "scripts/tip_stamps.json" in page, page

    (root / "wall_dep.py").write_text("X = 1\n", encoding="utf-8")
    assert tip_stamps.signal(root) == 0
    assert "1 wall(s) current" in capsys.readouterr().out


def test_the_signal_never_writes_a_certificate(tmp_path: Path, monkeypatch, capsys) -> None:
    """It reads and refuses; signing stays `refresh`'s job and only a wall read signs one."""
    root = _stamped(_repo(tmp_path, monkeypatch))
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a wall input moved")
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")

    assert tip_stamps.signal(root) == 1
    capsys.readouterr()
    assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before


def test_a_sha_only_edit_to_an_unknown_commit_reds_in_the_audit_and_the_signal(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """The review's followup 5: the inputs digest matched, so editing only the sha read `ok`."""
    root = _stamped(_repo(tmp_path, monkeypatch))
    table = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))
    table["wall"]["sabotage"]["sha"] = "111111111"
    (root / "tip_stamps.json").write_text(json.dumps(table), encoding="utf-8")
    _commit(root, "a hand-edited sha")

    red = _refusals(root)
    assert len(red) == 1, red
    assert red[0].startswith("sabotage:"), red[0]
    assert "111111111" in red[0], f"the refusal names the sha: {red[0]}"
    assert "names no commit in this checkout" in red[0], red[0]
    assert "walls-refresh" in red[0], "a refusal a lane cannot clear is a wall, not a gate"

    assert tip_stamps.signal(root) == 1
    page = capsys.readouterr().out
    assert "111111111" in page and "sabotage" in page, page


def test_a_sha_edited_to_another_commits_tree_reds_and_names_both_digests(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """A sha that resolves but names a tree with another digest is still not provenance."""
    root = _repo(tmp_path, monkeypatch)
    first = tip_audit.git("rev-parse", "--short=9", "HEAD", root=root)
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "the input moves")
    _stamped(root)
    table = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))
    recorded = table["wall"]["sabotage"]["inputs"]
    table["wall"]["sabotage"]["sha"] = first
    (root / "tip_stamps.json").write_text(json.dumps(table), encoding="utf-8")
    _commit(root, "the certificate now names an older tree")

    red = _refusals(root)
    assert len(red) == 1, red
    assert f"its sha {first} names a tree whose input digest is" in red[0], red[0]
    assert f"not the recorded {recorded}" in red[0], red[0]
    assert tip_stamps.signal(root) == 1
    assert first in capsys.readouterr().out


def test_the_cli_signal_mode_dispatches_and_the_writers_are_untouched(monkeypatch) -> None:
    """`--signal` is a mode of the stamps verb; the audit's writing modes still delegate here."""
    monkeypatch.setattr(tip_stamps, "signal", lambda root=tip_stamps.ROOT: 7)
    assert tip_stamps.main(["--signal"]) == 7
    assert frozenset({"--record", "--refresh", "--signal"}) == tip_stamps.MODES


def test_verify_static_changed_runs_the_signal_in_both_arms() -> None:
    """Mutation guard: removing either call lets a stale stamp reach the push again.

    Both arms, because a wall input is often a data file (`evidence/projection/census.json`) that
    selects no python and so arrives in the 0-changed arm.
    """
    recipe: list[str] = []
    for line in MAKEFILE.read_text(encoding="utf-8").splitlines():
        if recipe and not line.startswith("\t"):
            break
        if line.startswith("verify-static-changed:") or recipe:
            recipe.append(line)
    calls = [one for one in recipe if "scripts/tip_stamps.py --signal" in one]
    assert len(calls) == 2, (
        "verify-static-changed must run scripts/tip_stamps.py --signal in both its arms:\n  "
        + "\n  ".join(recipe)
    )
    assert any("&&" in one for one in calls) and any("|| exit" in one for one in calls), calls
