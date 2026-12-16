"""`make tip-audit` bites: each of the four checks reds on the defect the review found by hand.

The wall this file guards is the one that audits the other four, so its own failure mode is the
worst in the tree: an audit that prints `ok` while a certificate is stale is how four walls read
green in one report and reject in the next. Every test here replays one of the night's findings on
a temporary tree and asserts the check names it -- red first, on the same input the green run uses.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]

REGISTRY = tip_audit.ROOT / "harness" / "knob_proofs.toml"


def _row(target: str = "guarded.py", find: str = "KEEP = 'k'") -> sabotage.Entry:
    """One catalogue row, built as a value: the audit reads `Entry` objects and nothing else."""
    return sabotage.Entry(
        name="a-guard",
        guard="gate.sh::test_it",
        target=target,
        find=find,
        replace="KEEP = 'changed'",
        gate="sh gate.sh",
        expect="guarded",
        note="one row, one anchor, one gate",
    )


def _tree(tmp_path: Path, *, anchor: str = "KEEP = 'k'") -> Path:
    """A tree with the target the row names, and the line the row's anchor is."""
    (tmp_path / "guarded.py").write_text(f"VALUE = 1\n{anchor}\n", encoding="utf-8")
    return tmp_path


def test_a_moved_anchor_is_red_without_running_a_mutation(tmp_path, monkeypatch) -> None:
    """The review's first finding: a refactor moved the line and the row silently stopped biting.

    The anchor is the *only* thing checked, and this test proves that is enough -- the row is
    otherwise identical to the green case, so a stale line is the whole difference. A mutation run
    would report `INEFFECTIVE` too, forty seconds later; this reports it in a millisecond.
    """
    root = _tree(tmp_path, anchor="KEEP = 'the refactor moved this line'")
    monkeypatch.setattr(tip_audit, "_catalogue", lambda: ([_row()], {}, ()))
    audit = tip_audit.Audit()
    tip_audit.anchors(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert "does not occur in guarded.py" in audit.findings[0].why


def test_the_same_row_is_green_while_the_anchor_is_there(tmp_path, monkeypatch) -> None:
    """The neighbour of the red above, on the same tree: the pair is what makes the red evidence."""
    root = _tree(tmp_path)
    monkeypatch.setattr(tip_audit, "_catalogue", lambda: ([_row()], {}, ()))
    audit = tip_audit.Audit()
    tip_audit.anchors(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.OK], audit.findings


def test_a_manifest_row_that_stops_declaring_a_row_reds_by_name(tmp_path) -> None:
    """The witness is read, not assumed: a `row` instrument downgraded to `text` is a number
    nobody measures any more, and the red says so instead of quoting the table that asked for it.
    """
    root = _root(tmp_path)
    manifest = root / "harness" / "selftest.toml"
    text = manifest.read_text(encoding="utf-8")
    at = text.index('name = "scenarios"')
    end = text.index("[[instrument]]", at)
    block = text[at:end].replace('expect = "row"', 'expect = "text"')
    manifest.write_text(text[:at] + block + text[end:], encoding="utf-8")
    audit = tip_audit.Audit()
    tip_audit.census(audit, root)
    assert [one.subject for one in audit.failures] == ["scenarios"], [
        one.why for one in audit.failures
    ]
    assert "no longer declares `scenarios`" in audit.failures[0].why


def test_a_number_whose_witness_is_gone_reds_by_name(tmp_path) -> None:
    """The other direction: a module whose printed lines were refactored away is a number with
    no owner, and the census names it rather than inheriting its existence from a table.
    """
    root = _root(tmp_path)
    (root / "scripts" / "impact.py").write_text(
        "# the printed lines moved away\n", encoding="utf-8"
    )
    audit = tip_audit.Audit()
    tip_audit.census(audit, root)
    assert {one.subject for one in audit.failures} == {"impact-fan-in", "impact-selected-tests"}, [
        one.why for one in audit.failures
    ]
    assert "impact.py no longer holds" in audit.failures[0].why


def test_a_registry_row_with_no_witness_reds_by_name(tmp_path) -> None:
    """The inverse: a row nothing outside the registry would miss is a number this check cannot
    defend, so it reds and asks for the artefact -- never an `ok` from a self-derived set.
    """
    extra = (
        '[[instrument]]\nname = "a-number-nobody-reads"\nentry = "scripts/a.py"\n'
        'command = "make a"\nnumber = "a"\nproves = "nothing a reader could act on"\n'
        'proof = "a_phantom_row_moves_the_card"\n'
    )
    root = _root(tmp_path, registry=REGISTRY.read_text(encoding="utf-8") + extra)
    audit = tip_audit.Audit()
    tip_audit.census(audit, root)
    assert [one.subject for one in audit.failures] == ["a-number-nobody-reads"], [
        one.why for one in audit.failures
    ]
    assert "no witness outside" in audit.failures[0].why


@pytest.mark.parametrize("name", [row.name for row in tip_audit.knob_proofs.load_registry()])
def test_deleting_any_registry_row_reds_by_name(name: str, tmp_path) -> None:
    """The finding: a deleted row left every wall green, so seven of thirteen numbers could
    vanish. Each is deleted here in a temp copy of the registry -- the shipped tree is never
    touched -- and the census must name *that* row and nothing else. Before the witness table
    this stayed green for `spawn-pins`, `card`, `check-sizes`, `selftest-count`,
    `doc-citation-census`, `impact-fan-in` and `impact-selected-tests`.
    """
    root = _root(tmp_path, drop=name)
    assert _row_count(root) == _row_count(tip_audit.ROOT) - 1
    proof = {row.name: row.proof for row in _rows(tip_audit.ROOT)}[name]
    audit = tip_audit.Audit()
    tip_audit.census(audit, root)
    named = [one.subject for one in audit.failures if one.subject != "proof coverage"]
    assert named == [name], [one.why for one in audit.failures]
    assert "registers no row for it" in audit.failures[0].why
    # The second, independent red: the proof its row ran is now a function nothing runs.
    coverage = [one for one in audit.failures if one.subject == "proof coverage"]
    assert coverage and proof in coverage[0].why, (proof, [one.why for one in audit.failures])


def test_the_shipped_tree_has_a_witness_for_every_registered_number() -> None:
    """The neighbour of the thirteen reds, on the real tree: the same census is green, and the
    witnesses it checked are exactly the registered numbers -- the pair is what makes a deletion
    loud, and an unregistered number loud too.
    """
    audit = tip_audit.Audit()
    tip_audit.census(audit)
    assert not audit.failures, [one.why for one in audit.failures]
    registered = [row.name for row in tip_audit.knob_proofs.load_registry()]
    checked = {one.subject for one in audit.findings} - {"proof coverage"}
    assert checked == set(registered)
    assert len(registered) == len(tip_audit.knob_proofs.WITNESSES)


def _rows(root: Path):
    return tip_audit.knob_proofs.load_registry(root / "harness" / "knob_proofs.toml")


def _row_count(root: Path) -> int:
    return len(_rows(root))


def _root(tmp_path: Path, *, drop: str = "", registry: str = "") -> Path:
    """A temp tree holding the shipped witnesses, and the registry minus one row when asked.
    Only the artefacts the census reads are copied: this is a copy of the tree's claims, not a
    fixture that answers for them.
    """
    for where in sorted({one[2] for one in tip_audit.knob_proofs.WITNESSES}):
        target = tmp_path / where
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((tip_audit.ROOT / where).read_bytes())
    text = registry or REGISTRY.read_text(encoding="utf-8")
    if drop:
        blocks = text.split("[[instrument]]")
        keep = [one for one in blocks[1:] if f'name = "{drop}"' not in one]
        assert len(keep) == len(blocks) - 2, f"{drop} is not a row of the registry"
        text = blocks[0] + "".join("[[instrument]]" + one for one in keep)
    (tmp_path / "harness").mkdir(parents=True, exist_ok=True)
    (tmp_path / "harness" / "knob_proofs.toml").write_text(text, encoding="utf-8")
    return tmp_path


def test_one_number_read_by_three_walls_reds_when_the_owner_disagrees(tmp_path) -> None:
    """The review's sharpest agreement finding: `0/15` printed beside a sibling wall's twelve.

    One owner module, three readers, and a pin that no longer matches the count. The red names the
    walls, because "somebody is wrong" is not actionable and "these three cannot all be right" is.
    """
    owner = next(one[1] for one in tip_audit.SHARED if one[0] == "spawn counter")
    (tmp_path / owner).parent.mkdir(parents=True)
    (tmp_path / owner).write_text(
        'def outside_counts():\n    return {"harness": 117}\n\n\nOUTSIDE_PINS = {"harness": 115}\n',
        encoding="utf-8",
    )
    audit = tip_audit.Audit()
    tip_audit.shared(audit, tmp_path)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    why = audit.findings[0].why
    assert "117" in why and "115" in why and "sabotage" in why


def test_an_argument_is_a_refusal() -> None:
    """A mode nobody audited must not print a green: the tool has one page and its two modes."""
    assert tip_audit.main(["--only", "anchors"]) == 2


@pytest.mark.parametrize(
    "argv",
    [
        ["--require-tip", "--require-tip"],
        ["--record", "extra"],
        ["--refresh", "--record"],
        ["--refresh", "--require-tip"],
    ],
)
def test_a_repeated_or_mixed_mode_is_a_refusal(argv: list[str]) -> None:
    """Two modes in one run would be a page that measured one thing and printed another."""
    assert tip_audit.main(argv) == 2


# --- the refusal: a certificate is not older than the tree it is carried onto --------------
def _repo(tmp_path: Path, monkeypatch) -> Path:
    """A one-file git repo whose single wall depends on that file, and nothing else.

    The wall table and the stamp file are monkeypatched onto it, so the tree is the *whole* input
    to the verdict: no second checkout, no fixtures from this repo, nothing to read by accident.
    """
    root = tmp_path / "repo"
    root.mkdir()
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        tip_audit.git(*args, root=root)
    (root / "wall_dep.py").write_text("X = 1\n", encoding="utf-8")
    _commit(root, "the wall's subject")
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        (tip_audit.Wall("sabotage", "guards that bit", ("wall_dep.py",), ""),),
    )
    monkeypatch.setattr(tip_audit, "STAMPS", root / "tip_stamps.json")
    return root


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


def test_a_moved_input_reds_the_merge_by_wall_name_and_both_shas(tmp_path, monkeypatch) -> None:
    """Item 3 of the brief, unforgeably: commit a file the wall depends on, run nothing, refuse.

    The certificate is read at one tree; the tree moves; the next merge must not carry it. The
    line names the wall, the sha the reading was taken at and `HEAD`, because a red that says
    only `STALE` is what got scrolled past for three hours.
    """
    root = _repo(tmp_path, monkeypatch)
    assert tip_audit.record(root) == 0
    assert _verdict(root) == [], "a recorded certificate must pass on the tree it was read at"
    read_at = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"][
        "sabotage"
    ]["sha"]

    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor, and no re-read of the wall")
    head = tip_audit.git("rev-parse", "--short", "HEAD", root=root)
    red = _verdict(root)
    assert len(red) == 1, red
    assert red[0].startswith("sabotage:"), red[0]
    assert read_at in red[0], f"the refusal must name the sha its certificate was read at: {red[0]}"
    assert head in red[0], f"the refusal must name HEAD: {red[0]}"
    assert "walls-refresh" in red[0], "a refusal a lane cannot clear is a wall, not a gate"


def test_the_refusal_says_how_many_inputs_moved_and_names_the_first(tmp_path, monkeypatch) -> None:
    """A refusal that says only "the files have moved" cannot tell one re-read from four.

    These stamps carry 6 to 119 inputs, so the reader's question is always "how much": the wall,
    the number of inputs that moved out of the number watched, and the first few paths, because a
    `STALE` a reader cannot size is a `STALE` a reader scrolls past.
    """
    root = _repo(tmp_path, monkeypatch)
    (root / "second.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "a second input for the same wall")
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        (tip_audit.Wall("sabotage", "guards that bit", ("wall_dep.py", "second.py"), ""),),
    )
    assert tip_audit.record(root) == 0

    (root / "second.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "one of the wall's two inputs moved")

    red = _verdict(root)
    assert len(red) == 1, red
    assert "1 of 2 input(s) have changed since" in red[0], red[0]
    assert "second.py" in red[0], f"and which one: {red[0]}"
    assert "wall_dep.py" not in red[0], f"but not the one that did not move: {red[0]}"


def test_the_same_tree_again_is_green_after_a_re_read(tmp_path, monkeypatch) -> None:
    """The neighbour on the same tree: `--record` at the moved tree clears it, and only there."""
    root = _repo(tmp_path, monkeypatch)
    assert tip_audit.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    assert _verdict(root), "precondition: the moved tree refuses"
    assert tip_audit.record(root) == 0
    assert _verdict(root) == []


def test_a_re_read_never_signs_for_a_wall_nobody_read(tmp_path, monkeypatch) -> None:
    """`--record` upgrades only the walls whose inputs moved; the rest keep their own sha.

    Otherwise one lane re-reading `parity` would stamp the other three at its own `HEAD`, which
    is the exact claim this lane exists to forbid -- a certificate nobody took.
    """
    root = _repo(tmp_path, monkeypatch)
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        (
            tip_audit.Wall("sabotage", "guards that bit", ("wall_dep.py",), ""),
            tip_audit.Wall("parity", "make targets", ("other.py",), ""),
        ),
    )
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "the other wall's subject")
    assert tip_audit.record(root) == 0
    before = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]

    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "parity's inputs moved, sabotage's did not")
    assert tip_audit.record(root) == 0
    after = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]
    assert after["sabotage"] == before["sabotage"], after
    assert after["parity"]["sha"] != before["parity"]["sha"], after


def test_a_forged_stamp_still_reds(tmp_path, monkeypatch) -> None:
    """Editing the stamp to a sha that *is* `HEAD` buys nothing: the input set never moved."""
    root = _repo(tmp_path, monkeypatch)
    assert tip_audit.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    head = tip_audit.git("rev-parse", "--short", "HEAD", root=root)
    (root / "tip_stamps.json").write_text(
        json.dumps({"wall": {"sabotage": {"sha": head, "inputs": "0" * 16}}}), encoding="utf-8"
    )
    assert _verdict(root), "a stamp that names HEAD but not this tree's inputs is still a lie"


def test_a_revert_to_the_same_bytes_is_green(tmp_path, monkeypatch) -> None:
    """A content certificate, not a history one: a revert puts the input set back, so it holds."""
    root = _repo(tmp_path, monkeypatch)
    assert tip_audit.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    (root / "wall_dep.py").write_text("X = 1\n", encoding="utf-8")
    _commit(root, "reverted")
    assert _verdict(root) == []


def test_recording_on_a_dirty_tree_is_a_refusal(tmp_path, monkeypatch) -> None:
    """A stamp names a commit; a checkout mid-edit is not one, so it cannot mint a certificate."""
    root = _repo(tmp_path, monkeypatch)
    (root / "wall_dep.py").write_text("X = 3\n", encoding="utf-8")
    assert tip_audit.record(root) == 2
    assert not (root / "tip_stamps.json").exists()


@pytest.mark.parametrize("wall", ["sabotage", "knob-proofs", "scenarios", "parity"])
def test_every_wall_is_stamped_with_a_sha(wall: str) -> None:
    """One line per wall, `wall · number · sha`: the review's metrology point, checked as data."""
    stamped = {name: (number, sha, state) for name, number, sha, state in tip_audit.walls()}
    assert wall in stamped, sorted(stamped)
    number, sha, state = stamped[wall]
    assert number and sha and state in {tip_audit.OK, "STALE"}


def test_the_real_tree_carries_no_stale_certificate() -> None:
    """The guarantee this lane lands, at the tip it lands on: no wall is quoted from elsewhere.

    This is the test that reds when a lane moves a wall's inputs and does not re-read it, on the
    real tree -- the merge step runs the same comparison (`--require-tip`), so a green here and a
    green there cannot disagree about what `STALE` means.
    """
    audit = tip_audit.Audit()
    audit.walls = tip_audit.walls()
    tip_audit.certs(audit)
    assert not audit.failures, [one.why for one in audit.failures]


def test_the_real_tree_has_no_stale_anchor() -> None:
    """The repair this lane made, proved on the real catalogue: every anchor still occurs.

    This is the assertion that would have failed at the tip last night, naming both dead rows.
    """
    audit = tip_audit.Audit()
    tip_audit.anchors(audit)
    assert not audit.failures, [one.why for one in audit.failures]


# --- the remedy: one command re-reads the walls that are stale, and signs for nothing else ----
def _wall(root: Path, name: str, *, code: int = 0, sleep: float = 0.0) -> str:
    """A wall command the test owns: it writes `ran.log`, sleeps, and exits with `code`.

    The script lives *beside* the temp repo, never in it: an untracked file would make the tree
    dirty, and a dirty tree is the refusal `record` already owns -- the cost case would then pass
    for the wrong reason.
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


def test_the_refresh_re_reads_the_stale_wall_and_records_it(tmp_path, monkeypatch) -> None:
    """The remedy, end to end: an input moves, one command re-reads the wall and certifies it.

    This is the defect the lane exists for. Before it a lane had to remember `make sabotage`,
    then `make tip-audit ARGS=--record`, for each of four walls; the refusal printed one of the
    four. A lane under pressure types the `--record` alone and the stamp then certifies a reading
    nobody took.
    """
    root = _repo(tmp_path, monkeypatch)
    assert tip_audit.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor, and no re-read of the wall")
    assert _verdict(root), "precondition: the moved tree refuses"

    monkeypatch.setattr(tip_audit, "READ", {"sabotage": _wall(root, "sabotage")})
    assert tip_audit.refresh(root) == 0
    assert (root.parent / "ran.log").exists(), "the refresh must actually run the wall's command"
    assert _verdict(root) == [], "a wall that ran and was recorded must clear its own refusal"


def test_a_failed_read_signs_nothing_and_names_the_wall(tmp_path, monkeypatch, capsys) -> None:
    """Item 3, the promise that cannot be broken by accident: a read that failed is not a reading.

    The certificate is compared byte for byte, so a refresh that failed *and* wrote a stamp -- the
    one shape worse than no check at all -- cannot pass this.
    """
    root = _repo(tmp_path, monkeypatch)
    assert tip_audit.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")

    monkeypatch.setattr(tip_audit, "READ", {"sabotage": _wall(root, "sabotage", code=3)})
    assert tip_audit.refresh(root) == 2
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
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        (
            tip_audit.Wall("sabotage", "guards that bit", ("wall_dep.py",), ""),
            tip_audit.Wall("parity", "make targets", ("other.py",), ""),
        ),
    )
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "the other wall's subject")
    assert tip_audit.record(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "both subjects moved")
    parity_before = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"][
        "parity"
    ]

    monkeypatch.setattr(
        tip_audit,
        "READ",
        {"sabotage": _wall(root, "sabotage"), "parity": _wall(root, "parity", code=4)},
    )
    assert tip_audit.refresh(root) == 2
    after = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]
    assert after["parity"] == parity_before, "the wall that failed keeps its own certificate"
    assert after["sabotage"]["inputs"] != parity_before["inputs"], after
    assert [name for name, _n, _s, _st in tip_audit.walls(root) if _st != tip_audit.OK] == [
        "parity"
    ], after


def test_a_current_wall_is_not_re_run(tmp_path, monkeypatch) -> None:
    """A wall whose inputs did not move is not re-read -- proved by the cost, not the message.

    Measured, because "it did not run" is exactly the claim a printout can fake: the command
    sleeps 1.5 s, the refresh is required to return in under half of that, and the marker file
    the command writes must not exist.
    """
    root = _repo(tmp_path, monkeypatch)
    assert tip_audit.record(root) == 0
    _commit(root, "the certificate, as a lane commits it")
    monkeypatch.setattr(tip_audit, "READ", {"sabotage": _wall(root, "sabotage", sleep=1.5)})
    started = time.monotonic()
    assert tip_audit.refresh(root) == 0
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
    assert tip_audit.record(root) == 0
    stamps_path = root / "tip_stamps.json"
    stamped = json.loads(stamps_path.read_text(encoding="utf-8"))
    stamped["wall"]["sabotage"]["seconds"] = 42.5
    stamps_path.write_text(json.dumps(stamped, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _commit(root, "a cost was measured on this wall")
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")

    monkeypatch.setattr(tip_audit, "READ", {"sabotage": _wall(root, "sabotage", sleep=0.2)})
    assert tip_audit.refresh(root) == 0
    out = capsys.readouterr().out
    assert "42.5" in out, f"the banner must say what the last read cost: {out}"
    assert "total" in out, f"the banner must say what the whole refresh costs: {out}"
    after = json.loads(stamps_path.read_text(encoding="utf-8"))["wall"]["sabotage"]
    assert after["seconds"] != 42.5, (
        f"the run replaces the estimate with its own measurement: {after}"
    )
