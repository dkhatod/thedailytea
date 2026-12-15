"""The knob proofs bite: an inert knob is red, and a registry row with no proof is a refusal.

`make knob-proofs` is green on today's tree, and green is exactly the state this file has to
distrust. VALIDATION §I3 asks for a proof that a number *moves*; the way that proof rots is a
fixture that stops responding — the page reads a cached value, the register is not consulted, the
knob is wired to nothing — and then the proof prints a before and an after that are equal in a
sentence nobody re-reads. So each test here replaces one proof's *input reader* with a frozen
answer: the knob turns and nothing follows it. A red is the proof working.

The other half is the page's own refusal: a number with no proof must print `no proof` and exit 2,
never a green, and the registry must not decide its own completeness — a `row` instrument in
`harness/selftest.toml` with no row here is derived and named.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import knob_inputs  # noqa: E402  # pyrefly: ignore[missing-import]
import knob_inputs_pages as pages  # noqa: E402  # pyrefly: ignore[missing-import]
import knob_proofs  # noqa: E402  # pyrefly: ignore[missing-import]
from knob_inputs import ProofFailed  # noqa: E402  # pyrefly: ignore[missing-import]


def _registry_counts_today() -> tuple[int, str]:
    """The reader's answer *before* the knob turns, derived from the registry it counts.

    Typed here it was a second owner of the registry's size, and it went stale the night a 13th row
    landed: the frozen knob answered for twelve, the page printed thirteen, the number moved on its
    own, and `test_a_frozen_knob_is_red` failed -- while the wall it belongs to read green in the
    owner's report. Deriving it is the only version of this fixture that cannot disagree with the
    registry, which is what `make tip-audit` asks of every number with two readers.
    """
    count = len(knob_proofs.load_registry())
    return count, f"knob proofs: {count} number(s)"


#: One entry per proof that reads its fixture through a helper: the attribute, and the answer a
#: frozen knob would give (the value the fixture has *before* the input changes).
#: `(proof, reader attribute, the answer a frozen knob gives)`. Three elements: the annotation
#: said two, and pyrefly only said so once the last element stopped being a literal tuple and
#: became a call -- a wrong type that widening had been hiding.
FROZEN: tuple[tuple[str, str, object], ...] = (
    ("a_phantom_citation_moves_the_doc_census", "_citation_census", (0, 0)),
    ("a_receipt_moves_the_capacity_price", "_capacity_numbers", (1, 1)),
    ("a_judged_row_moves_the_claim_score", "_claim_score", (0, "OVERALL 0 0% 0.0000")),
    ("a_register_row_moves_the_denominator", "_denominator_claims_row", ("", "? / ? — UNKNOWN")),
    (
        "a_table_row_moves_the_tier_census",
        "_tier_line",
        ("tier: repo 496 · harness 9 · host 3 · unclassified 0", 0),
    ),
    ("a_phantom_row_moves_the_proof_count", "_registry_counts", _registry_counts_today()),
    ("a_labelled_case_moves_the_scenario_count", "_scenario_numbers", (48, ())),
)


@pytest.mark.parametrize(("proof", "reader", "frozen"), FROZEN)
def test_a_frozen_knob_is_red(monkeypatch, proof: str, reader: str, frozen: object) -> None:
    """Change the input, freeze the reader: the number cannot move, so the proof must fail.

    This is the red half of red-then-green on the same fixture the green run uses. A reader pinned
    to one answer is the exact shape of the defect a knob proof exists to catch (a page reading a
    constant, a cache, a hand-typed number), so a proof that stayed green here proves nothing.
    """
    function = pages.PROOFS[proof]
    monkeypatch.setattr(pages, reader, lambda *args, **kwargs: frozen)
    with pytest.raises(ProofFailed) as failed:
        function()
    assert str(failed.value), "a red proof must name the number it expected"


def test_the_green_run_is_the_same_fixture(monkeypatch) -> None:
    """The proof the frozen test just reddened is green again once the reader is restored.

    `monkeypatch` unwinds this test, so the same function reads its real fixture: the pair is the
    evidence that the red came from the frozen knob and not from a broken fixture.
    """
    line = pages.a_phantom_citation_moves_the_doc_census()
    assert "findings 0 → 1" in line, line


def test_the_pre_fix_counter_counts_a_result_type_as_a_spawn(tmp_path: Path) -> None:
    """The defect the spawn-pins proof restores: a result built in-process is one more site.

    Red on 15 Dec, and not for a wrong number: the counter re-implemented the spawn counter's body
    and unpacked its private `_bound_to_subprocess` as a pair while that helper had grown a third
    set — for the very exclusion this proof is about. `ValueError: too many values to unpack`, so
    `make knob-proofs` exited 1 and the spawn pin proved nothing at all. Both spellings, because
    the result class is the one exception and is bound by name as often as reached through the
    module.
    """
    module = knob_inputs._load(knob_inputs.SPAWN_PINS)
    result = tmp_path / "result.py"
    result.write_text(
        "import subprocess\nsubprocess.CompletedProcess(['ls'], 0)\n", encoding="utf-8"
    )
    assert module.raw_spawns(result) == 0, "the honest counter is the baseline this mutates"
    assert knob_inputs._pre_fix_counter(module)(result) == 1
    named = tmp_path / "named.py"
    named.write_text(
        "from subprocess import CompletedProcess\nCompletedProcess(['ls'], 0)\n", encoding="utf-8"
    )
    assert knob_inputs._pre_fix_counter(module)(named) == 1
    # A real spawn is still one site in the mutant: the defect adds sites, it does not replace them.
    spawn = tmp_path / "spawn.py"
    spawn.write_text("import subprocess\nsubprocess.run(['true'])\n", encoding="utf-8")
    assert knob_inputs._pre_fix_counter(module)(spawn) == 1


def test_a_registered_number_with_no_proof_refuses(tmp_path: Path) -> None:
    """A row carrying an `unproved` reason prints `no proof` and the census exits 2, never 0.

    That exit is the design (VALIDATION §I3): a missing proof is a refusal, not debt, so a tree
    cannot go green by leaving one row honest and silent. The manifest is a copy, so this test
    measures the refusal without pretending the real registry has an unproved row today.
    """
    manifest = tmp_path / "knob_proofs.toml"
    manifest.write_text(
        Path(knob_proofs.MANIFEST).read_text(encoding="utf-8")
        + '\n[[instrument]]\nname = "unproved"\nentry = "scripts/knob_inputs.py"\n'
        'command = "make nothing"\nnumber = "a number nobody moved"\n'
        'proves = "nothing yet"\nunproved = "no cheap input changes this number on a temp tree"\n',
        encoding="utf-8",
    )
    rows = knob_proofs.load_registry(manifest)
    verdicts = tuple(knob_proofs.verdict(row) for row in rows if row.name == "unproved")
    assert [one.state for one in verdicts] == [knob_proofs.NO_PROOF]
    assert knob_proofs.exit_code(verdicts, census=True) == 2
    rendered = knob_proofs.render(verdicts)
    assert "NOT MEASURED" in rendered and "unproved" in rendered


def test_every_row_of_the_real_registry_carries_a_proof() -> None:
    """The census on this tree: every registered number has a proof, and none is red.

    The numbers are not asserted here (they move with the fixtures); what is asserted is the state
    `make knob-proofs` must report, so a row added without a proof reds this test before it reaches
    the page a lane reads.
    """
    rows = knob_proofs.load_registry()
    unproved = [row.name for row in rows if row.unproved]
    assert not unproved, f"registered with no proof: {unproved}"
    missing = [row.proof for row in rows if row.proof not in knob_proofs.PROOFS]
    assert not missing, f"a row names a proof no module defines: {missing}"
    assert not [
        row for row in knob_proofs.derived_numbers() if row.command not in {r.command for r in rows}
    ]
