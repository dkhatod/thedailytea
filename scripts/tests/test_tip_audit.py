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

import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]

#: A catalogue whose one row mutates a line, and the target that line lives in.
_ENTRY = """from sabotage import Entry

GATE = "make gate.sh"

ENTRIES = (
    Entry(
        name="a-guard",
        guard="gate.sh::test_it",
        target="guarded.py",
        find="KEEP = 'k'",
        replace="KEEP = 'changed'",
        gate="sh gate.sh",
        expect="guarded",
        note="one row, one anchor, one gate",
    ),
)
UNPROVABLE: dict[str, str] = {}
GUARD_GLOBS: tuple[str, ...] = ()
UNPROVED_IN_FILE: dict[str, int] = {}
"""


def _tree(tmp_path: Path, *, anchor: str = "KEEP = 'k'") -> Path:
    """A tree with one catalogue entry, its target, and the anchor the entry names."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "catalogue.py").write_text(_ENTRY, encoding="utf-8")
    (tmp_path / "guarded.py").write_text(f"VALUE = 1\n{anchor}\n", encoding="utf-8")
    return tmp_path


def test_a_moved_anchor_is_red_without_running_a_mutation(tmp_path, monkeypatch) -> None:
    """The review's first finding: a refactor moved the line and the row silently stopped biting.

    The anchor is the *only* thing checked, and this test proves that is enough -- the row is
    otherwise identical to the green case, so a stale line is the whole difference. A mutation run
    would report `INEFFECTIVE` too, forty seconds later; this reports it in a millisecond.
    """
    root = _tree(tmp_path, anchor="KEEP = 'the refactor moved this line'")
    monkeypatch.setattr(tip_audit, "_catalogue", lambda: _fake_catalogue(root))
    audit = tip_audit.Audit()
    tip_audit.anchors(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert "does not occur in guarded.py" in audit.findings[0].why


def test_the_same_row_is_green_while_the_anchor_is_there(tmp_path, monkeypatch) -> None:
    """The neighbour of the red above, on the same tree: the pair is what makes the red evidence."""
    root = _tree(tmp_path)
    monkeypatch.setattr(tip_audit, "_catalogue", lambda: _fake_catalogue(root))
    audit = tip_audit.Audit()
    tip_audit.anchors(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.OK], audit.findings


def _fake_catalogue(root: Path):
    """The temp tree's catalogue, loaded the way the tool loads the real one."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_audit_catalogue", root / "scripts" / "catalogue.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    module.__dict__["sabotage"] = sys.modules["sabotage"]
    spec.loader.exec_module(module)
    return list(module.ENTRIES), dict(module.UNPROVABLE), tuple(module.GUARD_GLOBS)


def test_an_instrument_with_a_number_and_no_proof_is_red(tmp_path, monkeypatch) -> None:
    """The review's `selftest/scenarios` finding: a `row` instrument landed after the registry.

    The denominator is the catalogue's own claim (`expect = "row"`), never the registry's row count,
    so this cannot be made green by deleting a registry row -- only by writing the proof.
    """
    manifesto = tmp_path / "selftest.toml"
    manifesto.write_text(
        '[[instrument]]\nname = "a-page"\nentry = "scripts/a.py"\ncommand = "make a"\n'
        'valid = { args = [], expect = "row" }\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(tip_audit.knob_proofs, "derived_numbers", lambda path=None: _derived())
    audit = tip_audit.Audit()
    tip_audit.census(audit)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert "make a" in audit.findings[0].why


def _derived():
    return (
        tip_audit.knob_proofs.Row(
            name="selftest/a-page",
            entry="scripts/a.py",
            command="make a",
            number="a row of numbers",
            proves="nothing yet",
            unproved="derived from harness/selftest.toml, which declares this instrument a row",
        ),
    )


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
