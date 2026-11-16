"""The editor pass: who is featured, in what order, with what reason (plan step 4).

Each test names one rule from design §7.2 and §6.2 on hand-made facts, so a red
test says which rule broke rather than which real day did. The corpus and fixture
properties live in `test_curated_editor_corpus.py`.

Nothing here asserts a weight — the weights are `editor.constants` and are meant
to move. The tests assert the *ordering* a reader would notice.
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, timedelta

import pytest

from app.curated.contracts.editorial import Counts, EditorialPlan, Extent, Preset
from app.curated.contracts.facts import BodyBlock, Creator, ItemFacts, Length, LengthUnit, When
from app.curated.editor import (
    DEFAULT_PRESET,
    PRESETS,
    EditError,
    Edition,
    History,
    Printed,
    edit,
)
from app.curated.editor.constants import (
    FEATURE_MINIMUM_MINUTES,
    LEAD_MINIMUM_MINUTES,
    PREVIEW_MINIMUM_MINUTES,
    RUNDOWN_ROWS,
    SITTING_MINUTES,
)
from app.curated.editor.modes import mode_of, more_to_read, read_cost, sits_well, ways_in
from app.curated.editor.order import rundown
from app.curated.editor.score import score_verdicts
from app.curated.editor.signals import score

DAY = date(2026, 11, 15)
WHEN = datetime(2026, 11, 15, 7, 0, tzinfo=UTC)


def unit_for(kind: str) -> LengthUnit:
    """How the time for this kind is spent, so a length is measured in the right unit."""
    if kind == "video":
        return "watch"
    if kind in ("album", "track", "podcast"):
        return "listen"
    return "read"


def facts(
    item_id: str = "i1",
    *,
    kind: str = "article",
    minutes: int | None = 10,
    words: int = 200,
    ways: int = 1,
    source: str = "src1",
    creator: str = "Ana Ruiz",
    outlet: str = "Harbour Notes",
    series: str | None = None,
    series_id: str | None = None,
    episode: int | None = None,
    extent: str = "full",
    picture: bool = False,
    published: datetime | None = WHEN,
) -> ItemFacts:
    """One item as the facts builder would state it, at the size a test needs."""
    blocks: list[BodyBlock] = []
    left = words
    while left > 0:
        chunk = max(1, words // max(ways, 1))
        size = min(chunk, left)
        blocks.append(BodyBlock(kind="paragraph", text=" ".join(["word"] * size), words=size))
        left -= size
        if len(blocks) < ways:
            blocks.append(BodyBlock(kind="heading", text="A subhead", level=3, words=2))
    return ItemFacts(
        schema_version="1",
        item_id=item_id,
        version_id=f"{item_id}@1",
        source_id=source,
        kind=kind,  # type: ignore[arg-type]
        title=f"A title for {item_id}",
        creator=Creator(
            creator_id=f"{source}:{creator.casefold().replace(' ', '-')}", name=creator
        ),
        outlet=outlet,
        when=When(at=published, kind="published") if published else None,
        language="en",
        text_extent=extent,  # type: ignore[arg-type]
        length=Length(value=minutes, unit=unit_for(kind), source="counted") if minutes else None,
        tracks=["One"] if kind == "album" else [],
        series=series,
        series_id=series_id,
        episode=episode,
        of=30 if episode else None,
        body=blocks,
        picture={"url": "https://example.test/p.jpg", "kind": "photograph", "aspect": "3:2"}
        if picture
        else None,  # type: ignore[arg-type]
    )


def edition(
    *items: ItemFacts,
    preset: Preset | None = None,
    favourites: tuple[list[str], list[str]] | None = None,
    history: History | None = None,
    day: date = DAY,
) -> Edition:
    """One cut of one day, with the reader's choices."""
    favourites = favourites or ([], [])
    return Edition(
        edition_id="ed-1",
        date=day,
        preset=preset or PRESETS[DEFAULT_PRESET],
        pool=list(items),
        reader_name="Dhruv",
        facts_version="test-1",
        favourites={"creator_ids": favourites[0], "series_ids": favourites[1]},  # type: ignore[arg-type]
        history=history or History(),
    )


def featured(plan: EditorialPlan) -> list[str]:
    return [feature.item_id for feature in plan.features]


# --- The selector (design §7.2) ------------------------------------------------


def test_a_favourite_outranks_a_fresher_item() -> None:
    """The owner reaches for a favourite first, so it beats a newer item from a stranger."""
    plan = edit(
        edition(
            facts("fave", minutes=4, published=WHEN - timedelta(hours=6)),
            facts("newer", minutes=4, source="src2", creator="Bea"),
            favourites=(["src1:ana-ruiz"], []),
        )
    )
    assert plan.lead == "fave"
    assert plan.features[0].reasons[0].code == "favourite"
    assert plan.features[0].reasons[0].params == {"who": "Ana Ruiz"}


def test_a_feature_with_no_signal_still_says_why_it_fits() -> None:
    """Every feature has a reason: the day it came out, and the room it takes."""
    plan = edit(edition(facts("plain", minutes=3)))
    reasons = plan.features[0].reasons
    assert [reason.code for reason in reasons] == ["freshness", "fit"]
    assert reasons[0].params == {"when": "out today"}
    assert reasons[1].params == {"minutes": 3}


def test_the_budget_stops_at_the_sitting() -> None:
    """A five-minute sitting cannot print two four-minute articles as features."""
    plan = edit(
        edition(
            facts("a", minutes=4),
            facts("b", minutes=4, source="src2", creator="Bea"),
            preset=Preset(time="short", lean="read", articles="full", medium="screen"),
        )
    )
    assert len(plan.features) == 1
    others = [i for pairing in plan.pairings for i in pairing.item_ids]
    others += [i for group in plan.rundown for i in group.item_ids]
    assert sorted(featured(plan) + others) == ["a", "b"]
    assert not set(featured(plan)) & set(others)


def test_watching_time_is_printed_apart_from_the_sitting() -> None:
    """A ninety-minute video does not spend the sitting (design §12.5)."""
    plan = edit(edition(facts("v", kind="video", minutes=90), preset=PRESETS["Morning tea"]))
    assert featured(plan) == ["v"]
    assert plan.extent.watch == 90
    assert plan.extent.read == 0


def test_a_source_gets_one_feature_before_its_second() -> None:
    """Variety: after a pick, the same source and the same kind score lower."""
    plan = edit(
        edition(
            *[facts(f"a{i}", minutes=2) for i in range(3)],
            facts("other", minutes=2, source="src2", creator="Bea"),
        )
    )
    assert "other" in featured(plan)


def test_the_sitting_sets_the_feature_count() -> None:
    """A short sitting is a rundown with a feature or two (design §5.1)."""
    items = [facts(f"v{i}", kind="video", minutes=3, source=f"src{i}") for i in range(6)]
    short = edit(edition(*items, preset=PRESETS["Morning tea"]))
    long = edit(edition(*items, preset=PRESETS["Weekend"]))
    assert len(short.features) < len(long.features)


def test_catch_up_features_no_more_than_read_does() -> None:
    """`lean` is what the reader wants more of, and it is a real constraint."""
    items = [facts(f"v{i}", kind="video", minutes=3, source=f"src{i}") for i in range(8)]
    catch_up = edit(
        edition(
            *items, preset=Preset(time="long", lean="catch up", articles="auto", medium="screen")
        )
    )
    read = edit(edition(*items, preset=PRESETS["Weekend"]))
    assert len(catch_up.features) < len(read.features)


def test_a_series_favourite_gets_a_continuity_reason() -> None:
    """Memory: the paper says which part it printed before, and when."""
    plan = edit(
        edition(
            facts(
                "e4",
                kind="episode",
                minutes=None,
                series="Lantern",
                series_id="s-lantern",
                episode=4,
            ),
            favourites=([], ["s-lantern"]),
            history=History(
                series_printed={"s-lantern": Printed(episode=3, date=date(2026, 11, 8))}
            ),
        )
    )
    codes = [reason.code for reason in plan.features[0].reasons]
    assert "continuity" in codes
    reason = next(r for r in plan.features[0].reasons if r.code == "continuity")
    assert reason.params == {"series": "Lantern", "prev": 3, "prev_date": "Sunday 8 November"}


def test_a_series_favourite_with_no_part_printed_says_nothing_about_continuity() -> None:
    """Negative control: no memory is not a remembered part."""
    plan = edit(
        edition(
            facts(
                "e4",
                kind="episode",
                minutes=None,
                series="Lantern",
                series_id="s-lantern",
                episode=4,
            ),
            favourites=([], ["s-lantern"]),
        )
    )
    assert "continuity" not in [r.code for r in plan.features[0].reasons]


def test_rarity_is_stated_only_when_the_paper_knows_the_cadence() -> None:
    """Negative control: a cadence nobody measured would be invented text (design §3)."""
    without = edit(edition(facts("a", minutes=2)))
    assert "rarity" not in [r.code for r in without.features[0].reasons]
    with_cadence = edit(
        edition(facts("a", minutes=2), history=History(source_cadence={"src1": 30}))
    )
    rarity = [r for r in with_cadence.features[0].reasons if r.code == "rarity"]
    assert rarity and rarity[0].params == {"who": "Harbour Notes", "every": "once a month"}


def test_carry_over_features_an_old_item_once() -> None:
    """The owner's rule: within seven days, never featured, never opened, once."""
    old = facts("old", minutes=4, published=WHEN - timedelta(days=3))
    stale = facts("stale", minutes=4, published=WHEN - timedelta(days=10))
    fresh = facts("fresh", minutes=4, source="src2", creator="Bea")
    plan = edit(edition(old, stale, fresh, preset=PRESETS["Weekend"]))
    assert "old" in featured(plan)
    assert "stale" not in featured(plan)


def test_carry_over_refuses_an_item_the_paper_already_showed() -> None:
    """Negative control: an item featured or opened before is a repeat, not a carry-over."""
    old = facts("old", minutes=2, published=WHEN - timedelta(days=3))
    fresh = facts("fresh", minutes=2, source="src2", creator="Bea")
    shown = History(featured={"old": date(2026, 11, 13)})
    opened = History(opened=frozenset({"old"}))
    assert "old" not in featured(
        edit(edition(old, fresh, history=shown, preset=PRESETS["Weekend"]))
    )
    assert "old" not in featured(
        edit(edition(old, fresh, history=opened, preset=PRESETS["Weekend"]))
    )


def test_a_day_with_nothing_the_paper_can_say_prints_no_feature() -> None:
    """Negative control: a reason nobody can state is not invented, so the item stays a row."""
    stale = facts("stale", minutes=None, published=WHEN - timedelta(days=10))
    plan = edit(edition(stale))
    assert plan.kind == "rundown"
    assert [i for group in plan.rundown for i in group.item_ids] == ["stale"]


# --- Modes (design §6.2) -------------------------------------------------------


def test_an_excerpt_is_never_a_full_article_or_a_preview() -> None:
    """The owner's rule: a summary prints as a notice, or the item is a rundown row."""
    notice = facts("x", extent="excerpt", minutes=2, picture=True)
    assert mode_of(notice, PRESETS["Weekend"], remaining_minutes=60) == "notice"
    bare = facts("y", extent="excerpt", minutes=2, picture=False)
    plan = edit(edition(bare, *[facts("w", kind="video", minutes=1, source="s9")]))
    assert "y" not in featured(plan)
    assert "y" in [i for group in plan.rundown for i in group.item_ids]


def test_auto_prints_full_when_the_article_sits_well() -> None:
    """Short, with a subhead and a picture: it is not a wall."""
    item = facts("a", minutes=6, words=400, ways=2, picture=True)
    assert sits_well(item, remaining_minutes=60)
    assert mode_of(item, PRESETS["Weekend"], remaining_minutes=60) == "full"


def test_auto_prints_a_preview_when_the_text_is_a_wall() -> None:
    """Negative control: 2,000 words with no way in is a wall however short it is."""
    item = facts("a", minutes=6, words=2000, ways=1)
    assert not sits_well(item, remaining_minutes=60)
    assert mode_of(item, PRESETS["Weekend"], remaining_minutes=60) == "preview"


def test_a_long_article_is_never_printed_full_however_roomy_the_sitting() -> None:
    """A 40-minute article in a long sitting still opens as a preview."""
    item = facts("a", minutes=40, words=600, ways=3, picture=True)
    assert mode_of(item, PRESETS["Weekend"], remaining_minutes=60) == "preview"


def test_a_preview_says_how_many_minutes_it_holds_back() -> None:
    plan = edit(edition(facts("a", minutes=40, words=2000, ways=1)))
    preview = [r for r in plan.features[0].reasons if r.code == "preview"]
    assert preview and preview[0].params == {"minutes": 40}


def test_a_preview_spends_its_opening_not_the_whole_article() -> None:
    """Design §6.2: a preview prints the opening and says how much remains."""
    item = facts("a", minutes=40, words=2000, ways=1)
    assert read_cost(item, "preview") < read_cost(item, "full")
    assert read_cost(item, "notice") == 0


def test_the_reader_who_asks_for_full_gets_full() -> None:
    preset = Preset(time="long", lean="read", articles="full", medium="screen")
    assert (
        mode_of(facts("a", minutes=40, words=2000, ways=1), preset, remaining_minutes=60) == "full"
    )


def test_an_article_with_no_body_is_a_notice() -> None:
    """Page kit §5: an opener needs a body. A title alone is the native notice."""
    item = facts("a", minutes=None, words=0, ways=0)
    assert item.body == []
    assert mode_of(item, PRESETS["Weekend"], remaining_minutes=60) == "notice"


def test_a_video_is_a_notice() -> None:
    assert (
        mode_of(facts("v", kind="video", minutes=4), PRESETS["Weekend"], remaining_minutes=60)
        == "notice"
    )


def test_ways_in_counts_the_headings_and_pictures_the_source_wrote() -> None:
    item = facts("a", words=300, ways=2, picture=True)
    assert ways_in(item) == 2, "one subhead in the body, one lead picture"


def test_a_notice_spends_none_of_the_sitting_and_has_its_own_cap() -> None:
    """Owner (plan §8.0): notices have a quota of their own and cost no minutes."""
    items = [facts(f"v{i}", kind="video", minutes=90, source=f"s{i}") for i in range(8)]
    plan = edit(edition(*items, preset=PRESETS["Weekend"]))
    assert all(feature.mode == "notice" for feature in plan.features)
    assert len(plan.features) == 4, "a long sitting gives room to four notices"
    assert plan.extent.read == 0


def test_reading_features_and_notices_have_separate_quotas() -> None:
    """One quota filling must not stop the other: a paper is not all notices or all text."""
    articles = [facts(f"a{i}", minutes=3, source=f"r{i}") for i in range(6)]
    videos = [facts(f"v{i}", kind="video", minutes=3, source=f"s{i}") for i in range(6)]
    medium = Preset(time="medium", lean="read", articles="auto", medium="screen")
    plan = edit(edition(*articles, *videos, preset=medium))
    modes = Counter(feature.mode for feature in plan.features)
    assert modes["notice"] == 2, "the notice quota of a medium sitting"
    assert modes["full"] + modes["preview"] == 5, "the reading quota of a medium sitting"


def test_a_short_item_never_takes_the_cover() -> None:
    """A one-minute post opens nothing: the cover is the piece with text to sit with."""
    brief = facts("brief", minutes=1, ways=2)
    piece = facts("piece", minutes=6, words=400, ways=1, source="src2", creator="Bea")
    plan = edit(edition(brief, piece, preset=PRESETS["Weekend"]))
    assert plan.lead == "piece"


def test_the_cover_offers_at_least_the_lead_minimum() -> None:
    """Owner (DK0378): a cover promises something to read, so it clears the floor."""
    items = [facts(f"a{i}", minutes=size, ways=2) for i, size in enumerate((1, 2, 5, 9))]
    plan = edit(edition(*items, preset=PRESETS["Weekend"]))
    chosen = next(item for item in items if item.item_id == plan.lead)
    assert chosen.length is not None
    assert chosen.length.value >= LEAD_MINIMUM_MINUTES


def test_a_pictured_notice_opens_a_thin_day_before_a_short_read() -> None:
    """Design §6.2: a cover needs something to look at more than a two-minute read."""
    brief = facts("brief", minutes=3, ways=3, picture=True)
    video = facts("video", kind="video", minutes=9, source="src2", creator="Bea", picture=True)
    plan = edit(
        edition(
            brief,
            video,
            preset=PRESETS["Weekend"],
            favourites=(["src2:bea"], []),
        )
    )
    assert plan.lead == "video"


def test_a_thin_day_with_no_reason_given_opens_on_its_longest_read() -> None:
    """Negative control: a notice the reader did not mark never takes the cover."""
    brief = facts("brief", minutes=3, ways=3, picture=True)
    video = facts("video", kind="video", minutes=9, source="src2", creator="Bea", picture=True)
    plan = edit(edition(brief, video, preset=PRESETS["Weekend"]))
    assert plan.lead == "brief"


def test_a_day_of_briefs_still_has_a_cover() -> None:
    """Nothing clears the floor: the longest reading feature opens the paper anyway."""
    items = [facts(f"a{i}", minutes=1, ways=2, source=f"s{i}") for i in range(3)]
    plan = edit(edition(*items, preset=PRESETS["Weekend"]))
    assert plan.lead in featured(plan)
    assert plan.order[0] == plan.lead


def test_a_crumb_is_a_rundown_line_beside_a_feature_that_can_carry_the_day() -> None:
    """Under the floor, and holding back less than a preview promises, it is a row."""
    crumb = facts("crumb", minutes=1, ways=3)
    piece = facts("piece", minutes=6, words=400, ways=1, source="src2", creator="Bea")
    assert crumb.length is not None and crumb.length.value < FEATURE_MINIMUM_MINUTES
    plan = edit(edition(crumb, piece, preset=PRESETS["Weekend"]))
    others = [item for group in plan.rundown for item in group.item_ids]
    others += [item for pairing in plan.pairings for item in pairing.item_ids]
    assert "crumb" not in featured(plan)
    assert "crumb" in others


def test_a_preview_holds_back_at_least_the_preview_minimum() -> None:
    """A preview says "N minutes more", so an item with less left never previews."""
    short = facts("short", minutes=PREVIEW_MINIMUM_MINUTES, ways=3)
    assert not more_to_read(short)
    assert more_to_read(facts("longer", minutes=PREVIEW_MINIMUM_MINUTES + 1, ways=3))


def test_an_item_with_nothing_more_to_read_is_a_rundown_line() -> None:
    """Negative control: a single paragraph is all the paper would print anyway."""
    plan = edit(
        edition(
            facts("crumb", minutes=1, words=200, ways=1),
            *[facts(f"v{i}", kind="video", minutes=4, source=f"s{i}") for i in range(2)],
            preset=PRESETS["Weekend"],
        )
    )
    assert "crumb" not in featured(plan)
    assert "crumb" in [item for group in plan.rundown for item in group.item_ids]


def test_the_feature_floor_measures_reading_not_watching() -> None:
    """A two-minute video is a notice, and a notice spends none of the sitting."""
    notice = facts("v", kind="video", minutes=2)
    assert mode_of(notice, PRESETS["Weekend"], remaining_minutes=60) == "notice"
    plan = edit(edition(notice, preset=PRESETS["Weekend"]))
    assert [feature.mode for feature in plan.features] == ["notice"]


def test_a_day_of_excerpts_with_no_picture_is_a_rundown_edition() -> None:
    """Owner (16 Nov, plan §8.0): nothing to feature is a cover and a rundown, not a refusal."""
    items = [facts(f"a{i}", extent="excerpt", minutes=1, source=f"s{i}") for i in range(3)]
    plan = edit(edition(*items, preset=PRESETS["Weekend"]))
    assert plan.kind == "rundown"
    assert (plan.lead, plan.features, plan.order) == (None, [], [])
    assert sorted(i for group in plan.rundown for i in group.item_ids) == ["a0", "a1", "a2"]
    assert plan.counts == Counts(features=0, rundown=3)


def test_a_rundown_edition_states_the_minutes_its_rows_hold() -> None:
    """A cover that says what the paper holds counts its own rows, not zeros (page kit §5)."""
    article = facts("a", extent="excerpt", minutes=3, source="s1")
    video = facts("v", kind="video", extent="excerpt", minutes=9, source="s2", creator="Bea")
    plan = edit(edition(article, video, preset=PRESETS["Weekend"]))
    assert plan.kind == "rundown"
    assert plan.extent == Extent(read=3, watch=9, listen=0)


def test_a_rundown_edition_with_no_stated_lengths_states_zero_minutes() -> None:
    """Negative control: a row that states no length is not invented into the minutes."""
    plan = edit(edition(facts("a", extent="excerpt", minutes=None), preset=PRESETS["Weekend"]))
    assert plan.kind == "rundown"
    assert plan.extent == Extent(read=0, watch=0, listen=0)


def test_a_pool_with_nothing_printable_at_all_refuses_by_name() -> None:
    """Negative control: a rundown edition of no rows is not an edition."""
    item = facts("soon", kind="upcoming", minutes=None)
    with pytest.raises(EditError, match="rundown is empty"):
        edit(edition(item, preset=PRESETS["Weekend"]))


def test_a_notice_leads_only_with_a_favourite_or_a_continuity_reason() -> None:
    """Owner (plan §8.0): a cover that opens a video needs a reason the reader gave."""
    video = facts("v", kind="video", minutes=9)
    article = facts("a", minutes=6, words=300, ways=2, picture=True, source="src2")
    plan = edit(edition(video, article, preset=PRESETS["Weekend"]))
    assert plan.lead == "a", "the top reading feature takes the cover"
    marked = edit(
        edition(video, article, preset=PRESETS["Weekend"], favourites=(["src1:ana-ruiz"], []))
    )
    assert marked.lead == "v", "a favourite notice may lead"


def test_a_notice_with_the_most_points_still_does_not_lead_unless_marked() -> None:
    """The rule bites when the notice outranks every reading feature."""
    video = facts("v", kind="video", minutes=9)
    article = facts(
        "a", minutes=6, words=300, ways=2, picture=True, published=WHEN - timedelta(days=3)
    )
    history = History(source_cadence={"src1": 30})
    plan = edit(edition(video, article, preset=PRESETS["Weekend"], history=history))
    weights = {feature.item_id: feature.weight for feature in plan.features}
    assert weights["v"] > weights["a"], "the notice has the most points"
    assert plan.lead == "a", "and still does not take the cover"


def test_a_notice_that_marks_a_series_the_reader_follows_may_lead() -> None:
    """Continuity is the other reason a notice may take the cover."""
    episode = facts(
        "e", kind="episode", minutes=None, series="Lantern", series_id="s-lantern", episode=4
    )
    article = facts("a", minutes=6, words=300, ways=2, picture=True, source="src2")
    plan = edit(
        edition(
            episode,
            article,
            preset=PRESETS["Weekend"],
            favourites=([], ["s-lantern"]),
            history=History(
                series_printed={"s-lantern": Printed(episode=3, date=date(2026, 11, 8))}
            ),
        )
    )
    assert plan.lead == "e"


def test_the_lead_is_a_notice_when_there_is_nothing_to_read() -> None:
    """Negative control: a watching day still needs a lead."""
    items = [facts(f"v{i}", kind="video", minutes=5, source=f"s{i}") for i in range(2)]
    plan = edit(edition(*items, preset=PRESETS["Weekend"]))
    assert plan.lead in featured(plan)
    assert all(feature.mode == "notice" for feature in plan.features)


# --- Order and adjacency (design §2, §12.2, §12.7) -----------------------------


def test_the_lead_leads_and_the_slowest_sits_in_the_middle() -> None:
    """Fast front, slow middle, fast back."""
    quick = facts("quick", minutes=2)
    slow = facts("slow", minutes=14, words=400, ways=2)
    other = facts("other", minutes=3, source="src2", creator="Bea")
    plan = edit(
        edition(
            quick,
            slow,
            other,
            favourites=(["src1:ana-ruiz"], []),
            preset=PRESETS["Weekend"],
        )
    )
    assert plan.order[0] == plan.lead
    assert plan.order.index("slow") == 1 or plan.order.index("slow") == len(plan.order) - 2


def test_the_reading_order_names_every_feature_once() -> None:
    items = [facts(f"a{i}", minutes=2, source=f"s{i}") for i in range(4)]
    plan = edit(edition(*items))
    assert sorted(plan.order) == sorted(featured(plan))


def test_two_items_from_one_creator_pair() -> None:
    """Adjacency: the second thing from a maker the paper features travels with it."""
    lead = facts("a1", minutes=2, ways=1)
    same = facts("a2", minutes=2, extent="excerpt")
    plan = edit(edition(lead, same, preset=PRESETS["Morning tea"]))
    assert plan.pairings, "an item from the same creator should pair with its feature"
    pairing = plan.pairings[0]
    assert pairing.heading_kind == "creator"
    assert pairing.feature_id == plan.lead
    assert "a2" in pairing.item_ids


def test_a_pairing_never_takes_a_feature() -> None:
    """Negative control: the pairing is for items the edition did not feature."""
    items = [facts(f"a{i}", minutes=1, ways=1) for i in range(4)]
    plan = edit(edition(*items, preset=PRESETS["Weekend"]))
    paired = [i for pairing in plan.pairings for i in pairing.item_ids]
    assert not set(paired) & set(featured(plan))


def test_a_pairing_that_does_not_share_a_creator_shares_the_kind_and_the_day() -> None:
    lead = facts("a1", kind="video", minutes=2, creator="Ana Ruiz")
    other = facts("v2", kind="video", minutes=2, creator="Bea", source="src2")
    third = facts("v3", kind="video", minutes=2, creator="Cal", source="src3")
    plan = edit(edition(lead, other, third, preset=PRESETS["Morning tea"]))
    assert plan.pairings[0].heading_kind == "kind_day"


def test_an_item_from_another_day_does_not_pair_as_also_out_today() -> None:
    """Negative control: `Also out today` is a claim about the day."""
    lead = facts("a1", kind="video", minutes=2)
    older = facts(
        "v2",
        kind="video",
        minutes=2,
        source="src2",
        creator="Bea",
        published=WHEN - timedelta(days=2),
    )
    third = facts("v3", kind="video", minutes=2, source="src3", creator="Cal")
    plan = edit(edition(lead, older, third, preset=PRESETS["Morning tea"]))
    paired = [i for pairing in plan.pairings for i in pairing.item_ids]
    assert "v2" not in paired


# --- The rundown's size (plan §8.0, 16 Nov) -----------------------------------


def many(count: int, *, kind: str = "article", per_source: int = 3) -> list[ItemFacts]:
    """`count` items across a few sources, so the remainder has something to group."""
    return [
        facts(
            f"i{n}",
            kind=kind,
            minutes=2,
            source=f"s{n // per_source}",
            creator=f"Writer {n // per_source}",
            outlet=f"Source {n // per_source}",
        )
        for n in range(count)
    ]


def test_the_rundown_keeps_at_most_the_row_cap() -> None:
    """Two hundred items are not two hundred lines: the rest is one line per source."""
    plan = edit(edition(*many(200), preset=PRESETS["Weekend"]))
    rows = [item for group in plan.rundown for item in group.item_ids]
    more = [item for entry in plan.rundown_more for item in entry.item_ids]
    paired = [item for pairing in plan.pairings for item in pairing.item_ids]
    assert len(rows) <= RUNDOWN_ROWS
    assert len(rows) + len(more) + len(paired) == 200 - plan.counts.features
    placed = rows + more + paired + [feature.item_id for feature in plan.features]
    assert sorted(placed) == sorted(f"i{n}" for n in range(200)), "every item is reachable once"


def test_every_left_out_item_is_counted_once_per_source() -> None:
    plan = edit(edition(*many(60), preset=PRESETS["Weekend"]))
    assert plan.rundown_more, "a day over the cap states a remainder"
    for entry in plan.rundown_more:
        assert entry.count == len(entry.item_ids)
        assert entry.source_name
    assert len({entry.source_id for entry in plan.rundown_more}) == len(plan.rundown_more)
    counted = sum(entry.count for entry in plan.rundown_more)
    rows = sum(len(group.item_ids) for group in plan.rundown)
    paired = sum(len(pairing.item_ids) for pairing in plan.pairings)
    assert rows + counted + paired + plan.counts.features == 60


def test_a_short_rundown_states_no_remainder() -> None:
    """Negative control: under the cap the paper lists every row and says nothing more."""
    plan = edit(edition(*many(6, per_source=6), preset=PRESETS["Weekend"]))
    assert plan.rundown_more == []
    rows = sum(len(group.item_ids) for group in plan.rundown)
    paired = sum(len(pairing.item_ids) for pairing in plan.pairings)
    assert rows + paired + plan.counts.features == 6


def test_the_kept_rows_are_the_better_ones() -> None:
    """The cap keeps weight, not the tail of the pool: an item with no reason is the first out."""
    plain = [
        facts(f"p{n}", minutes=2, source=f"ps{n}", creator=f"P{n}", outlet="Plain")
        for n in range(30)
    ]
    liked = facts("liked", minutes=2, source="src1", creator="Ana Ruiz")
    plan = edit(edition(liked, *plain, favourites=(["src1:ana-ruiz"], [])))
    rows = [item for group in plan.rundown for item in group.item_ids]
    assert len(rows) == RUNDOWN_ROWS
    assert "liked" in [feature.item_id for feature in plan.features] or "liked" in rows


# --- The rundown (design §5.1) -------------------------------------------------


def test_the_rundown_groups_by_how_the_time_is_spent() -> None:
    items = [
        facts("a", minutes=1),
        facts("v", kind="video", minutes=1, source="s2"),
        facts(
            "e", kind="episode", minutes=None, series="X", series_id="sx", episode=2, source="s3"
        ),
        facts("m", kind="album", minutes=1, source="s4"),
        facts("u", kind="upcoming", minutes=None, source="s5"),
    ]
    groups = {group.group_id: group.item_ids for group in rundown(items, [], [], [])}
    assert groups == {"read": ["a"], "watch": ["v", "e"], "listen": ["m"]}


def test_coming_up_is_announced_and_never_featured() -> None:
    """Page kit §5: the upcoming items print in the end panel, not as features."""
    items = [facts("u", kind="upcoming", minutes=None), facts("a", minutes=1)]
    plan = edit(edition(*items, preset=PRESETS["Weekend"]))
    assert plan.coming_up == ["u"]
    assert "u" not in featured(plan)


def test_every_item_is_printed_exactly_once() -> None:
    items = [facts(f"a{i}", minutes=1, source=f"s{i}") for i in range(5)]
    items.append(facts("u", kind="upcoming", minutes=None, source="s9"))
    plan = edit(edition(*items))
    placed = featured(plan) + plan.coming_up
    placed += [i for pairing in plan.pairings for i in pairing.item_ids]
    placed += [i for group in plan.rundown for i in group.item_ids]
    assert sorted(placed) == sorted(item.item_id for item in items)
    assert plan.counts.features + plan.counts.rundown + len(plan.coming_up) + sum(
        len(pairing.item_ids) for pairing in plan.pairings
    ) == len(items)


def test_extent_states_the_features_minutes_by_unit() -> None:
    plan = edit(
        edition(
            facts("a", minutes=4),
            facts("v", kind="video", minutes=20, source="s2"),
            preset=PRESETS["Weekend"],
        )
    )
    assert (plan.extent.read, plan.extent.watch, plan.extent.listen) == (4, 20, 0)


def test_the_edition_never_claims_more_reading_than_the_sitting() -> None:
    """Design §12.5: reading time *is* the sitting, so a preview counts its opening."""
    plan = edit(edition(facts("a", minutes=40, words=2000, ways=1)))
    assert plan.features[0].mode == "preview"
    assert plan.extent.read < 40


def test_a_plan_names_the_edition_and_the_choices_it_was_cut_for() -> None:
    plan = edit(edition(facts("a", minutes=2)))
    assert plan.edition_id == "ed-1"
    assert plan.date == DAY
    assert plan.label == DEFAULT_PRESET
    assert plan.inputs.reader_name == "Dhruv"
    assert plan.inputs.preset == PRESETS[DEFAULT_PRESET]


def test_the_weights_order_the_features() -> None:
    plan = edit(edition(facts("a", minutes=2), facts("b", minutes=2, source="s2", creator="Bea")))
    weights = [feature.weight for feature in plan.features]
    assert weights == sorted(weights, reverse=True)


# --- The owner's verdicts (design §7.3, plan §8.0) ----------------------------


def test_a_verdict_scores_the_cut_and_names_the_signal_the_owner_overruled() -> None:
    """The measure that exists: what he would not print, and the reason we gave it."""
    plan = edit(
        edition(
            facts("a", minutes=4),
            facts("b", minutes=4, source="src2", creator="Bea"),
        )
    )
    score = score_verdicts(plan, {"a": "right", "b": "would_not"})
    assert (score.agreed, score.judged, score.share) == (1, 2, 0.5)
    assert score.disagreements == ("b (freshness,fit)",)
    assert "would not print: b (freshness,fit)" in score.line()


def test_a_verdict_for_an_item_the_cut_did_not_feature_is_not_agreement() -> None:
    """Negative control: a tap on an item this cut left out says nothing about it."""
    plan = edit(edition(facts("a", minutes=4)))
    score = score_verdicts(plan, {"a": "right", "gone": "would_not"})
    assert (score.agreed, score.judged) == (1, 2)
    assert score.disagreements == ("gone (no reason)",)


# --- The seam for a later model (design §7.3) ---------------------------------


def test_the_selector_states_one_weight_and_its_reasons_per_item() -> None:
    """The narrow output a decision model must also return."""
    item = facts("a", minutes=3)
    points, reasons = score(item, edition(facts("a", minutes=3)), remaining=20)
    assert isinstance(points, int) and points >= 0
    assert reasons and all(reason.code for reason in reasons)


def test_every_sitting_has_a_minute_budget() -> None:
    assert set(SITTING_MINUTES) == {"short", "medium", "long"}
    assert SITTING_MINUTES["short"] < SITTING_MINUTES["long"]
