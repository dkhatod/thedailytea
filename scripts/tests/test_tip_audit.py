"""`make tip-audit` bites: each of the four checks reds on the defect the review found by hand.

The wall this file guards is the one that audits the other four, so its own failure mode is the
worst in the tree: an audit that prints `ok` while a certificate is stale is how four walls read
green in one report and reject in the next. Every test here replays one of the night's findings on
a temporary tree and asserts the check names it -- red first, on the same input the green run uses.
"""

from __future__ import annotations

import sys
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
    assert len(registered) == len(tip_audit.WITNESSES)


def _rows(root: Path):
    return tip_audit.knob_proofs.load_registry(root / "harness" / "knob_proofs.toml")


def _row_count(root: Path) -> int:
    return len(_rows(root))


def _root(tmp_path: Path, *, drop: str = "", registry: str = "") -> Path:
    """A temp tree holding the shipped witnesses, and the registry minus one row when asked.
    Only the artefacts the census reads are copied: this is a copy of the tree's claims, not a
    fixture that answers for them.
    """
    for where in sorted({one[2] for one in tip_audit.WITNESSES}):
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
    """A mode nobody audited must not print a green: the tool has one page and no flags."""
    assert tip_audit.main(["--only", "anchors"]) == 2


@pytest.mark.parametrize("wall", ["sabotage", "knob-proofs", "scenarios", "parity"])
def test_every_wall_is_stamped_with_a_sha(wall: str) -> None:
    """One line per wall, `wall · number · sha`: the review's metrology point, checked as data."""
    stamped = {name: (number, sha, state) for name, number, sha, state in tip_audit.walls()}
    assert wall in stamped, sorted(stamped)
    number, sha, state = stamped[wall]
    assert number and sha and state in {"ok", "HEAD", "STALE"}


def test_the_real_tree_has_no_stale_anchor() -> None:
    """The repair this lane made, proved on the real catalogue: every anchor still occurs.

    This is the assertion that would have failed at the tip last night, naming both dead rows.
    """
    audit = tip_audit.Audit()
    tip_audit.anchors(audit)
    assert not audit.failures, [one.why for one in audit.failures]
