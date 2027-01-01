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
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "."]\nscan_roots = ["."]\n',
        encoding="utf-8",
    )
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        tip_audit.git(*args, root=root)
    (root / "wall_dep.py").write_text("X = 1\n", encoding="utf-8")
    _commit(root, "the wall's subject")
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), ""))
    monkeypatch.setattr(tip_stamps, "STAMPS", root / "tip_stamps.json")
    return root


#: The line every fake wall prints when it ran and reported: `sabotage: 3 verdict`. A wall's
#: `verdict` is what separates "the gate ran and said red" from "it never got that far".
VERDICT = r"{name}: \d+ verdict"


def _table(monkeypatch, *rows: tuple[str, tuple[str, ...], str]) -> None:
    """Install the wall table the test argues with: `(name, declared inputs, command)` per row.

    One value, and it is the same one `refresh` runs and `wall_paths` derives the digest from, so a
    test cannot set up a reading its certificates were not computed over.
    """
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        tuple(
            tip_audit.Wall(
                name, f"{name}'s number", declared, command, command, VERDICT.format(name=name)
            )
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


def _reader(
    root: Path, name: str, *, code: int = 0, sleep: float = 0.0, verdict: bool = True
) -> str:
    """A wall command the test owns: it writes `ran.log`, sleeps, prints a verdict, exits `code`.

    `verdict=False` is the other kind of failure -- a crash, a missing module, a usage error --
    which prints no line the wall ever prints, and that is the difference between a red reading
    and no reading at all.

    The script lives *beside* the temp repo, never in it: an untracked file would make the tree
    dirty, and a dirty tree is the refusal `record` already owns -- the cost case would then pass
    for the wrong reason. A command naming a path `HEAD` does not carry contributes nothing to the
    digest (`tip_inputs.wall_inputs` filters the derived half), so the certificate is computed over
    the wall's declared input exactly as if the command were empty.
    """
    script = root.parent / f"{name}.py"
    # A traceback is the shape of every non-run this guard exists for: output, and no verdict.
    said = (
        f"print({name!r} + ': 3 verdict')"
        if verdict
        else "print('Traceback (most recent call last):')"
    )
    script.write_text(
        "import sys, time\n"
        f"open({str(root.parent / 'ran.log')!r}, 'a', encoding='utf-8').write({name!r} + '\\n')\n"
        f"{said}\n"
        "sys.stdout.flush()\n"
        f"time.sleep({sleep})\n"
        f"sys.exit({code})\n",
        encoding="utf-8",
    )
    return f"{sys.executable} {script}"


def _dangling(root: Path) -> str:
    """A local commit object with HEAD's tree and no ref: present here, reachable from no branch."""
    head = tip_audit.git("rev-parse", "HEAD", root=root)
    sha = tip_audit.git("commit-tree", f"{head}^{{tree}}", "-p", head, "-m", "dangling", root=root)
    assert sha and tip_audit.git("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", root=root)
    return sha


def _stamps(root: Path) -> dict[str, dict[str, str]]:
    """The certificate file as a reader sees it, so an assertion compares the thing itself."""
    return json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]


def _sign(root: Path, **kw) -> int:
    """Record this tree as read *with a verdict*, which is what `refresh` writes after a run.

    `record` alone is a hand signature and claims no verdict, so the baseline every test here
    needs -- "a certificate was taken at this tree" -- has to carry what a reading said. The
    absence of that verdict is now a state of its own (`UNSIGNED`), and
    `test_record_alone_cannot_clear_a_stale_tree` is where it is measured.
    """
    kw.setdefault("states", {wall.name: "green" for wall in tip_audit.WALLS})
    return tip_stamps.record(root, **kw)


# --- the remedy: one command re-reads the walls that are stale, and signs for nothing else ----
# --- the escape hatch: a hand signature may not clear what nobody read -------------------------
def test_a_run_may_sign_a_wall_a_hand_signature_marked_unsigned(tmp_path, monkeypatch) -> None:
    """The remedy the refusal names has to work on the tree it names: same tree, a run signs it.

    A hand signature leaves `UNSIGNED`, and `make walls-refresh` is what the page tells a lane to
    run -- but refresh only signs what it reads, and a stamp whose inputs already match used to be
    kept untouched, verdict or no verdict. So the verb would have run every wall and signed none,
    leaving the page red forever while its exit code said it succeeded. A caller that *brings* a
    reading may now add it to a certificate the tree has not moved under.
    """
    root = _repo(tmp_path, monkeypatch)
    assert tip_stamps.record(root) == 2, "the hand signature that leaves it unsigned"
    _commit(root, "the hand signature")
    assert "state" not in _stamps(root)["sabotage"], "precondition: unsigned"
    assert _verdict(root), "precondition: the page refuses an unsigned wall"

    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")))
    assert tip_stamps.refresh(root) == 0, "the verb the refusal names must clear it"
    assert _stamps(root)["sabotage"]["state"] == "green", _stamps(root)
    assert _verdict(root) == [], "a run's verdict at this tree is a certificate"


def test_record_alone_cannot_clear_a_stale_tree(tmp_path, monkeypatch, capsys) -> None:
    """The mode that skips the reading may not lower the count -- measured on the real tree 17 Dec.

    `make tip-audit ARGS=--record` on a two-red tree printed `recorded parameter-proofs, scenarios`,
    exit 0, and the very next page read `0 of 4 wall(s) STALE`, exit 0: no wall run, and every
    certificate's `state` dropped. That is this repo's own defect class wearing the remedy's
    clothes -- a status that reads as success while its subject was never measured -- and the
    hatch was open because a stamp's missing verdict was indistinguishable from an `ok` one.

    So a hand signature records no `state`, the audit grades it `UNSIGNED`, the page stays red, and
    the write itself exits 2: a recorded signature is not a cleared certificate.
    """
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor, and nobody read the wall")
    assert _verdict(root), "precondition: the moved tree refuses"

    assert tip_stamps.record(root) == 2, "a hand signature may not read as a cleared certificate"
    err = capsys.readouterr().err
    assert "walls-refresh" in err, "the refusal names the verb that signs"
    assert "would clear it without reading it again" in err, (
        f"and says which refusal this is: a run's reading dropped, not merely a moved input: {err}"
    )

    stamp = _stamps(root)["sabotage"]
    assert "state" not in stamp, f"a hand signature claims no verdict: {stamp}"
    assert stamp["inputs"] == tip_audit.inputs_digest(
        tip_audit.wall_paths(tip_audit.WALLS[0], root), root
    ), "and it does record the tree it was signed at"
    graded = {one[0]: one[3] for one in tip_audit.walls(root)}["sabotage"]
    assert graded == tip_audit.UNSIGNED, graded
    assert _verdict(root), "current and unmeasured is red: the page may not vouch for it"


def test_record_on_a_current_tree_still_does_what_it_always_did(tmp_path, monkeypatch) -> None:
    """The legitimate neighbour: nothing moved, so `--record` is a no-op that exits 0.

    The refusal above must not turn the command into an error for the lane that already had this
    tree -- the whole point of a no-growth ratchet is that the safe case stays boring. Nothing is
    rewritten, no verdict is dropped, and the page does not change.
    """
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
    _commit(root, "the certificate this tree was read at")
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")

    assert tip_stamps.record(root) == 0
    assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before, (
        "nothing moved: a record that rewrites the file is a record that can drop a verdict"
    )
    assert _verdict(root) == []
    assert _stamps(root)["sabotage"]["state"] == "green", _stamps(root)


def test_the_refresh_re_reads_the_stale_wall_and_records_it(tmp_path, monkeypatch) -> None:
    """The remedy, end to end: an input moves, one command re-reads the wall and certifies it.

    This is the defect the lane exists for. Before it a lane had to remember `make sabotage`, then
    `make tip-audit ARGS=--record`, for each of four walls; the refusal printed one of the four and
    one of them no lane may run. A lane under pressure types the `--record` alone and the stamp then
    certifies a reading nobody took.
    """
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor, and no re-read of the wall")
    assert _verdict(root), "precondition: the moved tree refuses"

    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")))
    assert tip_stamps.refresh(root) == 0
    assert (root.parent / "ran.log").exists(), "the refresh must actually run the wall's command"
    assert _verdict(root) == [], "a wall that ran and was recorded must clear its own refusal"
    assert _stamps(root)["sabotage"]["state"] == "green", _stamps(root)


def test_a_failed_read_signs_nothing_and_names_the_wall(tmp_path, monkeypatch, capsys) -> None:
    """The promise that cannot be broken by accident: a read that failed is not a reading.

    The certificate is compared byte for byte, so a refresh that failed *and* wrote a stamp -- the
    one shape worse than no check at all -- cannot pass this.
    """
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")

    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", code=3, verdict=False)),
    )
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
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "both subjects moved")
    parity_before = _stamps(root)["parity"]

    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")),
        ("parity", ("other.py",), _reader(root, "parity", code=4, verdict=False)),
    )
    assert tip_stamps.refresh(root) == 2
    after = _stamps(root)
    assert after["parity"] == parity_before, "the wall that failed keeps its own certificate"
    assert after["sabotage"]["inputs"] != parity_before["inputs"], after
    assert [one[0] for one in tip_audit.walls(root) if one[3] != tip_audit.OK] == ["parity"], after


def test_a_current_wall_is_not_re_run(tmp_path, monkeypatch) -> None:
    """A wall whose inputs did not move is not re-read -- proved by the cost, not the message.

    Measured, because "it did not run" is exactly the claim a printout can fake: the command sleeps
    1.5 s, the refresh is required to return in under half of that, and the marker file the command
    writes must not exist.
    """
    root = _repo(tmp_path, monkeypatch)
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", sleep=1.5)))
    assert _sign(root) == 0
    _commit(root, "the certificate, as a lane commits it")
    started = time.monotonic()
    assert tip_stamps.refresh(root) == 0
    spent = time.monotonic() - started
    assert not (root.parent / "ran.log").exists(), "a current wall must not be re-read"
    assert spent < 0.75, (
        f"the no-op refresh spent {spent:.2f} s against the wall's 1.50 s: it ran the command"
    )


def test_a_red_reading_at_another_tree_is_re_read(tmp_path, monkeypatch) -> None:
    """A red reading is not a clearance: a fix outside the table must re-sign the wall.

    Measured on the real tree at `45e0668f2`: `sabotage` was read red at `36bb805d5` (two gates
    running a spawn count), the fix landed in `scripts/tests/suppression_ratchet.py` -- a file the
    wall's input table does not name -- so the digest never moved and `refresh` skipped a red wall
    whose tree was gone. A red reading says the wall was red *there*; only a re-read says what it
    says here.
    """
    root = _repo(tmp_path, monkeypatch)
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", code=1)))
    assert tip_stamps.refresh(root) == 0, "precondition: a reported red is a signed reading"
    assert _stamps(root)["sabotage"]["state"] == "red", _stamps(root)
    (root / "README.md").write_text("a fix the table does not name\n", encoding="utf-8")
    _commit(root, "the fix lands outside the declared inputs")

    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")))
    assert tip_stamps.refresh(root) == 0
    stamp = _stamps(root)["sabotage"]
    assert stamp["state"] == "green", "the re-read at this tree is what signs it green"
    assert stamp["sha"] == tip_audit.git("rev-parse", "--short", "HEAD", root=root), stamp


def test_the_cost_is_said_before_it_is_spent(tmp_path, monkeypatch, capsys) -> None:
    """The banner: every stale wall, its last measured seconds, and the total, before any run.

    The lane's failure mode this prevents is discovering the price after paying it -- 48 s on
    `sabotage` is fine when it is stated, and a stall when it is not. The measurement replaces the
    estimate after the run, so the number a lane reads next time is this command's own.
    """
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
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


def test_a_red_wall_that_reported_is_signed_as_a_red_read(tmp_path, monkeypatch) -> None:
    """The ruling: a wall that printed its own verdict has been read, whatever its exit code.

    `make sabotage` exits 1 on its coverage pin and `make parameter-proofs` exits 2 on a registry
    row no
    proof names -- both ran, both reported, both are red *readings*. Refusing to sign them treated
    "the gate ran and said red" as "nobody read it", which is the distinction `rg` exit 1 (absent)
    and 127 (never ran) exists for. The stamp carries what the reading said, so a reader sees the
    red without the verb pretending the wall was never read.
    """
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")

    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", code=1)))
    assert tip_stamps.refresh(root) == 0, "a reported red is a read: the refresh succeeded"
    stamp = _stamps(root)["sabotage"]
    assert stamp["state"] == "red", stamp
    assert stamp["sha"] == tip_audit.git("rev-parse", "--short", "HEAD", root=root), stamp
    assert _verdict(root) == [], "and its certificate is current at this tree"


def test_a_command_that_printed_no_verdict_signs_nothing(tmp_path, monkeypatch) -> None:
    """The other half of the ruling: a run that never reported is not a reading.

    The fake wall prints a traceback and exits non-zero, which is the shape of a crash, a missing
    module or a usage error: output, no verdict. A refresh that signed this would be certifying a
    wall nobody read, and the certificate is compared byte for byte so it cannot happen quietly.
    """
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")

    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", code=2, verdict=False)),
    )
    assert tip_stamps.refresh(root) == 2
    assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before, (
        "a run with no verdict must leave the old certificate byte for byte"
    )


def test_a_timeout_is_not_a_verdict(tmp_path, monkeypatch) -> None:
    """A wall that printed its verdict and then hung did not finish the reading.

    `RUN_CAP` is the harness's own cap, and a wedge is a finding rather than a refresh: the output
    looks like a reading because the first line is one, so the rule has to be "the command finished
    and reported", never "the output contained the words".
    """
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")

    monkeypatch.setattr(tip_stamps, "RUN_CAP", 0.3)
    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", sleep=1.2)),
    )
    assert tip_stamps.refresh(root) == 2, "a timeout names the wall and signs nothing"
    assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before


def test_the_loop_exits_with_the_worst_wall(tmp_path, monkeypatch) -> None:
    """Exit 0 only when every stale wall reported: one unread wall is still a failed refresh.

    The worst outcome is now *no reading*, not *a red one* -- a reported red is signed and named.
    Otherwise a lane that read three walls and met one crash would carry on with a certificate that
    is stale by its own file.
    """
    root = _repo(tmp_path, monkeypatch)
    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), ""),
        ("parity", ("other.py",), ""),
    )
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "the other wall's subject")
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "both subjects moved")

    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage", code=5)),
        ("parity", ("other.py",), _reader(root, "parity", verdict=False)),
    )
    assert tip_stamps.refresh(root) == 2, "one wall that never reported fails the loop"
    assert _stamps(root)["sabotage"]["state"] == "red", "and the wall that did report is signed"
    _commit(root, "sabotage's red reading, as a lane commits it")
    _table(
        monkeypatch,
        ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")),
        ("parity", ("other.py",), _reader(root, "parity")),
    )
    assert tip_stamps.refresh(root) == 0, "the neighbour: every stale wall reporting is a refresh"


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
    assert _sign(root) == 0
    stamps_path = root / "tip_stamps.json"
    stamped = json.loads(stamps_path.read_text(encoding="utf-8"))
    stamped["wall"]["parity"]["seconds"] = 8.5
    stamps_path.write_text(json.dumps(stamped, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _commit(root, "parity's reading cost 8.5 s at its own tree")
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "both subjects moved, and nobody re-read either")
    before = _stamps(root)["parity"]

    assert _sign(root, only=frozenset({"sabotage"}), seconds={"sabotage": 12.0}) == 0
    after = _stamps(root)
    assert after["parity"] == before, "a wall nobody read keeps its sha and its measured seconds"
    assert after["sabotage"]["seconds"] == 12.0, after
    assert after["sabotage"]["sha"] != before["sha"], "and the wall that ran is signed here"


def test_current_requires_an_ancestor_and_rejects_local_unreachable_objects(
    tmp_path, monkeypatch
) -> None:
    """The CI root cause: a rewritten pre-rebase sha exists locally but is not in HEAD's history."""
    root = _repo(tmp_path, monkeypatch)
    paths = tip_audit.wall_paths(tip_audit.WALLS[0], root)
    first = tip_audit.git("rev-parse", "--short=9", "HEAD", root=root)
    digest = tip_audit.inputs_digest(paths, root)
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "an unrelated commit")
    stamp = {"sha": first, "inputs": digest, "state": "green"}
    assert tip_stamps.current(stamp, paths, root) is True, "an ancestor still certifies the tree"

    dangling = _dangling(root)
    assert tip_audit.inputs_digest(paths, root, dangling) == digest, "local object, same tree"
    short = tip_audit.git("rev-parse", "--short=9", dangling, root=root)
    assert tip_stamps.current({**stamp, "sha": short}, paths, root) is False
    clause = tip_stamps.clause({**stamp, "sha": short}, short, paths, root)
    assert "not reachable from HEAD" in clause
    tip_audit.git("update-ref", "refs/heads/side", dangling, root=root)
    assert tip_stamps.current({**stamp, "sha": short}, paths, root) is False, (
        "a sibling branch commit is not an ancestor of HEAD either"
    )


def test_record_and_refresh_do_not_keep_or_sign_a_dangling_sha(tmp_path, monkeypatch) -> None:
    """Keep-old must reject a dangling sha, and refresh must sign a reachable HEAD."""
    root = _repo(tmp_path, monkeypatch)
    paths = tip_audit.wall_paths(tip_audit.WALLS[0], root)
    assert _sign(root) == 0
    _commit(root, "the certificate at the first commit")
    dangling = _dangling(root)
    table = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))
    table["wall"]["sabotage"]["sha"] = tip_audit.git("rev-parse", "--short=9", dangling, root=root)
    (root / "tip_stamps.json").write_text(json.dumps(table, indent=2) + "\n", encoding="utf-8")
    _commit(root, "the certificate now names a dangling local object")
    assert tip_stamps.current(_stamps(root)["sabotage"], paths, root) is False

    assert tip_stamps.record(root, states={"sabotage": "green"}) == 0
    rewritten = _stamps(root)["sabotage"]
    assert rewritten["sha"] == tip_audit.git("rev-parse", "--short", "HEAD", root=root), rewritten
    assert rewritten["state"] == "green", rewritten
    assert tip_stamps.current(rewritten, paths, root) is True

    dangling = _dangling(root)
    table = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))
    table["wall"]["sabotage"]["sha"] = tip_audit.git("rev-parse", "--short=9", dangling, root=root)
    (root / "tip_stamps.json").write_text(json.dumps(table, indent=2) + "\n", encoding="utf-8")
    _commit(root, "dangling again, now for refresh")
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root, "sabotage")))
    assert tip_stamps.refresh(root) == 0
    refreshed = _stamps(root)["sabotage"]
    assert refreshed["sha"] == tip_audit.git("rev-parse", "--short", "HEAD", root=root), refreshed
    assert refreshed["state"] == "green", refreshed
    assert tip_stamps.current(refreshed, paths, root) is True
    assert "sabotage" in (root.parent / "ran.log").read_text(encoding="utf-8"), "it re-read"


def test_the_tip_signal_reds_on_a_dangling_sha_and_names_it_unreachable(
    tmp_path, monkeypatch, capsys
) -> None:
    """The exact pre-push signal names the dangling sha and refuses to call the stamp current."""
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
    _commit(root, "the certificate at the first commit")
    dangling = _dangling(root)
    table = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))
    table["wall"]["sabotage"]["sha"] = tip_audit.git("rev-parse", "--short=9", dangling, root=root)
    (root / "tip_stamps.json").write_text(json.dumps(table, indent=2) + "\n", encoding="utf-8")
    _commit(root, "the certificate names a dangling local object")

    assert tip_stamps.signal(root) == 1
    out = capsys.readouterr().out
    assert "wall-signal: RED" in out and "1 wall(s) need a fresh certificate" in out, out
    assert "sabotage" in out and "not reachable from HEAD" in out, out
    assert any("not reachable from HEAD" in line for line in _verdict(root)), _verdict(root)
