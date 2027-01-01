"""The paper's tempo (plan §8.0, 16 November): after a run of notices, something else.

A notice run longer than a page stops at its first page when a section of another kind waits
behind it; that section prints, and the rest of the run follows. The rule moves sections, never
the editor's order of features, and each yield leaves a structured reason on its page.
"""

from __future__ import annotations

from typing import Any

from app.curated.critic.rules.membership import once
from app.curated.critic.rules.rule_finding import Context
from app.curated.flow import compose
from app.curated.flow.column_items import part_words
from app.curated.flow.tempo import TEMPO_YIELD
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()


def _compose(key: str):
    plan = next(p for p in load_editions() if p.edition_id == EDITIONS[key])
    facts = load_facts()
    return plan, facts, compose(style=STYLE, plan=plan, facts=facts)


def test_a_notice_run_yields_to_the_section_that_waits_and_says_so() -> None:
    plan = next(p for p in load_editions() if p.edition_id == EDITIONS["watching"])
    facts = load_facts()
    # A short sheet makes this real notice run cross a page after title-first sizing and after
    # the notes left the pages (the owner's decision, 16 November): 560 px is the tallest sheet
    # that still makes the day's notice run wait, so the fixture keeps exercising the rule.
    style = STYLE.model_copy(
        update={"frames": [frame.model_copy(update={"height_px": 560}) for frame in STYLE.frames]}
    )
    composed = compose(style=style, plan=plan, facts=facts)
    yielded = [p for p in composed.pages if any(r.code == TEMPO_YIELD for r in p.fit)]
    assert len(yielded) == 1, "the watching day's notice run yields once"
    after = composed.pages[composed.pages.index(yielded[0]) + 1]
    # Amendment 13 §4 deletes `article,preview -> mixed`; the waiting section now
    # carries a short full article, so the page after the yield is `article`.
    assert after.section == "article", after.section
    assert not once(Context.of(composed, plan, facts, style)), "no item lost or printed twice"


def test_a_day_with_no_waiting_section_keeps_its_order() -> None:
    for key in ("morning", "quiet", "nopix"):
        _, _, composed = _compose(key)
        assert not [p for p in composed.pages if any(r.code == TEMPO_YIELD for r in p.fit)], key


def test_a_wrapped_title_rejoins_at_its_hyphen() -> None:
    from types import SimpleNamespace

    lines = [SimpleNamespace(text="a self-hosted, local-"), SimpleNamespace(text="first tool")]
    part: Any = SimpleNamespace(lines=lines)
    assert part_words(part) == "a self-hosted, local-first tool"


def test_tempo_never_yields_across_a_desk_boundary() -> None:
    from app.curated.flow.section_types import Section
    from app.curated.flow.tempo import waiting_after

    notices = Section(name="news", section_id="notices", items=(), desk_id="news", role="notices")
    same = Section(name="more news", section_id="mixed", items=(), desk_id="news")
    other = Section(name="local", section_id="mixed", items=(), desk_id="local")
    other_notices = Section(
        name="local", section_id="notices", items=(), desk_id="local", role="notices"
    )
    assert waiting_after(notices, [same]) == 0
    assert waiting_after(notices, [other]) is None
    assert waiting_after(notices, [other_notices, same]) is None
