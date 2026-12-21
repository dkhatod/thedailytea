"""The parameter proofs bite: an inert parameter is red, and a registry row with no proof is a
refusal.

`make parameter-proofs` is green on today's tree, and green is exactly the state this file has to
distrust. VALIDATION §I3 asks for a proof that a number *moves*; the way that proof rots is a
fixture that stops responding — the page reads a cached value, the register is not consulted, the
parameter is wired to nothing — and then the proof prints a before and an after that are equal in a
sentence nobody re-reads. So each test here replaces one proof's *input reader* with a frozen
answer: the parameter turns and nothing follows it. A red is the proof working.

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

import parameter_inputs  # noqa: E402  # pyrefly: ignore[missing-import]
import parameter_inputs_pages as pages  # noqa: E402  # pyrefly: ignore[missing-import]
import parameter_proofs  # noqa: E402  # pyrefly: ignore[missing-import]
from parameter_inputs import ProofFailed  # noqa: E402  # pyrefly: ignore[missing-import]


def _registry_counts_today() -> tuple[int, str]:
    """The reader's answer *before* the parameter turns, derived from the registry it counts.

    Typed here it was a second owner of the registry's size, and it went stale the night a 13th row
    landed: the frozen parameter answered for twelve, the page printed thirteen, the number moved on
    its
    own, and `test_a_frozen_parameter_is_red` failed -- while the wall it belongs to read green in
    the
    owner's report. Deriving it is the only version of this fixture that cannot disagree with the
    registry, which is what `make tip-audit` asks of every number with two readers.
    """
    count = len(parameter_proofs.load_registry())
    return count, f"parameter proofs: {count} number(s)"


#: One entry per proof that reads its fixture through a helper: the attribute, and the answer a
#: frozen parameter would give (the value the fixture has *before* the input changes).
#: `(proof, reader attribute, the answer a frozen parameter gives)`. Three elements: the annotation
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
    # The owns proof is one of the gate proofs (`parameter_inputs.PROOFS`, not `pages.PROOFS`) and
    # its
    # reader `_owns_census` lives in that module; the frozen answer is today's census. Any fixed
    # answer reds the proof, so this row bites even after the tree's count moves.
    ("an_owner_moves_the_owns_page", "_owns_census", (18, {"constant": 1})),
)


@pytest.mark.parametrize(("proof", "reader", "frozen"), FROZEN)
def test_a_frozen_parameter_is_red(monkeypatch, proof: str, reader: str, frozen: object) -> None:
    """Change the input, freeze the reader: the number cannot move, so the proof must fail.

    This is the red half of red-then-green on the same fixture the green run uses. A reader pinned
    to one answer is the exact shape of the defect a parameter proof exists to catch (a page reading
    a
    constant, a cache, a hand-typed number), so a proof that stayed green here proves nothing.
    """
    function = parameter_proofs.PROOFS[proof]
    # The reader is patched on the module that resolves it: the gate proofs look up their reader
    # in `parameter_inputs`, the page proofs in `parameter_inputs_pages`.
    owner = pages if hasattr(pages, reader) else parameter_inputs
    monkeypatch.setattr(owner, reader, lambda *args, **kwargs: frozen)
    with pytest.raises(ProofFailed) as failed:
        function()
    assert str(failed.value), "a red proof must name the number it expected"


def test_the_green_run_is_the_same_fixture(monkeypatch) -> None:
    """The proof the frozen test just reddened is green again once the reader is restored.

    `monkeypatch` unwinds this test, so the same function reads its real fixture: the pair is the
    evidence that the red came from the frozen parameter and not from a broken fixture.
    """
    line = pages.a_phantom_citation_moves_the_doc_census()
    assert "findings 0 → 1" in line, line


def test_the_pre_fix_counter_counts_a_result_type_as_a_spawn(tmp_path: Path) -> None:
    """The defect the spawn-pins proof restores: a result built in-process is one more site.

    Red on 15 Dec, and not for a wrong number: the counter re-implemented the spawn counter's body
    and unpacked its private `_bound_to_subprocess` as a pair while that helper had grown a third
    set — for the very exclusion this proof is about. `ValueError: too many values to unpack`, so
    `make parameter-proofs` exited 1 and the spawn pin proved nothing at all. Both spellings,
    because
    the result class is the one exception and is bound by name as often as reached through the
    module.
    """
    module = parameter_inputs._load(parameter_inputs.SPAWN_PINS)
    result = tmp_path / "result.py"
    result.write_text(
        "import subprocess\nsubprocess.CompletedProcess(['ls'], 0)\n", encoding="utf-8"
    )
    assert module.raw_spawns(result) == 0, "the honest counter is the baseline this mutates"
    assert parameter_inputs._pre_fix_counter(module)(result) == 1
    named = tmp_path / "named.py"
    named.write_text(
        "from subprocess import CompletedProcess\nCompletedProcess(['ls'], 0)\n", encoding="utf-8"
    )
    assert parameter_inputs._pre_fix_counter(module)(named) == 1
    # A real spawn is still one site in the mutant: the defect adds sites, it does not replace them.
    spawn = tmp_path / "spawn.py"
    spawn.write_text("import subprocess\nsubprocess.run(['true'])\n", encoding="utf-8")
    assert parameter_inputs._pre_fix_counter(module)(spawn) == 1


def test_a_registered_number_with_no_proof_refuses(tmp_path: Path) -> None:
    """A row carrying an `unproved` reason prints `no proof` and the census exits 2, never 0.

    That exit is the design (VALIDATION §I3): a missing proof is a refusal, not debt, so a tree
    cannot go green by leaving one row honest and silent. The manifest is a copy, so this test
    measures the refusal without pretending the real registry has an unproved row today.
    """
    manifest = tmp_path / "parameter_proofs.toml"
    manifest.write_text(
        Path(parameter_proofs.MANIFEST).read_text(encoding="utf-8")
        + '\n[[instrument]]\nname = "unproved"\nentry = "scripts/parameter_inputs.py"\n'
        'command = "make nothing"\nnumber = "a number nobody moved"\n'
        'proves = "nothing yet"\nunproved = "no cheap input changes this number on a temp tree"\n',
        encoding="utf-8",
    )
    rows = parameter_proofs.load_registry(manifest)
    verdicts = tuple(parameter_proofs.verdict(row) for row in rows if row.name == "unproved")
    assert [one.state for one in verdicts] == [parameter_proofs.NO_PROOF]
    assert parameter_proofs.exit_code(verdicts, census=True) == 2
    rendered = parameter_proofs.render(verdicts)
    assert "NOT MEASURED" in rendered and "unproved" in rendered


def test_every_row_of_the_real_registry_carries_a_proof() -> None:
    """The census on this tree: every registered number has a proof, and none is red.

    The numbers are not asserted here (they move with the fixtures); what is asserted is the state
    `make parameter-proofs` must report, so a row added without a proof reds this test before it
    reaches
    the page a lane reads.
    """
    rows = parameter_proofs.load_registry()
    unproved = [row.name for row in rows if row.unproved]
    assert not unproved, f"registered with no proof: {unproved}"
    missing = [row.proof for row in rows if row.proof not in parameter_proofs.PROOFS]
    assert not missing, f"a row names a proof no module defines: {missing}"
    assert not [
        row
        for row in parameter_proofs.derived_numbers()
        if row.command not in {r.command for r in rows}
    ]


def _witness_root(tmp_path: Path, *, drop: str = "", extra: str = "") -> Path:
    """A temp tree holding the shipped witness artefacts and a registry, minus a row or plus one.
    Only the artefacts the witness table reads are copied: this is a copy of the tree's claims, not
    a fixture that answers for them, so a witness that stopped holding here is one that stopped
    holding in the tree.
    """
    for where in sorted({one[2] for one in parameter_proofs.WITNESSES}):
        target = tmp_path / where
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((parameter_proofs.ROOT / where).read_bytes())
    text = Path(parameter_proofs.MANIFEST).read_text(encoding="utf-8")
    if drop:
        blocks = text.split("[[instrument]]")
        keep = [one for one in blocks[1:] if f'name = "{drop}"' not in one]
        assert len(keep) == len(blocks) - 2, f"{drop} is not a row of the registry"
        text = blocks[0] + "".join("[[instrument]]" + one for one in keep)
    (tmp_path / "harness").mkdir(parents=True, exist_ok=True)
    (tmp_path / "harness" / "parameter_proofs.toml").write_text(text + extra, encoding="utf-8")
    return tmp_path


def _new_row(name: str) -> str:
    """One registry row nobody outside the registry declares, as the text a lane would add."""
    return (
        f'\n[[instrument]]\nname = "{name}"\nentry = "scripts/parameter_inputs.py"\n'
        f'command = "make {name}"\nnumber = "one number, no second owner"\n'
        'proves = "nothing yet: no witness outside this file names it"\n'
        'unproved = "no cheap input moves this number on a temp tree yet"\n'
    )


def test_the_wall_owns_a_witness_for_every_registered_number() -> None:
    """The finding: a lane that runs only `make parameter-proofs` got silence on a deletion.
    The page derived its denominator from `harness/selftest.toml`'s six `expect = "row"`
    instruments, so deleting any of the other rows left this wall green -- `make tip-audit` named
    it and the wall the lane actually types did not. One table, owned here, read by both.
    """
    registered = {row.name for row in parameter_proofs.load_registry()}
    witnessed = {one[0] for one in parameter_proofs.WITNESSES}
    assert witnessed == registered, (
        f"registered and unwitnessed: {sorted(registered - witnessed)}; "
        f"witnessed and unregistered: {sorted(witnessed - registered)}"
    )


@pytest.mark.parametrize("name", [row.name for row in parameter_proofs.load_registry()])
def test_deleting_any_registry_row_is_named_by_this_wall(name: str, tmp_path) -> None:
    """A deletion reds in `make parameter-proofs` *by name*, not only in the audit beside it.
    The row is deleted in a temp copy -- the shipped tree is never touched -- and the census the
    page prints must name that number and exit non-zero, because its witness outside the registry
    still declares it. Seven of these (every number whose witness is not a `row` instrument) stayed
    green here before this table moved down.
    """
    gaps = dict(parameter_proofs.witness_gaps(_witness_root(tmp_path, drop=name)))
    assert set(gaps) == {name}, gaps
    assert "registers no row for it" in gaps[name], gaps[name]
    verdicts = (parameter_proofs.census_verdict(name, gaps[name]),)
    assert parameter_proofs.exit_code(verdicts, census=True) == 2
    assert name in parameter_proofs.render(verdicts)


def test_a_new_registration_without_a_witness_reds_naming_it(tmp_path) -> None:
    """The tax on every future number: a row lands registered and unwitnessed, and the manager
    paid it by hand at merge time three nights running. It must red where the row is added.
    """
    root = _witness_root(tmp_path, extra=_new_row("brand-new"))
    rows = parameter_proofs.load_registry(root / "harness" / "parameter_proofs.toml")
    gaps = dict(parameter_proofs.witness_gaps(root))
    assert set(gaps) == {"brand-new"}, gaps
    assert "no witness outside" in gaps["brand-new"], gaps["brand-new"]
    added = next(row for row in rows if row.name == "brand-new")
    one = parameter_proofs.row_verdict(added, gaps)
    assert one.state == parameter_proofs.RED, one.line
    assert parameter_proofs.exit_code((one,), census=False) == 1
    assert "brand-new" in parameter_proofs.render((one,))


def test_the_page_states_what_it_still_cannot_see() -> None:
    """The residual, where a reader meets it: a number nobody declares stays undeclared.
    Without this line the page reads as a complete census, and the honest gap becomes a silent one.
    """
    row = parameter_proofs.Row(
        name="one", entry="scripts/one.py", command="make one", number="a number", proves="it"
    )
    rendered = parameter_proofs.render(
        (parameter_proofs.Verdict(row, parameter_proofs.NO_PROOF, "nobody moved it"),)
    )
    assert "neither WITNESSES" in rendered, rendered
    assert "undeclared" in rendered, rendered
