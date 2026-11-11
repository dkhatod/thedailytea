"""The three paths that carry the answers: a read, a save, and a round trip (Q70).

`layout_resolved` is the rule; this file is where it reaches the store. A save
writes what a person chose and neither answer (`resolved`, `chosen`), a read
answers with both, and a client that echoes the payload back is refused — so
nothing extra can be persisted, and no client can freeze a default into a paper.
"""

from __future__ import annotations

import copy
import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import text

import app.services.layout_resolved as projection
from app.composition.arrange import BlockSpec
from app.composition.block_defaults import block_defaults
from app.composition.heights import AUTOMATIC_HEIGHT
from app.composition.widths import AUTOMATIC
from app.core.papers import DEFAULT_LAYOUT
from app.db import Database
from app.services.layouts import without_legacy_feed_keys
from tests.feeds import sign_up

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


def _without_answers(layout: dict) -> dict:
    """`layout` minus the two answers, which travel beside it and are no setting."""
    clean = copy.deepcopy(layout)
    for section in clean.get("sections", []):
        for block in section.get("blocks", []):
            block.pop("resolved", None)
            block.pop("chosen", None)
    return clean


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
        assert block["resolved"]["decided_by"] == {
            "kind": "block",
            "code": "style",
            "params": {"style": block["style"]},
        }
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
    assert "chosen" not in json.dumps(stored)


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
            # Both facts are answers, and neither is a setting (Q70).
            block.pop("resolved", None)
            block.pop("chosen", None)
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
    # The rail block is a brief, which has no role rule, so its look prints.
    authored["sections"][0]["blocks"][1].update({"look": "row"})

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": authored})
    assert r.status_code == 200, r.text

    block = r.json()["layout"]["sections"][0]["blocks"][1]
    assert block["resolved"] == {
        "look": "row",
        "width": AUTOMATIC,
        "height": AUTOMATIC_HEIGHT,
        "decided_by": {"kind": "block", "code": "look", "params": {}},
        "because": None,
        "adjusted_from": None,
    }
    assert block["chosen"] == {"look": "row", "width": None, "height": None}


@pytest.mark.slow
async def test_the_save_response_ships_both_facts_when_a_role_overrules_the_choice(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """A save of a tile on a lead answers with the choice and the page (Q70 #2).

    The surface reads the write response in place of a reload, so an answer that
    dropped `chosen` would make the reader's tile disappear from the panel.
    """
    paper = await _paper(api, users)
    authored = _authored()
    authored["sections"][0]["blocks"][0].update({"look": "tile"})

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": authored})
    assert r.status_code == 200, r.text

    block = r.json()["layout"]["sections"][0]["blocks"][0]
    assert block["chosen"] == {"look": "tile", "width": None, "height": None}
    assert (block["resolved"]["look"], block["resolved"]["because"]) == ("story", "role")
    assert block["resolved"]["adjusted_from"] == "tile"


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
        "decided_by": {"kind": "paper", "code": "depends-on-items", "params": {}},
        "because": None,
        "adjusted_from": None,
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
        # A preset is held to the same shape as the paper it is copied into.
        assert first["resolved"]["decided_by"]["code"] == "style"
        assert first["resolved"]["look"] == block_defaults(style=first["style"]).look
        # And the preset stays the preset: the answer is not written into the
        # constant every later reader is served from.
        assert "resolved" not in DEFAULT_LAYOUT["sections"][0]["blocks"][0]


@pytest.mark.slow
async def test_a_stored_paper_from_before_the_answers_comes_back_key_for_key(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    """A real legacy layout round-trips through the typed response (Q73).

    The fixture is the paper this app ships plus the two shapes a stored paper
    still carries from before: the retired `feed.types`, and a section that
    declares no `blocks`. Both are what a model can quietly rewrite — a dropped
    key rewrites the reader's paper on the next save, and an added `blocks: null`
    does the same — so the assertion is the whole dict, key for key.
    """
    paper = await _paper(api, users)
    legacy = copy.deepcopy(DEFAULT_LAYOUT)
    legacy["sections"][0]["feed"] = {"types": ["article"], "tags": ["news"]}
    assert "blocks" not in legacy["sections"][1]
    async with database.session_factory() as s:
        await s.execute(
            text("UPDATE profiles SET layout = CAST(:layout AS jsonb) WHERE id = :p"),
            {"layout": json.dumps(legacy), "p": paper},
        )
        await s.commit()

    read = (await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"]

    # No key dropped (`feed.types` survives the read), none added (`blocks` on the
    # section that declares none), and nothing coerced.
    assert _without_answers(read) == legacy
    assert "blocks" not in read["sections"][1]
    # The answers are there, beside the block that carries them.
    assert read["sections"][0]["blocks"][1]["resolved"]["decided_by"]["code"] == "style"


@pytest.mark.slow
async def test_a_projection_the_contract_cannot_state_never_reaches_the_store(
    api: httpx.AsyncClient, database: Database, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The response is built before the commit, so a failure cannot follow a save (Q74).

    The editor is told the save failed; a save that landed anyway is the worst
    shape a hand-authored paper can take. The forced failure is a projection that
    names a look outside the catalogue — exactly what the schema refuses and a
    `dict[str, Any]` allowed.
    """
    paper = await _paper(api, users)
    before = await _stored_bytes(database, paper)
    honest = projection.resolved_for

    def broken(spec: BlockSpec, pinned: str | None) -> SimpleNamespace:
        """The projection's own answer, with a look the catalogue does not print."""
        answer = dict(honest(spec, pinned).as_dict())
        answer["look"] = "hologram"
        return SimpleNamespace(as_dict=lambda: answer)

    monkeypatch.setattr(projection, "resolved_for", broken)
    with pytest.raises(ValidationError) as raised:
        await api.put(f"/v1/profiles/{paper}/layout", json={"layout": _authored()})

    assert "sections.0.blocks.0.resolved.look" in str(raised.value)
    # The store is byte-identical to before: the write was rolled back with the
    # session, so the reader's paper is the one they had.
    assert await _stored_bytes(database, paper) == before
