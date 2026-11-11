"""What a block in a layout prints at, stated beside the layout (ADR-0076; Q56, Q63).

The settings surface names a block's look, width and height without computing
them: `composition.block_defaults` is the one author, and `resolved` is that
call's answer, sent beside the layout and never written back. Three failures this
file exists for:

- **two authors** — a payload that states a look the composer does not print;
- **a claim wider than the evidence** — stating a look when only the day's items
  can decide it, which the settings response has not seen;
- **the default frozen into a paper** — a save that stores `resolved`, so every
  paper inherits this week's arithmetic.

The first two are checked on the block a read returns; the third on the bytes a
save wrote, the round trip, and the refusal that makes persistence impossible.
`test_block_defaults.py` holds `block_defaults` to the composer; these tests hold
the payload to `block_defaults`.
"""

from __future__ import annotations

import copy
import json

import httpx
import pytest
from sqlalchemy import text

from app.composition.arrange import BlockSpec
from app.composition.block_defaults import block_defaults
from app.composition.heights import AUTOMATIC_HEIGHT
from app.composition.measure import PANEL_MEDIA
from app.composition.widths import AUTOMATIC
from app.core.papers import DEFAULT_LAYOUT
from app.db import Database
from app.services.layout_resolved import admitted_kinds, resolved_for, with_resolved
from app.services.layouts import InvalidLayoutError, validate_layout, without_legacy_feed_keys
from tests.feeds import sign_up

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
        "because": f"style:{style}",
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


def test_an_explicit_look_is_echoed_as_the_reader_wrote_it() -> None:
    """A choice is the reader's, so the payload repeats it and says it is one."""
    assert _payload({"key": "a", "style": "lead", "look": "row"})["resolved"] == {
        "look": "row",
        "width": AUTOMATIC,
        "height": AUTOMATIC_HEIGHT,
        "because": "explicit",
    }


def test_an_explicit_width_and_height_are_echoed_and_are_not_a_look_reason() -> None:
    """The reader's geometry is their own; `because` speaks for the look alone."""
    block = {"key": "a", "style": "lead", "width": "full", "height": "half"}
    assert _payload(block)["resolved"] == {
        "look": "story",
        "width": "full",
        "height": "half",
        "because": "style:lead",
    }


def test_automatic_is_silence_and_not_a_choice() -> None:
    """`auto` is the stored spelling of "the composer decides", not a chosen look."""
    assert _payload({"key": "a", "style": "lead", "look": "auto"})["resolved"]["because"] == (
        "style:lead"
    )


def test_a_value_the_catalogue_does_not_know_is_read_as_absent() -> None:
    """A hand-edited layout composes with a stale value ignored; so does the answer."""
    by_style = _payload({"key": "a", "look": "hologram", "style": "brief"})["resolved"]
    assert by_style["because"] == "style:brief"
    assert _payload({"key": "a", "look": "hologram"})["resolved"]["because"] == "depends-on-items"


def test_a_selection_that_pins_one_kind_states_that_kinds_look() -> None:
    """A conditional answer, and `because` says so: it holds if the block prints."""
    assert _payload({"key": "a", "selection": {"tags": ["podcast"]}})["resolved"] == {
        "look": block_defaults(item_types=["podcast"]).look,
        "width": AUTOMATIC,
        "height": AUTOMATIC_HEIGHT,
        "because": "selection-pins:podcast",
    }


def test_a_media_panel_pins_the_look_the_media_buys() -> None:
    """A panel's media is a pin of its own, and the composer reads it first."""
    assert set(PANEL_MEDIA) == {"video", "audio"}
    answer = _payload({"key": "a", "selection": {"media": "video"}})["resolved"]
    assert answer["look"] == block_defaults(media="video").look
    assert answer["because"] == "selection-pins:video"
    # `text` is a legal selection media and not a panel: nothing is pinned.
    assert _payload({"key": "a", "selection": {"media": "text"}})["resolved"] == {
        "look": None,
        "width": None,
        "height": None,
        "because": "depends-on-items",
    }


def test_a_block_inherits_the_selection_of_the_section_it_names_none_for() -> None:
    """`arrange.blocks_of` reads a silent block's selector from its section."""
    answer = _payload({"key": "a"}, feed={"tags": ["podcast"]})["resolved"]
    assert answer["because"] == "selection-pins:podcast"


# --- What it declines to predict ------------------------------------------
#
# The two `because` values a decline may state. They are written as literals here,
# because they are the payload's vocabulary: the surface reads the words, so a
# constant renamed in the module is a change to the contract.


@pytest.mark.parametrize(
    "block",
    [
        {"key": "a"},
        {"key": "a", "selection": {"aliases": ["demo"]}},
        {"key": "a", "selection": {"tags": ["tech", "news"]}},
        {"key": "a", "selection": {"tags": ["video", "podcast"]}},
        {"key": "a", "selection": {"tags": ["photo", "video"]}},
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
        "because": "depends-on-items",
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
        "because": "nothing-to-print",
    }


def test_a_block_that_cannot_print_does_not_name_its_roles_look() -> None:
    """A look the block never prints is not a fact about the page, so the bound wins."""
    answer = _payload({"key": "a", "style": "panel", "max": 0})["resolved"]
    assert answer["because"] == "nothing-to-print"
    assert answer["look"] is None


def test_the_answer_is_always_an_object_so_a_reader_is_always_told_why() -> None:
    """Every `because` the payload may state, on a block it states it for (Q65)."""
    stated = [
        _payload({"key": "a", "style": "lead"})["resolved"],
        _payload({"key": "a", "style": "lead", "look": "row"})["resolved"],
        _payload({"key": "a", "selection": {"tags": ["podcast"]}})["resolved"],
        _payload({"key": "a"})["resolved"],
        _payload({"key": "a", "max": 0})["resolved"],
    ]
    assert {one["because"] for one in stated} == {
        "style:lead",
        "explicit",
        "selection-pins:podcast",
        "depends-on-items",
        "nothing-to-print",
    }
    for answer in stated:
        assert set(answer) == {"look", "width", "height", "because"}
        # A missing field is an old payload; `null` is this one's answer.
        declined = answer["because"] in {"depends-on-items", "nothing-to-print"}
        for name in ("look", "width", "height"):
            assert (answer[name] is None) == declined
    # And it survives the wire as the same object, `null`s included.
    assert json.loads(json.dumps(stated[-1])) == {
        "look": None,
        "width": None,
        "height": None,
        "because": "nothing-to-print",
    }


# --- The kinds a selector admits ------------------------------------------


def test_the_kinds_are_the_kind_words_the_selection_names() -> None:
    assert admitted_kinds({"tags": ["podcast"]}) == ("podcast",)
    # A channel is not a kind: nothing is invented.
    assert admitted_kinds({"tags": ["tech", "news"]}) == ()
    assert admitted_kinds({}) == ()
    # Case is spelling, and a kind in an AND group is admitted too.
    assert admitted_kinds({"tags": ["Video"]}) == ("video",)
    assert admitted_kinds({"groups": [["audio"]]}) == ("audio",)


def test_the_order_carries_no_meaning_because_the_composer_reads_the_items() -> None:
    """`arrange.look_at` reads the kinds of the placed items, so nothing is "first"."""
    assert admitted_kinds({"tags": ["video", "podcast"]}) == ("podcast", "video")


def test_the_projection_reads_one_block_and_says_when_it_cannot() -> None:
    """`resolved_for` is the whole rule on one block; the layout form is a map."""
    answer = resolved_for(BlockSpec(key="lead", style="lead"), ())
    assert answer.look == "story"
    assert answer.as_dict()["look"] == "story"
    # It says *why* it cannot, rather than returning nothing (Q65).
    assert resolved_for(BlockSpec(key="main"), ()).as_dict() == {
        "look": None,
        "width": None,
        "height": None,
        "because": "depends-on-items",
    }


# --- The layout the surface reads -----------------------------------------


def test_the_projection_copies_and_never_mutates_the_layout_it_is_given() -> None:
    """The stored layout is the caller's; the answer travels beside it, not in it."""
    stored = _layout(_section({"key": "lead", "style": "lead"}))
    before = copy.deepcopy(stored)
    shaped = with_resolved(stored)
    assert stored == before
    assert "resolved" not in stored["sections"][0]["blocks"][0]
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


# --- The three paths that carry it ----------------------------------------


async def _paper(api: httpx.AsyncClient, users: list[str]) -> str:
    await sign_up(api, users)
    return (await api.get("/v1/profiles/default")).json()["id"]


def _authored() -> dict:
    """The preset, which is the shape the settings page saves."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"][1]["pages"] = 1
    return layout


async def _stored(database: Database, paper: str) -> dict:
    async with database.session_factory() as s:
        return (
            await s.execute(text("SELECT layout FROM profiles WHERE id = :p"), {"p": paper})
        ).scalar_one()


async def _stored_bytes(database: Database, paper: str) -> str:
    return json.dumps(await _stored(database, paper), sort_keys=True)


@pytest.mark.slow
async def test_a_read_states_what_every_block_in_the_paper_prints_at(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper = await _paper(api, users)
    layout = (await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"]
    blocks = [
        block for section in layout["sections"] for block in section.get("blocks", [])
    ]
    assert blocks, "the preset writes blocks, so the read has some to answer for"
    for block in blocks:
        assert block["resolved"]["because"] == f"style:{block['style']}"
        assert block["resolved"]["look"] == block_defaults(style=block["style"]).look


@pytest.mark.slow
async def test_a_save_stores_no_resolved_and_the_stored_bytes_are_unchanged(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    """The write path's output is exactly what it was before `resolved` existed.

    Compared against the save path's own normalisation, not a literal: what the
    editor stores is the layout minus the legacy keys, and the answer must not be
    in it.
    """
    paper = await _paper(api, users)
    authored = _authored()

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": authored})
    assert r.status_code == 200, r.text

    stored = await _stored(database, paper)
    assert stored == without_legacy_feed_keys(authored)
    assert "resolved" not in json.dumps(stored)


@pytest.mark.slow
async def test_a_round_trip_through_the_payload_writes_the_same_bytes(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    """save → read → save is byte-identical, so nothing extra is persisted.

    The read answers the layout plus `resolved`; echoing that answer back is what a
    client must not do, and `validate_layout` refuses it. A client that strips it
    (as `layout.ts`'s `composable` does) writes the paper it wrote first.
    """
    paper = await _paper(api, users)
    authored = _authored()
    first = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": authored})
    assert first.status_code == 200, first.text
    before = await _stored_bytes(database, paper)

    read = (await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"]
    assert any(block.get("resolved") for block in read["sections"][0]["blocks"])

    # Echoing the payload back verbatim is refused, which is why it cannot stick.
    echoed = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": read})
    assert echoed.status_code == 422, echoed.text
    assert {"field": "sections[0].blocks[0].resolved", "code": "unknown_key"} in echoed.json()[
        "errors"
    ]
    assert await _stored_bytes(database, paper) == before

    stripped = copy.deepcopy(read)
    for section in stripped["sections"]:
        for block in section.get("blocks", []):
            block.pop("resolved", None)
    second = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": stripped})
    assert second.status_code == 200, second.text
    assert await _stored_bytes(database, paper) == before
    assert second.json()["layout"]["sections"][0]["blocks"][0]["resolved"]["look"] == "story"


@pytest.mark.slow
async def test_the_save_response_carries_the_answer_so_no_reload_is_needed(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """The surface updates from the save, so the save must speak for the page."""
    paper = await _paper(api, users)
    authored = _authored()
    authored["sections"][0]["blocks"][0].update({"look": "row"})

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": authored})
    assert r.status_code == 200, r.text

    block = r.json()["layout"]["sections"][0]["blocks"][0]
    assert block["resolved"] == {
        "look": "row",
        "width": AUTOMATIC,
        "height": AUTOMATIC_HEIGHT,
        "because": "explicit",
    }


@pytest.mark.slow
async def test_the_save_response_speaks_for_a_block_whose_answer_declines(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """The response that closed the carrying window also answers a declined block.

    The surface used to keep an older answer alive across a save, because a
    written layout came back without one; that is why a block whose answer became
    `null` kept a look it no longer printed as. The carrying is gone and the
    surface copies this response instead, so the response has to speak for the
    blocks it *cannot* predict too — an object with a reason, never a missing key
    (`harness-local/answers.md` Q65).
    """
    paper = await _paper(api, users)
    authored = _authored()
    authored["sections"][0]["blocks"] = [
        {"key": "open", "max": 3, "selection": {"aliases": ["demo"]}},
    ]

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": authored})
    assert r.status_code == 200, r.text

    stated = r.json()["layout"]["sections"][0]["blocks"]
    assert stated[0]["resolved"] == {
        "look": None,
        "width": None,
        "height": None,
        "because": "depends-on-items",
    }


# `nothing-to-print` has no path through a write: `validate_layout` refuses a
# `max` below `BLOCK_MAX_MIN` (1), so the bound is only met by a layout stored
# before that rule. The payload is held to it above, which is where the surface
# reads it from.


@pytest.mark.slow
async def test_a_preset_block_carries_the_answer_so_a_new_block_is_not_silent(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """The surface adds a block by cloning a preset's, so the preset must answer.

    `SettingsSurface.addBlock` copies the preset's first block, and a copy of an
    answer is still the answer: the role and the media are the same ones.
    """
    paper = await _paper(api, users)

    for response in (
        await api.get(f"/v1/profiles/{paper}/layout"),
        await api.put(f"/v1/profiles/{paper}/layout", json={"layout": _authored()}),
    ):
        assert response.status_code == 200, response.text
        preset = response.json()["presets"]["front_page"]
        first = preset["sections"][0]["blocks"][0]
        assert first["resolved"]["because"] == f"style:{first['style']}"
        assert first["resolved"]["look"] == block_defaults(style=first["style"]).look
        # And the preset stays the preset: the answer is not written into the
        # constant every later reader is served from.
        assert "resolved" not in DEFAULT_LAYOUT["sections"][0]["blocks"][0]
