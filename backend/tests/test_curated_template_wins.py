"""The walk keeps the corpus's template wins (ADR-0088 amendment 38's falsifier).

The prune study measured 0 template wins in 400 composes on five warm synthetic issues, so
`d8aec9326` stopped composing the family. The private corpus contradicts that: two captured
day/desk plans print a different, better-scored paper when a department's template is chosen
by the walk (audit `14acb4ad`, 19 Dec 2026):

* `quiet-2026-11-10` phone: `news@briefing_lead` (page.template 0.159, rhythm `entry` 1.0,
  21 primitives, reading order 105) — without the family it falls back to `still_hero`
  (0.384, `entry` 0.0, 19 primitives, order 103).
* `watching-2026-11-15` a4: `news@display_page` (0.179, `entry` 0.5, 7 pages) — without the
  family it falls back to `still_hero` (0.474, `entry` 0.0, 8 pages).

A red here is the walk pruning a template win the corpus has measured. The corpus is the
only input: absent, the tests skip with one stated reason.
"""

from __future__ import annotations

import pytest

from app.curated.critic.rhythm import rhythm
from app.curated.dev.review import CORPUS, one_day_edition
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans

REASON = "the measured corpus is absent; harness-local/corpus is not carried by a worktree"


def _composed(day: str, frame_id: str) -> tuple[object, object]:
    """One captured day's plan in one frame, through the product's own composer."""
    style = load_style()
    one = one_day_edition(day, directory=CORPUS, desks=True)
    facts = {item.item_id: item for item in one.pool}
    plans = compose_plans(style=style, editorial=one.plan, facts=facts, frames=(frame_id,))
    return plans.page_plans[frame_id], next(f for f in style.frames if f.frame_id == frame_id)


def _templates(plan: object) -> list[str]:
    return [
        str(one.params.get("name"))
        for one in plan.findings  # type: ignore[attr-defined]
        if one.code == "page.template"
    ]


def _requires_corpus(day: str) -> None:
    if not (CORPUS / f"{day}.json").is_file():
        pytest.skip(f"{REASON} (absent: {day} in {CORPUS})")


def test_quiet_day_phone_keeps_its_briefing_lead_template_win() -> None:
    """quiet-2026-11-10 phone: the walk picks news@briefing_lead; head-still_hero loses entry."""
    _requires_corpus("quiet-2026-11-10")
    plan, frame = _composed("quiet-2026-11-10", "phone")

    assert "briefing_lead" in _templates(plan), (
        "the walk lost quiet-2026-11-10 phone's template win: page.template "
        f"{_templates(plan)!r} (briefing_lead is the win, still_hero is the regression)"
    )
    scored = rhythm(plan, frame=frame)  # type: ignore[arg-type]
    assert scored.entry_score == 1.0, (
        f"quiet-2026-11-10 phone entry {scored.entry_score}: the win's entry is 1.0, still_hero is 0.0"
    )


def test_watching_day_a4_keeps_its_display_page_template_win() -> None:
    """watching-2026-11-15 a4: news@display_page prints 7 pages at entry 0.5; still_hero 8 at 0."""
    _requires_corpus("watching-2026-11-15")
    plan, frame = _composed("watching-2026-11-15", "a4")

    assert "display_page" in _templates(plan), (
        "the walk lost watching-2026-11-15 a4's template win: page.template "
        f"{_templates(plan)!r} (display_page is the win, still_hero is the regression)"
    )
    scored = rhythm(plan, frame=frame)  # type: ignore[arg-type]
    assert scored.entry_score == 0.5, (
        f"watching-2026-11-15 a4 entry {scored.entry_score}: the win's entry is 0.5, still_hero 0.0"
    )
    assert len(plan.pages) == 7, (  # type: ignore[attr-defined]
        f"watching-2026-11-15 a4 printed {len(plan.pages)} pages; the template win prints 7, still_hero 8"  # type: ignore[attr-defined]
    )
