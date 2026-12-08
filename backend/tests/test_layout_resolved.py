"""What a block in a layout prints at, and what a person asked for (ADR-0076; Q56, Q63, Q70).

The settings surface names a block's look, width and height without computing
them: `composition.block_defaults` and `looks.resolve_look` are the one author,
and `resolved` is that rule's answer, sent beside the layout and never written
back. Four failures this file exists for:

- **two authors** — a payload that states a look the composer does not print;
- **a claim wider than the evidence** — stating a look when only the day's items
  can decide it, which the settings response has not seen;
- **a choice reported as an outcome** — a payload whose `resolved` repeats what
  the reader picked although a role prints something else (Q70 #2);
- **the default frozen into a paper** — a save that stores the answer, so every
  paper inherits this week's arithmetic.

The first three are checked on the block a read returns; the last on the bytes a
save wrote, the round trip, and the refusal that makes persistence impossible.
`test_block_defaults.py` holds `block_defaults` to the composer; these tests hold
the payload to the composer's own rule.
"""

from __future__ import annotations

import copy
import json
from typing import get_args

import pytest

from app.composition.arrange import BlockSpec
from app.composition.block_defaults import block_defaults
from app.composition.heights import AUTOMATIC_HEIGHT
from app.composition.looks import Because, resolve_look
from app.composition.measure import PANEL_MEDIA
from app.composition.widths import AUTOMATIC, WIDEST
from app.services.layout_resolved import chosen_of, pinned_kind, resolved_for, with_resolved
from app.services.layouts import InvalidLayoutError, validate_layout

# --- One block, in the shape a layout writes it -----------------------------


def _section(*blocks: dict, **rest: object) -> dict:
    return {"key": "front", "title": "Front Page", "pages": 1, **rest, "blocks": list(blocks)}


def _layout(section: dict) -> dict:
    return {"schema": 3, "name": "Front page", "sections": [section]}


def _payload(*blocks: dict, **rest: object) -> dict:
    """The answer the payload carries for a one-block layout's first block."""
    return with_resolved(_layout(_section(*blocks, **rest)))["sections"][0]["blocks"][0]


# --- What the block's own definition decides -------------------------------


@pytest.mark.parametrize(
    ("style", "look"),
    [
        ("lead", "story"),
        ("story", "story"),
        ("brief", "brief"),
        ("rail", "brief"),
        ("panel", "tile"),
    ],
)
def test_a_block_with_a_role_states_the_look_the_role_prints(style: str, look: str) -> None:
    """The role decides, so the payload says the look instead of "Automatic"."""
    assert _payload({"key": "a", "style": style})["resolved"] == {
        "look": look,
        "width": AUTOMATIC,
        "height": AUTOMATIC_HEIGHT,
        "decided_by": {"kind": "block", "code": "style", "params": {"style": style}},
        "because": None,
        "adjusted_from": None,
    }


@pytest.mark.parametrize(
    ("block", "style", "kinds", "media"),
    [
        ({"key": "a", "style": "lead"}, "lead", [], None),
        ({"key": "a", "style": "rail"}, "rail", [], None),
        ({"key": "a", "style": "panel"}, "panel", [], None),
        ({"key": "a", "selection": {"tags": ["podcast"]}}, None, ["podcast"], None),
        ({"key": "a", "selection": {"tags": ["event"]}}, None, ["event"], None),
        ({"key": "a", "selection": {"media": "video"}}, None, [], "video"),
    ],
)
def test_the_value_is_the_default_the_composer_states(
    block: dict, style: str | None, kinds: list[str], media: str | None
) -> None:
    """One author: the payload's look is `block_defaults`' look, not a second table."""
    answer = _payload(block)["resolved"]
    assert answer is not None
    assert answer["look"] == block_defaults(style=style, item_types=kinds, media=media).look
    assert (answer["width"], answer["height"]) == (AUTOMATIC, AUTOMATIC_HEIGHT)


@pytest.mark.parametrize(
    ("style", "look"),
    [("lead", "tile"), ("rail", "tile"), ("rail", "story"), ("brief", "tile"), (None, "tile")],
)
def test_a_chosen_look_is_the_composers_own_answer_to_it(style: str | None, look: str) -> None:
    """One author, by construction (Q71): the payload is `looks.resolve_look`.

    The expectation is computed by asking the composer, never written by hand: a
    test that restates the rule is a second copy of it, and the copy is what
    drifts. Three cases it covers: a lead overrules a tile into a story; a rail
    narrows a tile to a list; a rail keeps a chosen story, because a rail's rule
    forbids a tile grid and does not force a brief.
    """
    answer = _payload({"key": "a", "style": style, "look": look})["resolved"]
    printed = resolve_look(WIDEST, [], look=look, style=style)
    assert answer["look"] == printed.look
    assert answer["adjusted_from"] == printed.adjusted_from
    # `because` is the composer's own word for an adjustment, and `null` when it
    # made none: the absence of one is not itself a reason (Q74).
    assert answer["because"] == printed.because
    # And the person named the look, so that is who decided it (Q75).
    assert answer["decided_by"] == {"kind": "block", "code": "look", "params": {}}


def test_a_lead_overrules_a_chosen_tile_and_the_payload_states_both() -> None:
    """Q70 #2: the choice and the page travel as two facts, and both are true.

    The override carries the composer's own fields rather than a code invented
    for the payload (Q71): `because: "role"` and `adjusted_from: "tile"` say it,
    and the surface does the phrasing.
    """
    block = _payload({"key": "a", "style": "lead", "look": "tile"})
    assert block["chosen"] == {"look": "tile", "width": None, "height": None}
    printed = resolve_look(WIDEST, [], look="tile", style="lead")
    assert block["resolved"] == {
        "look": printed.look,
        "width": AUTOMATIC,
        "height": AUTOMATIC_HEIGHT,
        "decided_by": {"kind": "block", "code": "look", "params": {}},
        "because": printed.because,
        "adjusted_from": printed.adjusted_from,
    }
    # The facts differ, which is the whole reason both are shipped.
    assert block["resolved"]["look"] != block["chosen"]["look"]
    assert (block["resolved"]["look"], block["resolved"]["because"]) == ("story", "role")
    assert block["resolved"]["adjusted_from"] == "tile"


def test_a_chosen_look_the_composer_kept_states_no_adjustment() -> None:
    """A brief names no role rule, so `chosen` and `resolved` agree and say why."""
    block = _payload({"key": "a", "style": "brief", "look": "row"})
    assert block["chosen"] == {"look": "row", "width": None, "height": None}
    assert block["resolved"] == {
        "look": "row",
        "width": AUTOMATIC,
        "height": AUTOMATIC_HEIGHT,
        "decided_by": {"kind": "block", "code": "look", "params": {}},
        "because": None,
        "adjusted_from": None,
    }


def test_an_explicit_width_and_height_are_echoed_and_are_not_a_look_reason() -> None:
    """The reader's geometry is their own; `because` speaks for the look alone."""
    block = {"key": "a", "style": "lead", "width": "full", "height": "half"}
    assert _payload(block)["resolved"] == {
        "look": "story",
        "width": "full",
        "height": "half",
        "decided_by": {"kind": "block", "code": "style", "params": {"style": "lead"}},
        "because": None,
        "adjusted_from": None,
    }


def test_automatic_is_silence_and_not_a_choice() -> None:
    """`auto` is the stored spelling of "the composer decides", not a chosen look."""
    block = _payload({"key": "a", "style": "lead", "look": "auto", "width": "auto"})
    assert block["resolved"]["decided_by"] == {
        "kind": "block",
        "code": "style",
        "params": {"style": "lead"},
    }
    assert block["chosen"] == {"look": None, "width": None, "height": None}


def test_a_silent_block_chose_nothing() -> None:
    """`chosen` names only what a person set; every key is `null` here."""
    assert _payload({"key": "a", "style": "lead"})["chosen"] == {
        "look": None,
        "width": None,
        "height": None,
    }


def test_chosen_carries_the_geometry_a_person_wrote_and_the_paper_prints_it() -> None:
    """A width and a height a role does not touch are the same in both facts."""
    block = _payload({"key": "a", "style": "lead", "width": "full", "height": "half"})
    assert block["chosen"] == {"look": None, "width": "full", "height": "half"}
    assert block["resolved"] == {
        "look": "story",
        "width": "full",
        "height": "half",
        "decided_by": {"kind": "block", "code": "style", "params": {"style": "lead"}},
        "because": None,
        "adjusted_from": None,
    }


def test_a_block_that_cannot_print_still_states_what_was_chosen() -> None:
    """The bound settles the outcome; it does not rewrite the reader's choice."""
    block = _payload({"key": "a", "style": "lead", "look": "tile", "max": 0})
    assert block["chosen"] == {"look": "tile", "width": None, "height": None}
    assert block["resolved"]["decided_by"] == {
        "kind": "paper",
        "code": "nothing-to-print",
        "params": {},
    }
    assert block["resolved"]["look"] is None


def test_chosen_of_reads_the_block_the_composer_reads() -> None:
    """`chosen_of` is the second fact on its own, for a caller that wants it alone."""
    spec = BlockSpec(key="a", style="lead", look="tile", width="full", height="auto")
    assert chosen_of(spec).as_dict() == {"look": "tile", "width": "full", "height": None}


def test_a_value_the_catalogue_does_not_know_is_read_as_absent() -> None:
    """A hand-edited layout composes with a stale value ignored; so does the answer."""
    by_style = _payload({"key": "a", "look": "hologram", "style": "brief"})["resolved"]
    assert by_style["decided_by"] == {
        "kind": "block",
        "code": "style",
        "params": {"style": "brief"},
    }
    unseen = _payload({"key": "a", "look": "hologram"})["resolved"]
    assert unseen["decided_by"]["code"] == "depends-on-items"


def test_a_selection_that_pins_one_kind_states_that_kinds_look() -> None:
    """A conditional answer, and `decided_by` names it: it holds if the block prints."""
    assert _payload({"key": "a", "selection": {"tags": ["podcast"]}})["resolved"] == {
        "look": block_defaults(item_types=["podcast"]).look,
        "width": AUTOMATIC,
        "height": AUTOMATIC_HEIGHT,
        "decided_by": {
            "kind": "block",
            "code": "selection-pins",
            "params": {"kind": "podcast"},
        },
        "because": None,
        "adjusted_from": None,
    }


def test_a_media_panel_pins_the_look_the_media_buys() -> None:
    """A panel's media is a pin of its own, and the composer reads it first."""
    assert set(PANEL_MEDIA) == {"video", "audio"}
    answer = _payload({"key": "a", "selection": {"media": "video"}})["resolved"]
    assert answer["look"] == block_defaults(media="video").look
    assert answer["decided_by"] == {
        "kind": "block",
        "code": "selection-pins",
        "params": {"kind": "video"},
    }
    # `text` is a legal selection media and not a panel: nothing is pinned.
    assert _payload({"key": "a", "selection": {"media": "text"}})["resolved"] == {
        "look": None,
        "width": None,
        "height": None,
        "decided_by": {"kind": "paper", "code": "depends-on-items", "params": {}},
        "because": None,
        "adjusted_from": None,
    }


def test_a_block_inherits_the_selection_of_the_section_it_names_none_for() -> None:
    """`arrange.blocks_of` reads a silent block's selector from its section."""
    answer = _payload({"key": "a"}, feed={"tags": ["podcast"]})["resolved"]
    assert answer["decided_by"]["params"] == {"kind": "podcast"}


# --- What it declines to predict ------------------------------------------
#
# A decline is a `decided_by` whose `kind` is `paper` (Q75): the words are the
# payload's vocabulary, written as literals here because the surface reads them,
# so a constant renamed in the module is a change to the contract.


@pytest.mark.parametrize(
    "block",
    [
        {"key": "a"},
        {"key": "a", "selection": {"aliases": ["demo"]}},
        {"key": "a", "selection": {"tags": ["tech", "news"]}},
        {"key": "a", "selection": {"tags": ["video", "podcast"]}},
        {"key": "a", "selection": {"tags": ["photo", "video"]}},
        # Q70 #1: a kind word beside any other tag is an alternative, not a pin:
        # `feed.selects` admits a video *and* every article from a tech source.
        {"key": "a", "selection": {"tags": ["video", "tech"]}},
        # A group is a conjunction, but the brief declines a group that mixes a
        # kind word with a tag: when in doubt, decline.
        {"key": "a", "selection": {"groups": [["video", "tech"]]}},
        # Two groups are two alternatives, so they admit two kinds.
        {"key": "a", "selection": {"groups": [["video"], ["audio"]]}},
        # A tag that pins a kind beside a group that pins nothing admits more.
        {"key": "a", "selection": {"tags": ["video"], "groups": [["tech"]]}},
        # The legacy facet is not a selector at all (`composition.feed` ignores it),
        # so a `types`-only selection admits every item of every source.
        {"key": "a", "selection": {"types": ["video"]}},
    ],
)
def test_a_block_its_items_decide_states_no_geometry_and_names_the_reason(
    block: dict,
) -> None:
    """The response has not seen the day's material, so it does not guess a look.

    A selection that names several kinds, or none, leaves the look to the items the
    composer placed — and an empty selection takes the whole pool, which is not the
    same as "prints nothing". The payload is still an object, so it carries the
    rule that declined (`harness-local/answers.md` Q65).
    """
    assert _payload(block)["resolved"] == {
        "look": None,
        "width": None,
        "height": None,
        "decided_by": {"kind": "paper", "code": "depends-on-items", "params": {}},
        "because": None,
        "adjusted_from": None,
    }


def test_a_block_with_no_items_to_print_states_the_bound_and_the_reason() -> None:
    """`max: 0` is the one bound that settles it: nothing can print.

    A write cannot reach this today (`validate_layout` refuses a `max` below 1), so
    the payload is held to the reason a *stored* layout can still ask for.
    """
    assert _payload({"key": "a", "style": "lead", "max": 0})["resolved"] == {
        "look": None,
        "width": None,
        "height": None,
        "decided_by": {"kind": "paper", "code": "nothing-to-print", "params": {}},
        "because": None,
        "adjusted_from": None,
    }


def test_a_block_that_cannot_print_does_not_name_its_roles_look() -> None:
    """A look the block never prints is not a fact about the page, so the bound wins."""
    answer = _payload({"key": "a", "style": "panel", "max": 0})["resolved"]
    assert answer["decided_by"]["code"] == "nothing-to-print"
    assert answer["look"] is None


def test_the_answer_is_always_an_object_so_a_reader_is_always_told_why() -> None:
    """Every reason the payload may state, on a block it states it for (Q65, Q74)."""
    stated = [
        _payload({"key": "a", "style": "lead"})["resolved"],
        _payload({"key": "a", "style": "lead", "look": "tile"})["resolved"],
        _payload({"key": "a", "style": "brief", "look": "row"})["resolved"],
        _payload({"key": "a", "selection": {"tags": ["podcast"]}})["resolved"],
        _payload({"key": "a"})["resolved"],
        _payload({"key": "a", "max": 0})["resolved"],
    ]
    assert [(one["decided_by"]["kind"], one["decided_by"]["code"]) for one in stated] == [
        ("block", "style"),
        ("block", "look"),
        ("block", "look"),
        ("block", "selection-pins"),
        ("paper", "depends-on-items"),
        ("paper", "nothing-to-print"),
    ]
    for answer in stated:
        assert set(answer) == {"look", "width", "height", "decided_by", "because", "adjusted_from"}
        assert set(answer["decided_by"]) == {"kind", "code", "params"}
        # A look is named exactly when the paper's items are not the decider.
        declined = answer["decided_by"]["kind"] == "paper"
        for name in ("look", "width", "height"):
            assert (answer[name] is None) == declined
        # `because` is the composer's own word for an adjustment, and never the
        # absence of one: an adjustment is the only reason it is there (Q74).
        assert answer["because"] is None or answer["because"] in get_args(Because)
        assert (answer["adjusted_from"] is None) == (answer["because"] is None)
    # And it survives the wire as the same object, `null`s included.
    assert json.loads(json.dumps(stated[-1])) == {
        "look": None,
        "width": None,
        "height": None,
        "decided_by": {"kind": "paper", "code": "nothing-to-print", "params": {}},
        "because": None,
        "adjusted_from": None,
    }


# --- The kind a selector pins ---------------------------------------------


@pytest.mark.parametrize(
    ("selection", "kind"),
    [
        # Every tag is the same kind word, so every admitted item has that kind.
        ({"tags": ["podcast"]}, "podcast"),
        ({"tags": ["Video"]}, "video"),
        # A single group whose one term is a kind word is a conjunction of one.
        ({"groups": [["audio"]]}, "audio"),
        # Both branches pin the same kind, so the union still has one.
        ({"tags": ["video"], "groups": [["video"]]}, "video"),
    ],
)
def test_a_selector_that_constrains_every_item_to_one_kind_pins_it(
    selection: dict, kind: str
) -> None:
    assert pinned_kind(selection) == kind
    assert _payload({"key": "a", "selection": selection})["resolved"]["decided_by"] == {
        "kind": "block",
        "code": "selection-pins",
        "params": {"kind": kind},
    }


@pytest.mark.parametrize(
    "selection",
    [
        # No source and no term: every linked source is in.
        {},
        # An alias admits a source's items whatever their kind.
        {"aliases": ["demo"]},
        # A channel is a tag, not a kind: it admits items of any kind.
        {"tags": ["tech"]},
        # Alternatives of different kinds.
        {"tags": ["video", "podcast"]},
        # A kind word beside anything else is one alternative among several, so
        # `feed.selects` admits the other alternative's items too (Q70 #1).
        {"tags": ["video", "tech"]},
        {"tags": ["photo", "news"]},
        # Two groups are two alternatives.
        {"groups": [["video"], ["audio"]]},
        {"groups": [["video"], ["tech"]]},
        # A group that mixes a kind word with a tag: the brief declines it.
        {"groups": [["video", "tech"]]},
        # A pinned tag beside a group that pins nothing admits more than one kind.
        {"tags": ["video"], "groups": [["tech"]]},
        # The legacy `types` facet is not a selector (`composition.feed` ignores
        # it), so this admits every item of every source.
        {"types": ["video"]},
    ],
)
def test_a_selector_that_could_admit_another_kind_pins_nothing(selection: dict) -> None:
    """When in doubt, decline: a wrong pin claims the settings know the day."""
    assert pinned_kind(selection) is None


def test_the_pinned_kind_states_that_kinds_own_default_look() -> None:
    """The pin is still a conditional, and the look is `block_defaults`' answer."""
    answer = _payload({"key": "a", "selection": {"tags": ["event"]}})["resolved"]
    assert answer["look"] == block_defaults(item_types=["event"]).look
    assert answer["decided_by"]["params"] == {"kind": "event"}


def test_the_projection_reads_one_block_and_says_when_it_cannot() -> None:
    """`resolved_for` is the whole rule on one block; the layout form is a map."""
    answer = resolved_for(BlockSpec(key="lead", style="lead"), None)
    assert answer.look == "story"
    assert answer.as_dict()["decided_by"] == {
        "kind": "block",
        "code": "style",
        "params": {"style": "lead"},
    }
    # It says *why* it cannot, rather than returning nothing (Q65).
    assert resolved_for(BlockSpec(key="main"), None).as_dict() == {
        "look": None,
        "width": None,
        "height": None,
        "decided_by": {"kind": "paper", "code": "depends-on-items", "params": {}},
        "because": None,
        "adjusted_from": None,
    }
    # The pinned kind is the caller's evidence, passed in rather than read again.
    pinned = resolved_for(BlockSpec(key="a", selection={"tags": ["podcast"]}), "podcast")
    assert pinned.decided_by["params"] == {"kind": "podcast"}


# --- The layout the surface reads -----------------------------------------


def test_the_projection_copies_and_never_mutates_the_layout_it_is_given() -> None:
    """The stored layout is the caller's; the answer travels beside it, not in it."""
    stored = _layout(_section({"key": "lead", "style": "lead"}))
    before = copy.deepcopy(stored)
    shaped = with_resolved(stored)
    assert stored == before
    assert "resolved" not in stored["sections"][0]["blocks"][0]
    assert "chosen" not in stored["sections"][0]["blocks"][0]
    assert shaped["sections"][0]["blocks"][0]["resolved"]["look"] == "story"


def test_a_stored_layout_that_carries_resolved_is_refused_on_save() -> None:
    """The one mechanism that keeps the answer out of the store, for every client."""
    layout = _layout(_section({"key": "lead", "style": "lead"}))
    layout["sections"][0]["blocks"][0]["resolved"] = {"look": "story"}
    with pytest.raises(InvalidLayoutError) as raised:
        validate_layout(layout)
    assert raised.value.errors == [
        {"field": "sections[0].blocks[0].resolved", "code": "unknown_key"}
    ]


def test_a_stored_layout_that_carries_chosen_is_refused_on_save() -> None:
    """`chosen` is an answer too, so no client can freeze it into a paper (Q70).

    `BLOCK_KEYS` refuses it already; this test says why the refusal matters, so a
    later widening of the block schema cannot let it through unnoticed.
    """
    layout = _layout(_section({"key": "lead", "style": "lead"}))
    layout["sections"][0]["blocks"][0]["chosen"] = {"look": "tile", "width": None, "height": None}
    with pytest.raises(InvalidLayoutError) as raised:
        validate_layout(layout)
    assert raised.value.errors == [{"field": "sections[0].blocks[0].chosen", "code": "unknown_key"}]


# --- The material, when the caller has seen it (TASK-DK0234) ----------------


def test_the_answer_states_unmet_when_it_is_given_the_material() -> None:
    """A surface must not promise a story for an item with no body.

    The settings read has not seen the day's items, so it passes no fields and
    states the choice it was given (Q74). Given the fields, the same rule answers
    with the look that prints, and `because` names what refused the choice.
    """
    spec = BlockSpec(key="watch", look="story", selection={"tags": ["video"]})
    answer = resolved_for(spec, "video", fields=frozenset({"title", "art"}))
    assert (answer.look, answer.because, answer.adjusted_from) == ("line", "unmet", "story")

    silent = resolved_for(spec, "video")
    assert (silent.look, silent.because, silent.adjusted_from) == ("story", None, None)
