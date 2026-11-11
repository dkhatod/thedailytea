"""`GET`/`PUT /v1/profiles/{id}/layout` (ADR-0038; TASK-DK0098).

The editor's one save path: user-scoped (another user's paper is 404, never
403), validated (every fault as `{field, code}`, never the value), and stored
where the next edition's composer reads it.

**Written before the implementation.** Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import copy
import json

import httpx
import pytest
from sqlalchemy import text

from app.core.papers import DEFAULT_LAYOUT
from app.db import Database
from tests.feeds import sign_up

pytestmark = pytest.mark.slow


async def _paper(api: httpx.AsyncClient, users: list[str]) -> str:
    await sign_up(api, users)
    return (await api.get("/v1/profiles/default")).json()["id"]


def _authored() -> dict:
    """The preset plus a third section, the shape the editor writes."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    # Appending a section makes the old last one non-last, so it needs a fixed
    # budget. The editor does this for the reader (see the test below).
    layout["sections"][1]["pages"] = 1
    layout["sections"].append(
        {
            "key": "wire",
            "title": "The Wire",
            "pages": "dynamic",
            "feed": {"tags": ["news"]},
            "window": "24h",
            "rank": "newest_first",
            "cap": 20,
            "empty": "The wire is quiet.",
        }
    )
    return layout


def _written(layout: dict) -> dict:
    """The layout a save stored, out of the layout a response answered with.

    A read and a save both answer with what each block prints at and what a person
    chose (`resolved`, `chosen`, ADR-0076; Q70), which are beside the layout rather
    than part of it: the store holds only what a person chose, so a test that
    speaks about the stored paper drops both answers first.
    """
    clean = copy.deepcopy(layout)
    for section in clean.get("sections", []):
        for block in section.get("blocks", []):
            block.pop("resolved", None)
            block.pop("chosen", None)
    return clean


async def test_a_new_paper_starts_from_the_front_page_preset(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper = await _paper(api, users)
    r = await api.get(f"/v1/profiles/{paper}/layout")
    assert r.status_code == 200, r.text
    layout = r.json()["layout"]
    assert layout["name"] == "Front page"
    assert [s["key"] for s in layout["sections"]] == ["front", "latest"]
    # The editor adds a section from a preset, so the preset travels with it.
    assert [s["key"] for s in r.json()["presets"]["front_page"]["sections"]] == ["front", "latest"]


async def test_put_stores_the_layout_the_next_edition_reads(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    paper = await _paper(api, users)
    layout = _authored()

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": layout})
    assert r.status_code == 200, r.text
    # The answer travels beside the layout: what it says about each block is
    # stated, and the paper it describes is the one that was saved.
    written = r.json()["layout"]
    assert written["sections"][0]["blocks"][0]["resolved"]["decided_by"]["code"] == "style"
    assert _written(written) == layout
    assert _written((await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"]) == layout

    async with database.session_factory() as s:
        stored = (
            await s.execute(text("SELECT layout FROM profiles WHERE id = :p"), {"p": paper})
        ).scalar_one()
    assert stored == layout


async def test_adding_a_section_after_a_dynamic_last_section_is_refused(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """`latest` in the preset is dynamic; it may not stop being last."""
    paper = await _paper(api, users)
    bad = copy.deepcopy(DEFAULT_LAYOUT)
    bad["sections"].append({"key": "wire", "title": "The Wire", "pages": "dynamic"})

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": bad})

    assert r.status_code == 422, r.text
    assert r.json()["errors"] == [{"field": "sections[1].pages", "code": "not_last"}]


async def test_put_refuses_an_invalid_layout_and_names_the_field(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper = await _paper(api, users)
    before = _written((await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"])
    bad = copy.deepcopy(before)
    bad["sections"][0]["pages"] = 0

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": bad})

    assert r.status_code == 422, r.text
    body = r.json()
    assert body["code"] == "invalid_layout"
    assert body["errors"] == [{"field": "sections[0].pages", "code": "out_of_range"}]
    assert _written((await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"]) == before


async def test_a_paper_saved_before_schema_3_re_saves_and_the_retired_key_is_dropped(
    api: httpx.AsyncClient, database: Database, users: list[str]
) -> None:
    """`feed.types` is ignored by the composer and refused by the gate, so every
    stored paper was unsaveable for a reason nobody could act on (T6). The key is
    dropped on the way in **and** in the store, not tolerated beside the rules."""
    paper = await _paper(api, users)
    old = _authored()
    old["sections"][0]["feed"] = {"types": ["article"], "tags": ["news"]}
    async with database.session_factory() as s:
        await s.execute(
            text("UPDATE profiles SET layout = CAST(:layout AS jsonb) WHERE id = :p"),
            {"layout": json.dumps(old), "p": paper},
        )
        await s.commit()

    # The paper as it is read back — a stored layout, key and all. The answer
    # beside each block is the payload's, so this test speaks about the paper.
    read_back = _written((await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"])
    assert read_back["sections"][0]["feed"]["types"] == ["article"]

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": read_back})

    assert r.status_code == 200, r.text
    saved = _written(r.json()["layout"])
    assert saved["sections"][0]["feed"] == {"tags": ["news"]}
    # Nothing else moved: the save wrote the paper the reader authored.
    assert saved["sections"][1:] == read_back["sections"][1:]
    async with database.session_factory() as s:
        stored = (
            await s.execute(text("SELECT layout FROM profiles WHERE id = :p"), {"p": paper})
        ).scalar_one()
    assert stored == saved


async def test_put_refuses_an_unknown_layout_key(api: httpx.AsyncClient, users: list[str]) -> None:
    paper = await _paper(api, users)
    bad = copy.deepcopy(DEFAULT_LAYOUT)
    bad["sections"][0]["colour"] = "red"

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": bad})

    assert r.status_code == 422, r.text
    assert r.json()["errors"] == [{"field": "sections[0].colour", "code": "unknown_key"}]


async def test_put_refuses_a_body_that_is_not_wrapped_in_a_layout(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """The wrapper is the boundary: an unknown top-level key is refused early."""
    paper = await _paper(api, users)
    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": DEFAULT_LAYOUT, "x": 1})
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "validation_error"


async def test_block_look_round_trips(api: httpx.AsyncClient, users: list[str]) -> None:
    """The reader's two keys survive save and read, and nothing eats them.

    An unknown block key used to be refused, so this also guards the change
    that lets `look` and `width` through at all.
    """
    paper = await _paper(api, users)
    layout = _authored()
    layout["sections"][0]["blocks"][0].update({"look": "row", "width": "half"})

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": layout})
    assert r.status_code == 200, r.text

    stored = _written((await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"])
    first = stored["sections"][0]["blocks"][0]
    assert (first["look"], first["width"]) == ("row", "half")


@pytest.mark.parametrize(
    ("block", "field"),
    [
        ({"look": "hologram"}, "sections[0].blocks[0].look"),
        ({"width": "enormous"}, "sections[0].blocks[0].width"),
    ],
)
async def test_unknown_look_refused_on_save(
    api: httpx.AsyncClient, users: list[str], block: dict[str, object], field: str
) -> None:
    """A value the composer cannot print is refused, and the paper is untouched."""
    paper = await _paper(api, users)
    before = _written((await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"])
    bad = copy.deepcopy(before)
    bad["sections"][0]["blocks"][0].update(block)

    r = await api.put(f"/v1/profiles/{paper}/layout", json={"layout": bad})

    assert r.status_code == 422, r.text
    assert r.json()["errors"] == [{"field": field, "code": "bad_value"}]
    assert _written((await api.get(f"/v1/profiles/{paper}/layout")).json()["layout"]) == before


async def test_another_users_paper_is_404(api: httpx.AsyncClient, users: list[str]) -> None:
    theirs = await _paper(api, users)
    await _paper(api, users)  # now signed in as someone else
    assert (await api.get(f"/v1/profiles/{theirs}/layout")).status_code == 404
    r = await api.put(f"/v1/profiles/{theirs}/layout", json={"layout": DEFAULT_LAYOUT})
    assert r.status_code == 404
