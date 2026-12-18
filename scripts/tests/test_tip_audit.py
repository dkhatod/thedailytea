"""`make tip-audit` bites: each check reds on the defect the review found by hand.

The wall this file guards is the one that audits the other four, so its own failure mode is the
worst in the tree: an audit that prints `ok` while a certificate is stale is how four walls read
green in one report and reject in the next. Every test here replays one of the night's findings on
a temporary tree and asserts the check names it -- red first, on the same input the green run uses.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]

REGISTRY = tip_audit.ROOT / "harness" / "parameter_proofs.toml"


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


@pytest.mark.parametrize("name", [row.name for row in tip_audit.parameter_proofs.load_registry()])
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
    registered = [row.name for row in tip_audit.parameter_proofs.load_registry()]
    checked = {one.subject for one in audit.findings} - {"proof coverage"}
    assert checked == set(registered)
    assert len(registered) == len(tip_audit.parameter_proofs.WITNESSES)


def _rows(root: Path):
    return tip_audit.parameter_proofs.load_registry(root / "harness" / "parameter_proofs.toml")


def _row_count(root: Path) -> int:
    return len(_rows(root))


def _root(tmp_path: Path, *, drop: str = "", registry: str = "") -> Path:
    """A temp tree holding the shipped witnesses, and the registry minus one row when asked.
    Only the artefacts the census reads are copied: this is a copy of the tree's claims, not a
    fixture that answers for them.
    """
    for where in sorted({one[2] for one in tip_audit.parameter_proofs.WITNESSES}):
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
    (tmp_path / "harness" / "parameter_proofs.toml").write_text(text, encoding="utf-8")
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


def _reachable_tree(tmp_path: Path, *, pin: int) -> Path:
    """A tree with one live module and its pin: `harness/harness.toml` is the *real* one.

    `path_roots` is that file's fact and a copy here would be a second spelling of it, so the
    import that makes `harness/core/newbit.py` live resolves the way the shipped tree does.
    """
    (tmp_path / "harness" / "core").mkdir(parents=True)
    (tmp_path / "scripts" / "tests").mkdir(parents=True)
    (tmp_path / "harness" / "harness.toml").write_text(
        (REGISTRY.parent / "harness.toml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (tmp_path / "Makefile").write_text("", encoding="utf-8")
    (tmp_path / "harness" / "core" / "newbit.py").write_text("X = 1\n", encoding="utf-8")
    (tmp_path / "scripts" / "tests" / "test_newbit.py").write_text(
        "from harness.core import newbit\n", encoding="utf-8"
    )
    (tmp_path / "scripts" / "reachable_pins.json").write_text(
        json.dumps({"pinned": {"live": pin, "manual": 0, "one-shot": 0, "orphan": 0}}),
        encoding="utf-8",
    )
    return tmp_path


def test_a_live_module_born_without_its_pin_bump_reds_by_name(tmp_path) -> None:
    """16 Dec: `lane/kit-guard` added `harness/core/guard_env.py` live and left the pin at 279.

    Both lanes graded 45/45 because no check here read the reachability ratchet; this is that
    check, on a one-module tree whose only defect is a pin one short of what the owner counts.
    """
    root = _reachable_tree(tmp_path, pin=0)
    audit = tip_audit.Audit()
    tip_audit.reachability(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert audit.findings[0].check == "pin"
    assert "live grew to 1 against a pin of 0" in audit.findings[0].why


def test_the_same_tree_is_green_when_the_pin_matches(tmp_path) -> None:
    """The neighbour of the red above, same tree, only `pinned.live` differs."""
    root = _reachable_tree(tmp_path, pin=1)
    audit = tip_audit.Audit()
    tip_audit.reachability(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.OK], audit.findings


def test_the_default_page_carries_the_pin_verdict_out_of_main(monkeypatch, capsys) -> None:
    """The call in `main()`, not just the check function: deleting it must fail here.

    The two tests above call `tip_audit.reachability` themselves, so a `main` that never invokes
    it left every test green and printed `0 red` exit 0 over a pin-280 red tree (the reviewer
    demonstrated the deletion). This plants the owner's own sentence -- the ratchet read below its
    pin, in `reachable --check`'s words -- and demands it on the page `main([])` prints: the
    finding's check column, the subject, the why and the exit all come from the one call site.
    """
    monkeypatch.setattr(
        tip_audit.reachable,
        "check_lines",
        lambda verdicts, pins=None, live=(): [
            "live grew to 1 against a pin of 0: a module may not be born dead or manual"
        ],
    )
    code = tip_audit.main([])
    page = capsys.readouterr().out
    assert code == 1, f"a planted reachability red must not exit 0:\n{page}"
    assert "RED  pin" in page, f"the finding names the pin check:\n{page}"
    assert "reachable --check: live grew to 1 against a pin of 0" in page, (
        f"and carries the owner's sentence verbatim:\n{page}"
    )


def test_the_derived_check_count_sums_the_checks_and_moves_with_a_catalogue_row(
    tmp_path, monkeypatch
) -> None:
    """`checked_count` is the page's clean denominator: a new catalogue row moves it by one.

    Red first against the hand-recorded pin: the six checks are counted from the findings they
    record, so `anchors` turns a seventh catalogue row into a seventh finding without anyone
    editing the census writer. The five other checks are stubbed here; the census writer test
    drives the real ones through a scratch tree.
    """
    seen: list[str] = []

    def quiet(name: str):
        def run(audit, root=tip_audit.ROOT) -> None:
            seen.append(name)
            audit.ok(name, "stub")

        return run

    for name in ("census", "agree", "shared", "reachability", "suite_green"):
        monkeypatch.setattr(tip_audit, name, quiet(name))
    root = _tree(tmp_path)
    monkeypatch.setattr(tip_audit, "_catalogue", lambda: ([_row()], {}, ()))
    assert tip_audit.checked_count(root) == 6
    monkeypatch.setattr(tip_audit, "_catalogue", lambda: ([_row(), _row()], {}, ()))
    assert tip_audit.checked_count(root) == 7
    assert seen == ["census", "agree", "shared", "reachability", "suite_green"] * 2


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


# --- the default page: the staleness check is not a flag ------------------------------------
def _stale_walls(root=tip_audit.ROOT):
    """The wall table with one certificate older than this tree, and the rest current.

    Only the *freshness* is fabricated, because it is the input under test: the row is the real
    `sabotage` wall and the real sha its certificate was read at, so `certs` produces the refusal a
    lane actually reads, remedy line and all.
    """
    return [
        ("sabotage", "guards that bit", "e201aa01f", "STALE", "red"),
        ("parity", "make targets · instruments", "870136f90", tip_audit.OK, "green"),
    ]


def test_a_stale_certificate_reds_the_default_page(monkeypatch, capsys) -> None:
    """Red first: the test the default page did not have, on the tree that read all-clear.

    Until 16 Dec `main` called `certs` only under `--require-tip`, so one `STALE` wall beside a
    current one printed `0 red` and exited 0 -- the staleness was *computed* for the wall's own
    line and then dropped from the total, which is this file's defect class one level up: a
    reading that cannot see its subject reads as no reds. Against that code the exit is 0 and the
    first assertion fails; everything it checks was true of the stale tree and invisible.
    """
    monkeypatch.setattr(tip_audit, "walls", _stale_walls)
    monkeypatch.setattr(tip_audit, "suite_green", lambda audit, root=tip_audit.ROOT: None)
    code = tip_audit.main([])
    page = capsys.readouterr().out
    assert code == 1, f"a page carrying a stale certificate may not exit 0:\n{page}"
    first = page.splitlines()[0]
    assert "1 of 2 wall(s) STALE" in first, f"the stale count leads the page: {first}"
    assert "1 red" in first, f"and so does the red count: {first}"
    assert "staleness checked" in first, f"the page says what it did: {first}"
    assert "(STALE" in page, f"the stale wall's own line says so too:\n{page}"
    assert "walls-refresh" in page, "a refusal a lane cannot clear is a wall, not a gate"


def test_the_flag_and_the_default_are_one_gate(monkeypatch, capsys) -> None:
    """`--require-tip` keeps its meaning by the default now having it: prove the merge.

    Both argv print the same page and exit the same on this tree, whose four certificates are
    current (`test_the_real_tree_carries_no_stale_certificate`). The flag survives because CI, the
    Makefile and four docs name that argv -- a documented command that stops working is a wall
    wearing a gate's name -- not because it selects a different reading, and this assertion is
    what stops it drifting back into being the only gate.
    """
    # The suite receipt is a tree digest that moves on every edit until `make land-suite` rewrites
    # it; its own red/green pair is in `test_land_check.py`, and these wall assertions grade the
    # four certificates, so the receipt check is stubbed ok here.
    monkeypatch.setattr(tip_audit, "suite_green", lambda audit, root=tip_audit.ROOT: None)
    assert tip_audit.main([]) == 0
    default = capsys.readouterr().out
    assert tip_audit.main(["--require-tip"]) == 0
    strict = capsys.readouterr().out
    assert default == strict, "two argv, one gate: a page that differs is a check that differs"
    first = strict.splitlines()[0]
    assert "0 red" in first and "0 of 4 wall(s) STALE" in first, first
    assert "staleness checked" in first, first


def test_a_page_that_skipped_the_comparison_cannot_read_green(monkeypatch, capsys) -> None:
    """A mode that does not run `certs` must not vouch for the tree, whatever it printed.

    The exit code is the page's claim, so it is not `len(failures)` alone: a page whose staleness
    check never ran has compared nothing, and comparing nothing is not `0 red`. This closes the
    trap for the *next* mode somebody adds -- the first line says `NOT checked`, and the shell
    sees 1 without a single finding.
    """
    monkeypatch.setattr(tip_audit, "certs", lambda audit, root=tip_audit.ROOT: None)
    monkeypatch.setattr(tip_audit, "suite_green", lambda audit, root=tip_audit.ROOT: None)
    assert tip_audit.main([]) == 1, "a page that could not vouch must not exit 0"
    first = capsys.readouterr().out.splitlines()[0]
    assert "staleness NOT checked" in first, first
    assert "0 red" in first, f"and the counts alone must not read as the verdict: {first}"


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
        (tip_audit.Wall("sabotage", "guards that bit", ("wall_dep.py",), "", "make sabotage"),),
    )
    monkeypatch.setattr(tip_stamps, "STAMPS", root / "tip_stamps.json")
    return root


def _commit(root: Path, message: str) -> None:
    """Stage everything and commit: the temp tree's whole history is these calls."""
    for args in (("add", "-A"), ("commit", "-qm", message)):
        assert tip_audit.git(*args, root=root) is not None


def _sign(root: Path, **kw) -> int:
    """Record this tree as read *with a verdict*: what `refresh` writes after a wall reported.

    `tip_stamps.record` alone is a hand signature -- no `state`, graded `UNSIGNED` and red -- so a
    test whose baseline is "a certificate was taken here" has to say what the reading said.
    """
    kw.setdefault("states", {wall.name: "green" for wall in tip_audit.WALLS})
    return tip_stamps.record(root, **kw)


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
    assert _sign(root) == 0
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
        (
            tip_audit.Wall(
                "sabotage", "guards that bit", ("wall_dep.py", "second.py"), "", "make sabotage"
            ),
        ),
    )
    assert _sign(root) == 0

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
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    assert _verdict(root), "precondition: the moved tree refuses"
    assert _sign(root) == 0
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
            tip_audit.Wall("sabotage", "guards that bit", ("wall_dep.py",), "", "make sabotage"),
            tip_audit.Wall("parity", "make targets", ("other.py",), "", "pytest other"),
        ),
    )
    (root / "other.py").write_text("Y = 1\n", encoding="utf-8")
    _commit(root, "the other wall's subject")
    assert _sign(root) == 0
    before = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]

    (root / "other.py").write_text("Y = 2\n", encoding="utf-8")
    _commit(root, "parity's inputs moved, sabotage's did not")
    assert _sign(root) == 0
    after = json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]
    assert after["sabotage"] == before["sabotage"], after
    assert after["parity"]["sha"] != before["parity"]["sha"], after


def test_a_forged_stamp_still_reds(tmp_path, monkeypatch) -> None:
    """Editing the stamp to a sha that *is* `HEAD` buys nothing: the input set never moved."""
    root = _repo(tmp_path, monkeypatch)
    assert _sign(root) == 0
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
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor")
    (root / "wall_dep.py").write_text("X = 1\n", encoding="utf-8")
    _commit(root, "reverted")
    assert _verdict(root) == []


def test_recording_on_a_dirty_tree_is_a_refusal(tmp_path, monkeypatch) -> None:
    """A stamp names a commit; a checkout mid-edit is not one, so it cannot mint a certificate."""
    root = _repo(tmp_path, monkeypatch)
    (root / "wall_dep.py").write_text("X = 3\n", encoding="utf-8")
    assert _sign(root) == 2
    assert not (root / "tip_stamps.json").exists()


def test_a_hand_signed_wall_is_unsigned_and_says_so_on_the_line_a_reader_decides_on(
    monkeypatch, capsys
) -> None:
    """`--record` alone leaves no verdict, and no verdict is not `ok`: the page must not read clear.

    This is the other half of `--record`'s repair. The writing mode may still hand-sign a tree it
    did not read (it exits 2 and names `make walls-refresh`), and this is the surface that keeps
    the signature from being mistaken for a certificate: a wall whose inputs match and whose last
    reading has no verdict is `UNSIGNED` -- counted separately from `STALE`, red, exit 1 -- so
    no reader has to know which of the two absences it is looking at.
    """
    monkeypatch.setattr(
        tip_audit,
        "walls",
        lambda root=tip_audit.ROOT: [("sabotage", "guards that bit", "faf788cd3", "UNSIGNED", "")],
    )
    assert tip_audit.main([]) == 1, "current and unmeasured cannot vouch for the tree"
    page = capsys.readouterr().out
    first = page.splitlines()[0]
    assert "0 of 1 wall(s) STALE" in first, f"not stale, and the count says which absence: {first}"
    assert "1 hand-signed (no verdict)" in first, first
    assert "(UNSIGNED)" in page, f"and the wall's own line says it:\n{page}"
    assert "walls-refresh" in page, "a refusal a lane cannot clear is a wall, not a gate"


@pytest.mark.parametrize("wall", ["sabotage", "parameter-proofs", "scenarios", "parity"])
def test_every_wall_is_stamped_with_a_sha(wall: str) -> None:
    """One line per wall, `wall · number · sha`: the review's metrology point, checked as data."""
    stamped = {one[0]: one[1:] for one in tip_audit.walls()}
    assert wall in stamped, sorted(stamped)
    number, sha, state, read = stamped[wall]
    assert number and sha and state in {tip_audit.OK, "STALE", tip_audit.UNSIGNED}
    assert read in {"", "red", "green"}, f"a certificate's verdict is one of three: {read!r}"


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


def test_every_wall_names_a_remedy_any_lane_may_run() -> None:
    """The refusal prints a command, so every wall needs one -- and one no lane is forbidden.

    `make verify-fast` was parity's old reading and no lane may run it, so a Makefile edit left
    a certificate nobody could clear by rule. That is the defect the one-string temptation repeats:
    the fix is *not* to derive the input set from the widest reading, because parity's third test
    file drags its import closure (`backend/app/`, `pyproject.toml`) into a wall that certifies the
    Makefile, and every backend commit would re-stale it. Two facts on the row, and the one row
    that needs them to differ says why. **Known gap, named:** that third file is not in
    `parity.declared`, so a change to it keeps a green parity stamp; declaring it reddens
    `test_replacement_is_refused_on_measurement_not_on_taste`, and that file is at its size
    budget (218/218), so the fix wants that measurement split first.
    """
    for wall in tip_audit.WALLS:
        assert wall.remedy, f"{wall.name} has no remedy: the refusal would print nothing to run"
        assert "verify-fast" not in wall.remedy, (
            f"{wall.name}'s remedy is a command no lane may run: {wall.remedy}"
        )
    assert [wall.name for wall in tip_audit.WALLS if wall.remedy != wall.command] == ["parity"], (
        "only the row whose canonical command a lane may not run keeps two strings; a second one "
        "is a table nobody maintains"
    )


def test_a_hand_table_that_forgets_an_input_cannot_keep_a_green_stamp(
    tmp_path: Path, monkeypatch
) -> None:
    """The tip-inputs lane's whole purpose, end to end: forget an input on purpose, and the stamp
    must move. A wall whose declared table names only the script it runs while that script *counts*
    a budget file: read green at one tree, then the budget moves and the merge must refuse -- on
    the table alone this stays green, which is the bug. Lives here (not in test_tip_inputs.py,
    which is at its 218-line budget) because it judges a certificate, not a derivation.
    """
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "Makefile").write_text("wall:\n\tuv run python scripts/wall.py\n", encoding="utf-8")
    (root / "scripts" / "wall.py").write_text(
        "from pathlib import Path\n"
        "ROOT = Path(__file__).resolve().parents[1]\n"
        'BUDGETS = ROOT / "scripts" / "size_budgets.json"\n'
        "def count() -> int:\n"
        "    return len(BUDGETS.read_text().split())\n",
        encoding="utf-8",
    )
    (root / "scripts" / "size_budgets.json").write_text('{"a": 1}\n', encoding="utf-8")
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        tip_audit.git(*args, root=root)
    _commit(root, "the wall and the budget it counts")

    # The declared table forgets the budget on purpose: that is the defect, reproduced.
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        (tip_audit.Wall("wall", "a number", ("scripts/wall.py",), "make wall"),),
    )
    monkeypatch.setattr(tip_audit.tip_stamps, "STAMPS", tmp_path / "tip_stamps.json")
    assert tip_audit.tip_stamps.record(root) == 2  # a hand signature cannot sign a moved wall
    assert tip_audit.tip_stamps.record(root, states={"wall": "green"}) == 0
    assert _refusals(root) == [], "a certificate read at this tree must pass on this tree"

    (root / "scripts" / "size_budgets.json").write_text('{"a": 1, "b": 2}\n', encoding="utf-8")
    _commit(root, "a budget moved and the wall was not re-read")

    red = _refusals(root)
    assert len(red) == 1, red
    assert red[0].startswith("wall:"), red[0]
    assert "1 of 3 input(s)" in red[0], f"the refusal must quantify what moved: {red[0]}"
    assert "scripts/size_budgets.json" in red[0], f"and name it: {red[0]}"


def _refusals(root: Path) -> list[str]:
    """What the merge step says about `root`: the refusal lines only, `wall: why`."""
    audit = tip_audit.Audit()
    audit.walls = tip_audit.walls(root)
    tip_audit.certs(audit, root)
    return [f"{one.subject}: {one.why}" for one in audit.failures]
