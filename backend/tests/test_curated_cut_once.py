"""One item's body is read once per compose, however many forms and leads price it.

The falsifiers for the press-speed lane, at the unit a change can be held to:

(a) **speed**: a wide pool composes inside a wall-clock budget. A 60-item pool of 14-block
    bodies took 43 s before this change (120 items took 86 s, and a real reader's 4,463-item
    pool took 1,519 s and printed no edition: `evidence/press-speed/compose-counts.txt`);
(b) **identity**: the memo cannot change an answer — the same day composed with the store
    open and with it shut is byte-identical JSON;
(c) **complexity**: `legal_start` runs at most once per distinct body and the page-chrome
    reading at most once per block, per compose.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from typing import Any

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.cut import body_words, choose_cut, paragraphs
from app.curated.editor.edition_plan import make_plan_set
from app.curated.facts import body_chrome, body_text
from app.curated.styles import load_style
from tests.curated_editor_fixtures import body_of, edition, facts

#: The words a wide pool's bodies hold: a real article's shape, cuttable several ways.
WIDE_WORDS = 1400
WIDE_BLOCKS = 14

#: The pool size the speed falsifier composes. 60 items took 43 s before the change.
WIDE_POOL = 60

#: The budget a wide pool composes inside, with room for a loaded machine.
WIDE_BUDGET_SECONDS = 8.0


def wide_pool(count: int) -> list:
    """`count` articles across six sources, each cuttable several ways."""
    return [
        facts(
            f"w{index:03d}",
            minutes=9,
            words=WIDE_WORDS,
            source=f"src{index % 6:02d}",
            creator=f"Writer {index % 11}",
            outlet=f"Outlet {index % 13}",
        ).model_copy(update={"body": body_of(WIDE_WORDS, blocks=WIDE_BLOCKS)})
        for index in range(count)
    ]


@pytest.fixture
def counted(monkeypatch: pytest.MonkeyPatch) -> dict[str, Counter[str]]:
    """Count calls to the body's two readings, in every `app.curated` module that holds them.

    The engine names the same function in several modules (`from ... import legal_start`), so a
    counter installed on one definition would miss the calls. Patching every alias is the only
    honest count.
    """

    def install(name: str) -> Counter[str]:
        original = getattr(body_text if name == "legal_start" else body_chrome, name)
        counter: Counter[str] = Counter()

        def wrapper(*args: Any, **kwargs: Any) -> Any:
            counter["calls"] += 1
            return original(*args, **kwargs)

        for module_name, module in list(sys.modules.items()):
            if module_name.startswith("app.curated") and getattr(module, name, None) is original:
                monkeypatch.setattr(module, name, wrapper)
        return counter

    return {"legal_start": install("legal_start"), "page_chrome": install("page_chrome")}


def test_a_body_is_read_once_however_often_its_cut_is_priced(
    counted: dict[str, Counter[str]],
) -> None:
    """Twenty prices of one cut are one reading of the body (falsifier c)."""
    item = facts("i1", minutes=9, words=WIDE_WORDS)
    item = item.model_copy(update={"body": body_of(WIDE_WORDS, blocks=WIDE_BLOCKS)})
    for _ in range(20):
        assert choose_cut(item, HOUSE_RULE, 238) is not None
        body_words(item)
        paragraphs(item)

    assert counted["legal_start"]["calls"] == 1


def test_a_wide_pool_is_read_once_per_body(counted: dict[str, Counter[str]]) -> None:
    """A day's whole plan set reads each body once, not once per form and lead (falsifier c)."""
    pool = wide_pool(WIDE_POOL)
    style = load_style()
    make_plan_set(
        edition(*pool, source_desks={}),
        cut_rule=style.body_cut,
        words_per_minute=style.words_per_minute,
        style=style,
    )
    blocks = sum(len(item.body) for item in pool)

    assert counted["legal_start"]["calls"] <= len(pool)
    assert counted["page_chrome"]["calls"] <= blocks


def test_a_wide_pool_composes_inside_its_budget() -> None:
    """The reader's own scale, priced in seconds (falsifier a)."""
    pool = wide_pool(WIDE_POOL)
    style = load_style()
    started = time.perf_counter()
    plans = make_plan_set(
        edition(*pool, source_desks={}),
        cut_rule=style.body_cut,
        words_per_minute=style.words_per_minute,
        style=style,
    )
    spent = time.perf_counter() - started

    assert plans.variants
    assert spent < WIDE_BUDGET_SECONDS, f"a {WIDE_POOL}-item pool took {spent:.1f}s"


def test_the_store_cannot_change_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    """The same day with the store open and shut is one answer (falsifier b)."""
    from app.curated.facts import once

    pool = wide_pool(18)
    style = load_style()
    day = edition(*pool, source_desks={})

    def compose() -> str:
        plans = make_plan_set(
            day,
            cut_rule=style.body_cut,
            words_per_minute=style.words_per_minute,
            style=style,
        )
        return json.dumps(
            [variant.plan.model_dump(mode="json") for variant in plans.variants],
            sort_keys=True,
        )

    stored = compose()
    monkeypatch.setattr(once, "once", lambda item, key, compute: compute())
    assert compose() == stored
