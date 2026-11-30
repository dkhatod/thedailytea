"""A paper with no main says why: the owner's rule needs the reason, not silence.

A reading section opens on a main whenever any of its articles has a legal cut. When none
does, the page may still print — but the edition states `main.no_legal_cut`, so a reader and
the loop can tell a lawful briefing from a lost main.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

from app.curated.flow.main_article import no_main_reason
from app.curated.flow.section_types import Section
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

STYLE = load_style()


def _briefing(*item_ids: str) -> Section:
    items = tuple(
        cast(Any, SimpleNamespace(item_id=one, group_id=f"rundown:{one}")) for one in item_ids
    )
    return Section(name="briefing", section_id="briefing", items=items)


def _printing() -> Section:
    body = cast(Any, SimpleNamespace(item_id="story", group_id="body:0"))
    return Section(name="briefing", section_id="briefing", items=(body,))


def test_a_reading_page_with_no_legal_cut_states_why() -> None:
    """A day of clips has no article to open on, and the edition says so."""
    plan = edit(edition(facts("clip", kind="video")))
    reason = no_main_reason((_briefing("clip"),), plan, STYLE)
    assert reason is not None
    assert reason.code == "main.no_legal_cut"
    assert reason.params == {"min_words": STYLE.body_cut.min_printed_words}


def test_a_page_that_printed_a_main_states_nothing() -> None:
    """One body group means a main printed: no reason to give."""
    plan = edit(edition(facts("clip", kind="video")))
    assert no_main_reason((_printing(),), plan, STYLE) is None


def test_a_cut_the_page_did_not_print_is_a_defect_not_a_reason() -> None:
    """The editor promised a main; only the depth check may explain that failure."""
    plan = edit(edition(facts("deep", minutes=6, words=1200, ways=6)))
    assert any(feature.cut is not None for feature in plan.features)
    assert no_main_reason((_briefing("deep"),), plan, STYLE) is None
