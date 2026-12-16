"""`make walls-refresh` bites: the remedy signs for a reading, and for nothing else.

The defect this file guards is the one shape worse than no check at all: a certificate that says
somebody read a wall at this tree when nobody did. The audit can *print* `STALE` and a lane scrolls
past it; `--record` typed alone makes the lie a file, and the four walls then read green in a report
while two of them quote an older sha. So every test here is a falsifier on one sentence -- *a stamp
says the wall was read here* -- and each runs the verb on a temporary tree where the reading is a
command the test owns: it writes a marker, sleeps, and exits with the code the test asks for.

The wall table and the stamp file are the audit's and this module's, respectively, and both are
monkeypatched onto the temp tree, so the tree is the whole input to the verdict: no second checkout,
no fixtures from this repo, nothing to read by accident.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]


def _repo(tmp_path: Path, monkeypatch) -> Path:
    """A one-file git repo whose single wall depends on that file, and nothing else."""
    root = tmp_path / "repo"
    root.mkdir()
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        tip_audit.git(*args, root=root)
    (root / "wall_dep.py").write_text("X = 1\n", encoding="utf-8")
    _commit(root, "the wall's subject")
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), ""))
    monkeypatch.setattr(tip_stamps, "STAMPS", root / "tip_stamps.json")
    return root


def _table(monkeypatch, *rows: tuple[str, tuple[str, ...], str]) -> None:
    """Install the wall table the test argues with: `(name, declared inputs, command)` per row.

    One value, and it is the same one `refresh` runs and `wall_paths` derives the digest from, so a
    test cannot set up a reading its certificates were not computed over.
    """
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        tuple(
            tip_audit.Wall(name, f"{name}'s number", declared, command, command)
            for name, declared, command in rows
        ),
    )


def _commit(root: Path, message: str) -> None:
    """Stage everything and commit: the temp tree's whole history is these calls."""
    for args in (("add", "-A"), ("commit", "-qm", message)):
        assert tip_audit.git(*args, root=root) is not None


def _verdict(root: Path) -> list[str]:
    """What the merge step says: the refusal lines only, `wall: why`."""
    audit = tip_audit.Audit()
    audit.walls = tip_audit.walls(root)
    tip_audit.certs(audit, root)
    return [f"{one.subject}: {one.why}" for one in audit.failures]


def _reader(root: Path, name: str, *, code: int = 0, sleep: float = 0.0) -> str:
    """A wall command the test owns: it writes `ran.log`, sleeps, and exits with `code`.

    The script lives *beside* the temp repo, never in it: an untracked file would make the tree
    dirty, and a dirty tree is the refusal `record` already owns -- the cost case would then pass
    for the wrong reason. A command naming a path `HEAD` does not carry contributes nothing to the
    digest (`tip_inputs.wall_inputs` filters the derived half), so the certificate is computed over
    the wall's declared input exactly as if the command were empty.
    """
    script = root.parent / f"{name}.py"
    script.write_text(
        "import sys, time\n"
        f"open({str(root.parent / 'ran.log')!r}, 'a', encoding='utf-8').write({name!r} + '\\n')\n"
        f"time.sleep({sleep})\n"
        f"sys.exit({code})\n",
        encoding="utf-8",
    )
    return f"{sys.executable} {script}"


def _stamps(root: Path) -> dict[str, dict[str, str]]:
    """The certificate file as a reader sees it, so an assertion compares the thing itself."""
    return json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]


# --- the remedy: one command re-reads the walls that are stale, and signs for nothing else ----
def test_the_refresh_re_reads_the_stale_wall_and_records_it(tmp_path, monkeypatch) -> None:
    """The remedy, end to end: an input moves, one command re-reads the wall and certifies it.

    This is the defect the lane exists for. Before it a lane had to remember `make sabotage`, then
    `make tip-audit ARGS=--record`, for each of four walls; the refusal printed one of the four and
    one of them no lane may run. A lane under pressure types the `--record` alone and the stamp then
    certifies a reading nobody took.
    """
    root = _repo(tmp_path, monkeypatch)
    assert tip_stamps.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor, and no re-read of the wall")
    assert _verdict(root), "precondition: the moved tree refuses"

    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")))
    assert tip_stamps.refresh(root) == 0
    assert (root.parent / "ran.log").exists(), "the refresh must actually run the wall's command"
    assert _verdict(root) == [], "a wall that ran and was recorded must clear its own refusal"


def test_a_failed_read_signs_nothing_and_names_the_wall(tmp_path, monkeypatch, capsys) -> None:
    """The promise that cannot be broken by accident: a read that failed is not a reading.

    The certificate is compared byte for byte, so a refresh that failed *and* wrote a stamp -- the
    one shape worse than no check at all -- cannot pass this.
    """
    root = _repo(tmp_path, monkeypatch)
    assert tip_stamps.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")

    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", code=3)))
    assert tip_stamps.refresh(root) == 2
    assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before, (
        "a failed read must leave the old certificate byte for byte"
    )
    assert "sabotage" in capsys.readouterr().err, "the refusal must name the wall it could not read"


def test_a_partial_refresh_signs_only_the_wall_that_ran(tmp_path, monkeypatch) -> None:
    """Two stale walls, one red: the green one is certified at this tree, the red one is not.

    `--record`'s own rule one level up. Without it a lane that paid 48 s for `sabotage` and then
    met a red `parity` would pay the 48 s again on the next run, which is how a remedy stops
    being typed.
    """
    root = _repo(tmp_path, monkeypatch)
    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), ""),
        ("parity", ("other.py",), ""),
    )
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "the other wall's subject")
    assert tip_stamps.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "both subjects moved")
    parity_before = _stamps(root)["parity"]

    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")),
        ("parity", ("other.py",), _reader(root, "parity", code=4)),
    )
    assert tip_stamps.refresh(root) == 2
    after = _stamps(root)
    assert after["parity"] == parity_before, "the wall that failed keeps its own certificate"
    assert after["sabotage"]["inputs"] != parity_before["inputs"], after
    assert [name for name, _n, _s, _st in tip_audit.walls(root) if _st != tip_audit.OK] == [
        "parity"
    ], after


def test_a_current_wall_is_not_re_run(tmp_path, monkeypatch) -> None:
    """A wall whose inputs did not move is not re-read -- proved by the cost, not the message.

    Measured, because "it did not run" is exactly the claim a printout can fake: the command sleeps
    1.5 s, the refresh is required to return in under half of that, and the marker file the command
    writes must not exist.
    """
    root = _repo(tmp_path, monkeypatch)
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", sleep=1.5)))
    assert tip_stamps.record(root) == 0
    _commit(root, "the certificate, as a lane commits it")
    started = time.monotonic()
    assert tip_stamps.refresh(root) == 0
    spent = time.monotonic() - started
    assert not (root.parent / "ran.log").exists(), "a current wall must not be re-read"
    assert spent < 0.75, (
        f"the no-op refresh spent {spent:.2f} s against the wall's 1.50 s: it ran the command"
    )


def test_the_cost_is_said_before_it_is_spent(tmp_path, monkeypatch, capsys) -> None:
    """The banner: every stale wall, its last measured seconds, and the total, before any run.

    The lane's failure mode this prevents is discovering the price after paying it -- 48 s on
    `sabotage` is fine when it is stated, and a stall when it is not. The measurement replaces the
    estimate after the run, so the number a lane reads next time is this command's own.
    """
    root = _repo(tmp_path, monkeypatch)
    assert tip_stamps.record(root) == 0
    stamps_path = root / "tip_stamps.json"
    stamped = json.loads(stamps_path.read_text(encoding="utf-8"))
    stamped["wall"]["sabotage"]["seconds"] = 42.5
    stamps_path.write_text(json.dumps(stamped, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _commit(root, "a cost was measured on this wall")
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")

    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", sleep=0.2)))
    assert tip_stamps.refresh(root) == 0
    out = capsys.readouterr().out
    assert "42.5" in out, f"the banner must say what the last read cost: {out}"
    assert "total" in out, f"the banner must say what the whole refresh costs: {out}"
    after = _stamps(root)["sabotage"]
    assert after["seconds"] != 42.5, (
        f"the run replaces the estimate with its own measurement: {after}"
    )


def test_the_loop_exits_with_the_worst_wall(tmp_path, monkeypatch) -> None:
    """The exit is the worst wall's verdict: one red among greens is still a refresh that failed.

    Otherwise a lane that read three walls and met one red would read exit 0 and carry on with a
    certificate that is stale by its own file. The neighbour -- every stale wall green -- must be 0,
    or the exit says nothing at all.
    """
    root = _repo(tmp_path, monkeypatch)
    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), ""),
        ("parity", ("other.py",), ""),
    )
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "the other wall's subject")
    assert tip_stamps.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "both subjects moved")

    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", code=5)),
        ("parity", ("other.py",), _reader(root, "parity")),
    )
    assert tip_stamps.refresh(root) == 2, "a red wall is not signed, and the exit says so"
    _commit(root, "parity's reading, as a lane commits it")
    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")),
        ("parity", ("other.py",), _reader(root, "parity")),
    )
    assert tip_stamps.refresh(root) == 0, "the neighbour: every stale wall read is a green refresh"


def test_record_alone_cannot_upgrade_a_certificate_nobody_re_read(tmp_path, monkeypatch) -> None:
    """`--record` typed alone signs the walls it was pointed at, and the verb is what stops it.

    Two walls, both stale, and `record(only=...)` -- what `refresh` calls -- is asked for one.
    The other keeps its sha *and* its measured seconds, so a lane cannot re-date or re-price a
    reading it did not take. A plain `record()` on the same tree signs both, which is exactly the
    shape the refusal now sends to `make walls-refresh` instead.
    """
    root = _repo(tmp_path, monkeypatch)
    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), ""),
        ("parity", ("other.py",), ""),
    )
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "the other wall's subject")
    assert tip_stamps.record(root) == 0
    stamps_path = root / "tip_stamps.json"
    stamped = json.loads(stamps_path.read_text(encoding="utf-8"))
    stamped["wall"]["parity"]["seconds"] = 8.5
    stamps_path.write_text(json.dumps(stamped, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _commit(root, "parity's reading cost 8.5 s at its own tree")
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "both subjects moved, and nobody re-read either")
    before = _stamps(root)["parity"]

    assert tip_stamps.record(root, only=frozenset({"sabotage"}), seconds={"sabotage": 12.0}) == 0
    after = _stamps(root)
    assert after["parity"] == before, "a wall nobody read keeps its sha and its measured seconds"
    assert after["sabotage"]["seconds"] == 12.0, after
    assert after["sabotage"]["sha"] != before["sha"], "and the wall that ran is signed here"
