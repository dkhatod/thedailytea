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

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_digest  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = SCRIPTS.parent / "Makefile"


def _repo(tmp_path: Path, monkeypatch) -> Path:
    """A one-file git repo whose single wall depends on that file, and nothing else."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "."]\nscan_roots = ["."]\n',
        encoding="utf-8",
    )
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


def test_an_uncommitted_wall_input_edit_leaves_the_pushable_tip_green(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """HEAD is the tip a push carries: an uncommitted edit reds only once it is committed.

    The opposite rule broke the sabotage wall: its mutations edit a wall input in the working tree
    and then run a gate whose own reason must be the red, and its two `verify-static-changed`
    gates went BASELINE RED on a HEAD-stale signal before the mutation could even run.
    """
    root = _stamped(_repo(tmp_path, monkeypatch))
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")

    assert tip_stamps.signal(root) == 0
    assert "1 wall(s) current" in capsys.readouterr().out, "the working tree is not the tip"

    _commit(root, "now the input moved in the commit a push carries")
    assert tip_stamps.signal(root) == 1
    page = capsys.readouterr().out
    assert "wall_dep.py" in page and "commit scripts/tip_stamps.json" in page, page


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


def _recipe(target: str) -> list[str]:
    """The recipe lines under `<target>:`, the way `test_static_argv_parity` reads the Makefile."""
    recipe: list[str] = []
    for line in MAKEFILE.read_text(encoding="utf-8").splitlines():
        if recipe and not line.startswith("\t"):
            break
        if line.startswith(f"{target}:") or recipe:
            recipe.append(line)
    return recipe


def test_make_verify_changed_runs_the_signal_before_the_gate() -> None:
    """Mutation guard: removing this call lets a stale stamp reach the push again.

    In `verify-changed`, not `verify-static-changed`: the sabotage wall's gates run the static
    stage, and a HEAD-stale red there is BASELINE RED before their mutation (measured 17 Dec).
    """
    recipe = _recipe("verify-changed")
    calls = [one for one in recipe if "scripts/tip_stamps.py --signal" in one]
    assert len(calls) == 1, "verify-changed must run the signal once:\n  " + "\n  ".join(recipe)
    body = " ".join(recipe)
    assert body.index("tip_stamps.py --signal") < body.index("verify_changed.py"), (
        f"the cheap signal runs before verify_changed.py resolves a base or any child:\n{body}"
    )
    assert "CALLER_BASE_ARG" in body, "the gate still hands the base only when a caller named one"


def test_the_static_stage_does_not_carry_the_head_stale_signal() -> None:
    """The measured regression: sabotage's own `make verify-static-changed BASE=HEAD` gates.

    Putting `--signal` in that recipe made two catalogue rows BASELINE RED on a tree whose stamp
    was about to be refreshed -- `walls-refresh` could never re-read the wall that breaks.
    """
    recipe = _recipe("verify-static-changed")
    assert not [one for one in recipe if "scripts/tip_stamps.py" in one], (
        "verify-static-changed must not run the HEAD-stale wall signal:\n  " + "\n  ".join(recipe)
    )


def _shallow_clone(root: Path, tmp_path: Path) -> Path:
    """A `--depth 1` clone of `root`: HEAD's tree without its stamped ancestor commit."""
    clone = tmp_path / "shallow"
    tip_audit.git("clone", "--quiet", "--depth", "1", root.as_uri(), str(clone))
    assert (clone / "wall_dep.py").exists(), "the clone did not materialise"
    assert tip_audit.git("rev-parse", "--is-shallow-repository", root=clone) == "true"
    return clone


def _one_wall_on(clone: Path, monkeypatch) -> None:
    """Point the audit and the stamp file at the shallow clone, one synthetic wall."""
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        (tip_audit.Wall("sabotage", "guards that bit", ("wall_dep.py",), "", "make sabotage"),),
    )
    monkeypatch.setattr(tip_stamps, "STAMPS", clone / "tip_stamps.json")


def test_a_shallow_checkout_refuses_an_unverifiable_sha_and_names_the_deepen_remedy(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """Followup 1: depth-1 has HEAD's tree, not the stamped ancestor commit.

    The stamp is not stale -- its recorded inputs match HEAD's tree -- it cannot be verified in a
    shallow checkout. The signal says NOT MEASURED with the remedy (`fetch-depth: 0` /
    `--unshallow`) instead of calling a true stamp stale, and deepening clears it with no refresh.
    """
    source = _stamped(_repo(tmp_path, monkeypatch))
    clone = _shallow_clone(source, tmp_path)
    _one_wall_on(clone, monkeypatch)
    stamp = json.loads((clone / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]["sabotage"]

    assert tip_stamps.signal(clone) == 2
    page = capsys.readouterr().out
    assert "NOT MEASURED" in page and "shallow" in page, page
    assert "sabotage" in page and stamp["sha"] in page, page
    assert "fetch-depth: 0" in page, f"the remedy names what CI must set: {page}"
    assert "need a fresh certificate" not in page, f"not called stale: {page}"

    tip_audit.git("fetch", "--quiet", "--unshallow", root=clone)
    assert tip_audit.git("rev-parse", "--is-shallow-repository", root=clone) == "false"
    assert tip_stamps.signal(clone) == 0
    assert "1 wall(s) current" in capsys.readouterr().out


def test_a_shallow_checkout_does_not_excuse_a_sha_less_stamp(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """Followup 1 of the review: the shallow excuse needs a `sha` to excuse.

    A stamp with no `sha` and HEAD's recorded input digest is provably malformed, not
    unverifiable: a full clone reds the same stamp (`its sha (none) names no commit in this
    checkout`). `rev-parse --verify (none)^{commit}` fails for an empty sha too, so the shallow
    branch used to excuse it as NOT MEASURED (exit 2) — depth must not change the answer for a
    stamp that names no commit anywhere.
    """
    source = _stamped(_repo(tmp_path, monkeypatch))
    clone = _shallow_clone(source, tmp_path)
    _one_wall_on(clone, monkeypatch)
    stamps = json.loads((clone / "tip_stamps.json").read_text(encoding="utf-8"))
    stamps["wall"]["sabotage"].pop("sha")
    (clone / "tip_stamps.json").write_text(json.dumps(stamps, indent=2) + "\n", encoding="utf-8")
    tip_audit.git(
        "-c", "user.email=a@b.c", "-c", "user.name=t", "commit", "-qam", "drop the sha", root=clone
    )

    assert tip_stamps.signal(clone) == 1
    page = capsys.readouterr().out
    assert "wall-signal: RED" in page and "sabotage" in page, page
    assert "its sha (none) names no commit" in page, page
    assert "NOT MEASURED" not in page, f"a malformed stamp is not unverifiable: {page}"


def test_a_shallow_checkout_with_a_moved_input_still_reds_stale(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """Shallow is not an excuse: inputs that differ from HEAD's recorded digest are stale."""
    source = _stamped(_repo(tmp_path, monkeypatch))
    clone = _shallow_clone(source, tmp_path)
    _one_wall_on(clone, monkeypatch)
    (clone / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    tip_audit.git(
        "-c",
        "user.email=a@b.c",
        "-c",
        "user.name=t",
        "commit",
        "-qam",
        "the input moved",
        root=clone,
    )

    assert tip_stamps.signal(clone) == 1
    page = capsys.readouterr().out
    assert "wall-signal: RED" in page and "sabotage" in page, page
    assert "scripts/rederive.py" in page, page


def test_the_real_four_wall_table_and_stamps_are_current_at_head(capsys) -> None:
    """Followup 3: the production table (40/73/128/40 inputs) and stamps, not a one-wall fixture.

    A broken row in the real `WALLS` table or a stale real certificate fails here; the synthetic
    `_repo` fixture could never see either.
    """
    assert len(tip_audit.WALLS) == 4, [wall.name for wall in tip_audit.WALLS]
    if not derive_gate.integration_mode():
        assert derive_gate.wall_problems(tip_audit.ROOT) == []
        assert derive_gate.reachable_problems(tip_audit.ROOT) == []
        return
    recorded = tip_stamps.at_ref()
    for wall in tip_audit.WALLS:
        paths = tip_audit.wall_paths(wall)
        assert paths, wall.name
        assert tip_stamps.current(recorded.get(wall.name, {}), paths), (
            f"{wall.name}: the real stamp at HEAD is not current over its {len(paths)} input(s)"
        )
    assert tip_stamps.signal() == 0
    page = capsys.readouterr().out
    assert "4 wall(s) current" in page, page


def test_a_real_wall_with_a_moved_input_reds_naming_the_wall_and_the_input(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """Followup 3: a real wall on a scratch stamps path, moved to a real older tree.

    The stamp names an ancestor commit whose inputs are not HEAD's, so the moved input comes from
    the real repo diff; the scratch stamp file never touches `scripts/tip_stamps.json`. A
    documentation-prose move does not stale a digest, so only a wall whose digest actually moved
    at `older` can be the test subject.
    """
    chosen = None
    for wall in tip_audit.WALLS:
        paths = tip_audit.wall_paths(wall)
        touched = tip_audit.git("log", "-1", "--format=%H", "--", *paths)
        older = tip_audit.git("rev-parse", "--verify", "--quiet", f"{touched}^")
        diff = tip_audit.git("diff", "--name-only", older, "HEAD", "--", *paths)
        moved = [one for one in diff.splitlines() if one]
        digest_moved = older and tip_digest.digest(
            paths, tip_stamps.ROOT, older
        ) != tip_digest.digest(paths, tip_stamps.ROOT, "HEAD")
        if older and moved and digest_moved:
            chosen = (wall, paths, older, moved)
            break
    assert chosen is not None, "no real wall's history has a moved input to test"
    wall, paths, older, moved = chosen
    if derive_gate.integration_mode():
        table = {name: dict(row) for name, row in tip_stamps.at_ref().items()}
    else:
        head = tip_audit.git("rev-parse", "--short=9", "HEAD")
        table = {
            item.name: {
                "sha": head,
                "inputs": tip_audit.inputs_digest(tip_audit.wall_paths(item)),
                "state": "green",
            }
            for item in tip_audit.WALLS
        }
    table[wall.name] = {
        "sha": tip_audit.git("rev-parse", "--short=9", older),
        "inputs": tip_audit.inputs_digest(paths, ref=older),
        "state": "green",
    }
    scratch = tmp_path / "tip_stamps.json"
    scratch.write_text(json.dumps({"wall": table}), encoding="utf-8")
    monkeypatch.setattr(tip_stamps, "STAMPS", scratch)
    monkeypatch.setattr(tip_stamps, "at_ref", lambda root=tip_stamps.ROOT, ref="HEAD": dict(table))

    assert tip_stamps.current(table[wall.name], paths) is False
    assert tip_stamps.signal() == 1
    page = capsys.readouterr().out
    assert "wall-signal: RED" in page and "1 wall(s) need a fresh certificate" in page, page
    assert wall.name in page, page
    assert moved[0] in page, f"the moved real input is named: {page}"
    assert "input(s) have changed since" in page, page
    assert "commit scripts/tip_stamps.json" in page, page
