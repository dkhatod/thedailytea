"""One story prints once: the editor merges a repeat its source sent twice.

The owner saw the same story twice on page 7 of the live day
(`live-2026-11-16-refetched-desks`): two AniList items, two ids, one title and one
two-episode summary, printed as two briefs. The corpus day itself carries the entry
twice, so no downstream pass can tell the two apart — the paper's editor has to.

The rule is exact, not fuzzy: the same source, the same cleaned title (the facts'
`title`, which already lost its trims) and the same stated summary (`brief`, else
`deck`). Near-duplicates are out of scope. Three neighbours must survive:
different items from one source, the same title with a different summary, and — the
second fact rule — a title whose summary the source did not state, because two real
videos may share a title and one fact is not enough to delete.
"""

from __future__ import annotations

from datetime import timedelta

from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.editor.dedup import REPEAT_RULE, without_repeats
from tests.curated_editor_fixtures import WHEN, edit, edition, facts

#: The live day's repeated entry, word for word (`live-2026-11-16-refetched`).
TITLE = "Coming up on your list"
SUMMARY = (
    "2 episodes air in the next 7 days. Next: The Apothecary Diaries Season 3, "
    "episode 8, Fri 20 Nov · 09:00."
)


def _story(
    item_id: str,
    *,
    source: str = "src1",
    title: str = TITLE,
    summary: str | None = SUMMARY,
    creator: str = "Ana Ruiz",
) -> ItemFacts:
    """One one-minute news item: a briefing row, as the source states it."""
    item = facts(
        item_id,
        minutes=1,
        source=source,
        creator=creator,
        published=WHEN - timedelta(days=1),
    )
    return item.model_copy(update={"title": title, "brief": summary, "deck": summary})


def _paper(*pool: ItemFacts) -> EditorialPlan:
    """The day as a desk paper: two news sources, so the pool becomes one briefing."""
    return edit(edition(*pool, source_desks={"src1": "news", "src2": "news"}))


def _news(plan: EditorialPlan) -> DeskPlan:
    return next(desk for desk in plan.desks if desk.desk_id == "news")


def _printed(plan: EditorialPlan) -> list[str]:
    """Every item the paper prints on a page."""
    ids = [feature.item_id for feature in plan.features]
    ids += [item_id for pairing in plan.pairings for item_id in pairing.item_ids]
    ids += [item_id for group in plan.rundown for item_id in group.item_ids]
    return ids + list(plan.coming_up)


def _accounted(plan: EditorialPlan) -> list[str]:
    """Every item the plan accounts for: what it prints, and its "N more" lines."""
    return _printed(plan) + [item_id for more in plan.rundown_more for item_id in more.item_ids]


def _duplicates(plan: EditorialPlan) -> list[int]:
    """How many repeats each desk states it merged."""
    return [
        int(reason.params.get("count", 0))
        for desk in plan.desks
        for reason in desk.reasons
        if reason.code == "duplicate"
    ]


def test_a_story_the_source_sent_twice_prints_once() -> None:
    plan = _paper(_story("a"), _story("b"))
    assert _printed(plan) == ["a"], "the first of the two is the one the paper prints"
    assert sorted(_accounted(plan)) == ["a", "b"], "the second is counted, never lost"
    assert _duplicates(plan) == [1], "the desk states the repeat it merged"


def test_the_same_story_three_times_still_prints_once() -> None:
    plan = _paper(_story("a"), _story("b"), _story("c"))
    assert _printed(plan) == ["a"]
    assert _duplicates(plan) == [2]


def test_two_different_items_from_one_source_both_print() -> None:
    plan = _paper(_story("a", title="A title"), _story("b", title="Another title"))
    assert sorted(_printed(plan)) == ["a", "b"]
    assert _duplicates(plan) == []


def test_one_title_with_two_different_summaries_prints_twice() -> None:
    plan = _paper(_story("a", summary="One thing happened."), _story("b", summary="Another did."))
    assert sorted(_printed(plan)) == ["a", "b"]
    assert _duplicates(plan) == []


def test_the_same_story_from_two_sources_is_not_a_duplicate_merge() -> None:
    """Dedup keeps both: cross-source reports are stories, not source repeats."""
    items = [_story("a"), _story("b", source="src2")]
    kept, merged = without_repeats(items)
    assert [item.item_id for item in kept] == ["a", "b"]
    assert merged == {}
    plan = _paper(*items)
    assert len(_printed(plan)) == 1, "the story prints once, under its principal"
    assert _duplicates(plan) == [], "no item was deleted as a source duplicate"


def test_a_title_with_no_stated_summary_is_not_enough_to_merge() -> None:
    plan = _paper(_story("a", summary=None), _story("b", summary=None))
    assert sorted(_printed(plan)) == ["a", "b"]
    assert _duplicates(plan) == []


def test_syndicated_spellings_of_one_title_are_one_story() -> None:
    """The same feed listing one story twice is one story, whatever it added to the headline.

    The owner's page 15 printed 'The Secret ThinkPad Powerbutton Code to Bring Dead Laptops
    Back to Life' twice. One spelling keeps the year the piece was first published, the other
    names the author after a slash; both are the same headline, so the title is compared in
    the form the record itself supports (`contracts.title_key`).
    """
    plan = _paper(
        _story("a", title="The Secret ThinkPad Powerbutton Code (2007)"),
        _story(
            "b",
            title="The Secret ThinkPad Powerbutton Code / sammatilda",
            creator="sammatilda",
        ),
    )
    assert _printed(plan) == ["a"], "one story prints once"
    assert _duplicates(plan) == [1]


def test_a_trailing_year_alone_does_not_join_two_stories() -> None:
    """Only the suffix goes: the headline is still the fact that decides, word for word."""
    plan = _paper(
        _story("a", title="A laptop that boots (2007)"),
        _story("b", title="A laptop that flies"),
    )
    assert sorted(_printed(plan)) == ["a", "b"]


def test_a_slash_is_removed_only_when_the_name_is_the_creator() -> None:
    """A headline with a slash in it keeps both halves: the byline must be the stated name."""
    plan = _paper(
        _story("a", title="The long war / the short peace"),
        _story("b", title="The long war"),
    )
    assert sorted(_printed(plan)) == ["a", "b"]


def test_the_reason_is_a_structured_editor_reason_with_the_rule_and_the_kept_item() -> None:
    """The reason names what merged it: the editor, the rule, and the item the paper kept.

    A deletion is only honest if a reader can undo it (`AGENTS.md`, structured reasons): the
    kind is the editor's, the params state the rule (`editor.dedup.REPEAT_RULE`) and the id of
    the item that stands for the story, so nothing about the merge is implicit.
    """
    plan = _paper(_story("a"), _story("b"))
    stated = [reason for reason in _news(plan).reasons if reason.code == "duplicate"]
    assert len(stated) == 1
    assert stated[0].kind == "editor"
    assert stated[0].params == {"count": 1, "rule": REPEAT_RULE, "kept": "a"}

def test_a_wrapped_syndication_summary_with_one_headline_merges() -> None:
    """A wire wrapper ('From The Globe and Mail.') carries no story detail beyond the title."""
    plan = _paper(
        _story("a", summary="From The Globe and Mail."),
        _story("b", summary="From The Motley Fool."),
    )
    assert _printed(plan) == ["a"]
    assert _duplicates(plan) == [1]

