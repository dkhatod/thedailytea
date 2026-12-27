"""`make owns` names the file that owns a word, and the word that file calls it.

Four blind lanes each lost 6, 8, 20 and 25 minutes to the same tax — *"the vocabulary is split
across four files with no map … and none of them greps for 'enlarge'"* — so the tests come in two
kinds. The first builds a tree whose answer nobody could have written by hand and asserts the index
finds it there; that is what proves the map is **derived** and not a list. The second is the
acceptance test the brief names: the four words the lanes used must each name an owner *and* the
identifier, and `enlarge` must reach `contracts/picture_scale.py` through its `enlarged_*` fields
and through the prose bridge to the `upscaled` rule it states.

Two falsifiers keep it honest in the other direction: a word nothing owns must refuse (exit 2) and
name what the index does hold, and a word must not reach its neighbours by prefix (`air` is not
`aired_from`: on the first run that rule answered with 765 rows, every broadcast time in the tree).
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import owns  # noqa: E402  # pyrefly: ignore[missing-import]

ROOT = SCRIPTS.parent


def _tree(tmp_path: Path) -> Path:
    """The smallest tree that can own a word: one contract, one rule, one style row, one test."""
    contracts = tmp_path / "backend" / "app" / "curated" / "contracts"
    contracts.mkdir(parents=True)
    (contracts / "widget_scale.py").write_text(
        '''"""A widget's honest size: the factor a desk may stretch it by.

Design says a widget is never stretched past its stated factor.
"""

from typing import Literal

WidgetFit = Literal["cover", "whole"]


def stretch_of(drawn: int, native: int) -> float:
    """Drawn px over native px, by the mode the plan states."""
    return drawn / native
'''
    )
    (contracts / "widget_loupe.py").write_text(
        '''"""The loupe treatment: how far a widget may be magnified."""


class LoupeTolerance(CuratedModel):
    """How far a ground may be magnified."""

    loupe_factor: float

    loupe_share: float
'''
    )
    rules = tmp_path / "backend" / "app" / "curated" / "critic" / "rules"
    rules.mkdir(parents=True)
    (rules / "__init__.py").write_text(
        """from . import space

RULES = {"air": space.air}
"""
    )
    (rules / "space.py").write_text(
        '''def air(box: int) -> int:
    """The stretch a box keeps: a widget past its factor is refused."""
    return box
'''
    )
    flow = tmp_path / "backend" / "app" / "curated" / "flow"
    flow.mkdir(parents=True)
    (flow / "widget_width.py").write_text(
        '''def stretch(box: int) -> int:
    """The widest a widget may draw: this is where an over-stretched box is refused."""
    return box
'''
    )
    styles = tmp_path / "backend" / "app" / "curated" / "styles" / "magazine"
    styles.mkdir(parents=True)
    (styles / "widgets.json").write_text(
        """{
  "widget_treatments": [
    {"code": "widget.loupe", "why": "the subject fills the box"}
  ]
}
"""
    )
    tests = tmp_path / "backend" / "tests"
    tests.mkdir(parents=True)
    (tests / "test_stretch.py").write_text(
        '''def test_a_stretched_widget_states_its_factor() -> None:
    """A widget past its stated factor is refused by the critic."""
    assert True
'''
    )
    return tmp_path


def test_a_derived_index_finds_what_nobody_wrote_by_hand(tmp_path: Path) -> None:
    """Every kind of ownership, from one synthetic tree: contract, check, rule, constant, test."""
    tree = _tree(tmp_path)
    found = owns.matched(owns.index(tree), "stretch")
    kinds = {row.kind for row in found}
    assert {"contract", "check", "rule", "test"} <= kinds, f"missing a kind: {kinds}"
    assert any(row.name == "stretch_of" and row.path.endswith("widget_scale.py") for row in found)
    assert any(row.name == "space.air" for row in found), "the registry row was not resolved"
    assert any(row.name == "stretch" and row.path.endswith("widget_width.py") for row in found), (
        "the refusal function outside contracts/ is a rule row: it is where the word is applied"
    )


def test_the_style_row_owns_the_rate_and_the_test_is_the_witness(tmp_path: Path) -> None:
    """A style row is a constant the desk sets, and its identifier is the key path or `code`."""
    tree = _tree(tmp_path)
    found = owns.matched(owns.index(tree), "loupe")
    style = [row for row in found if row.path.endswith("widgets.json")]
    assert [row.kind for row in style] == ["constant"], found
    assert style[0].name == "widget.loupe"


def test_a_word_the_tree_spells_differently_is_bridged_by_its_own_line(tmp_path: Path) -> None:
    """The bridge: `stretch` and `loupe` share no word, so a prose line is the only claim there is.

    This is the case the lane paid six minutes for, in miniature — a tree that never writes the
    reader's word in the module that owns the rule.
    """
    tree = _tree(tmp_path)
    (tree / "backend" / "app" / "core").mkdir(parents=True)
    (tree / "backend" / "app" / "core" / "stretcher.py").write_text(
        '''"""Stretching a widget for print, bounded."""


def should_stretch(drawn: int) -> bool:
    """A widget that already fills the box is not stretched (a louped plate is a worse plate)."""
    return drawn > 0
'''
    )
    rows = owns.index(tree)
    found = owns.bridges(tree, rows, "stretch")
    words_found = {each.word for each in found}
    assert words_found, "no bridge word: the reader's word would refuse rather than point"
    assert words_found & {"louped", "loupe"}, words_found
    owners = owns._vocabulary(rows, "louped")
    assert any(row.name == "LoupeTolerance" or row.name == "loupe_factor" for row in owners), owners


# --- the acceptance test: the four words the lanes used ---------------------------------------


def _pinned(term: str) -> list[owns.Owner]:
    return owns.matched(owns.index(ROOT), term)


def test_every_word_the_four_lanes_used_names_an_owner_and_its_identifier() -> None:
    """`enlarge`, `air`, `refs`, `caption` — the words from the briefs, one command each."""
    for term in ("enlarge", "air", "refs", "caption"):
        found = _pinned(term)
        assert found, f"`make owns TERM={term}` would refuse: the index lost a word a lane used"
        assert all(row.name and row.line and row.path for row in found), found[:1]
        assert any(row.kind in ("contract", "check") for row in found), (
            f"{term} names no contract and no check, only prose and witnesses: "
            f"{[(row.kind, row.name) for row in found[:5]]}"
        )


def test_enlarge_reaches_the_contract_and_the_upscaled_bridge() -> None:
    """The lane's six minutes: `enlarge` reaches `contracts/picture_scale.py` two ways.
    The file once held no form of the word, so the bridge through `upscaled` (learned from
    `core/upscale.py`'s `should_enlarge` docstring) was the only instrument. It now declares
    `enlarged_*` contract fields and still states its rule as `upscaled`, so both paths reach it.
    """
    script = SCRIPTS / "owns.py"
    assert script.exists()
    rows = owns.index(ROOT)
    found = owns.matched(rows, "enlarge")
    bridges = owns.bridges(ROOT, rows, "enlarge")
    bridged = [(each, owns._vocabulary(rows, each.word)) for each in bridges]
    reached = {row.path for row in found}
    for _bridge, owners_of_bridge in bridged:
        reached |= {row.path for row in owners_of_bridge}
    wanted = "backend/app/curated/contracts/picture_scale.py"
    assert wanted in reached, (
        f"`make owns TERM=enlarge` never reaches {wanted}; it prints "
        f"{sorted(reached)[:8]} and the bridge words {[each.word for each, _ in bridged]}"
    )
    direct = [row for row in found if row.path == wanted and row.kind == "contract"]
    assert direct, f"the premise changed: {wanted} declares no `enlarge` contract field"
    bridge_targets = {row.path for _bridge, owners in bridged for row in owners}
    upscaled = any(each.word == "upscaled" for each in bridges)
    assert wanted in bridge_targets and upscaled, bridged


def test_the_registry_row_that_names_the_word_is_a_check() -> None:
    """Two rule ids the lanes asked about: `air` and `refs` are the critic's own words."""
    for rule_id in ("air", "refs"):
        checks = [row for row in _pinned(rule_id) if row.kind == "check"]
        assert any(row.name.endswith(f".{rule_id}") for row in checks), checks


# --- the refusals: never a green empty table ---------------------------------------------------


def test_a_word_nothing_owns_refuses_and_names_what_the_index_holds(capsys) -> None:
    """Exit 2, and a set of near words: a refusal that names nothing is an empty table."""
    code = owns.main(["zzzzq"], root=ROOT)
    said = capsys.readouterr().out
    assert code == 2, said
    assert "no module owns 'zzzzq'" in said
    assert "nearest words it does hold" in said and "none" not in said.split("nearest words")[-1]


def test_an_empty_word_refuses_before_it_measures_anything(capsys) -> None:
    """No word is not a word: usage on stderr, exit 2, and no table."""
    code = owns.main([], root=ROOT)
    said = capsys.readouterr()
    assert code == 2
    assert "name the word" in said.err
    assert said.out == ""


def test_a_word_does_not_reach_its_neighbours_by_prefix() -> None:
    """`air` is not `aired_from`: the falsifier for the rule the first run got wrong.

    The first version matched any declared word *starting* with the term, and answered `make owns
    air` with 765 rows — every broadcast time, every `refuse`, every `reference`. A prefix is not a
    family, and this asserts the two are told apart on the tree's own words.
    """
    found = owns.matched(owns.index(ROOT), "air")
    names = {row.name for row in found}
    assert "aired_from" not in names, "a 4-letter prefix rule is back: air reached aired_from"
    assert any(row.name == "air" for row in found), names
