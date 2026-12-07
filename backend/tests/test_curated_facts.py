"""The facts builder: what each source can state, and the rules it must not break.

Every test here uses a small hand-made payload shaped like the real one the
plugin stores (`harness-local/agent-workflow/evidence/dk0368/report.md` §"Account
and sources"), so a red test names one rule rather than one network day.

One negative control per rule: a fact the source does **not** state must come out
absent, never guessed.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.facts import ADAPTERS, StoredVersion, build_facts
from app.curated.facts.pictures import video_still
from app.curated.facts.titles import creator_id, trim_title
from app.curated.facts.words import READING_WORDS_PER_MINUTE, count_words
from tests.curated_editor_fixtures import STANDFIRST, VIDEO_STANDFIRST

PUBLISHED = "2026-11-13T07:00:00+00:00"
AT = datetime(2026, 11, 13, 7, 0, tzinfo=UTC)


def version(plugin_id: str, payload: dict[str, object], **overrides: object) -> StoredVersion:
    """One stored item version, as the service will hand it over."""
    data: dict[str, object] = {
        "item_id": "i1",
        "version_id": "v1",
        "source_id": "src1",
        "plugin_id": plugin_id,
        "type": "video" if plugin_id == "youtube" else "article",
        "title": None,
        "url": None,
        "published_at": AT,
        "payload": payload,
        "outlet": "BBC News",
    }
    data.update(overrides)
    return StoredVersion(**data)  # type: ignore[arg-type]


def test_source_platform_is_carried_into_facts() -> None:
    item = build_facts(version("substack", {"title": "A publication", "author": "Writer"}))
    assert item.source_plugin == "substack"


def substack(**overrides: object) -> dict[str, object]:
    """A Substack post: the author, the whole body, and a sized CDN picture."""
    payload: dict[str, object] = {
        "title": "The ferry adds a 6:10 sailing",
        "url": "https://harbournotes.substack.com/p/ferry",
        "summary": "The harbour board met on Tuesday.",
        "author": "Ana Ruiz",
        "published_at": PUBLISHED,
        "body": [
            {"kind": "paragraph", "text": "The harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "word " * 300},
        ],
        "image": {
            "url": "https://substackcdn.com/image/fetch/w_1456,c_limit/https%3A%2F%2Fbucketeer-e05bbc84-baa3-437e-9518-adb32be77984.s3.amazonaws.com%2Fpublic%2Fimages%2Fabc_1200x630.jpeg",
            "alt": "A ferry at the quay",
        },
    }
    payload.update(overrides)
    return payload


def youtube(**overrides: object) -> dict[str, object]:
    """A video: a stated length, a 4:3 letterboxed still, and a description body."""
    payload: dict[str, object] = {
        "title": "How a plane iron is ground",
        "url": "https://www.youtube.com/watch?v=abc123",
        "summary": VIDEO_STANDFIRST,
        "author": "Cutting Board",
        "published_at": PUBLISHED,
        "body": [{"kind": "paragraph", "text": "A quiet half hour at the sharpening bench."}],
        "image": {
            "url": "https://i1.ytimg.com/vi/abc123/hqdefault.jpg",
            "width": 480,
            "height": 360,
            "alt": "Thumbnail of How a plane iron is ground",
        },
        "video": {
            "id": "abc123",
            "channel_title": "Cutting Board",
            "duration_s": 1814,
            "duration_source": "watch page",
        },
    }
    payload.update(overrides)
    return payload


def rss(**overrides: object) -> dict[str, object]:
    """A feed item: full-text body from `content:encoded`, an unsized picture."""
    payload: dict[str, object] = {
        "title": "Ferry adds a sailing | BBC News",
        "url": "https://www.bbc.co.uk/news/ferry",
        "summary": STANDFIRST,
        "author": "Eric Bangeman",
        "published_at": PUBLISHED,
        "body": [
            {"kind": "paragraph", "text": "A second boat joins the morning run."},
            {"kind": "paragraph", "text": "Tickets stay the same."},
            {
                "kind": "image",
                "url": "https://ichef.bbci.co.uk/news/800/cpsprodpb/abc.jpg",
                "alt": "",
            },
        ],
        "image": {"url": "https://ichef.bbci.co.uk/news/240/cpsprodpb/abc.jpg", "alt": ""},
    }
    payload.update(overrides)
    return payload


def anilist(**overrides: object) -> dict[str, object]:
    """An episode notice: the number in the URL, the total only in the sentence."""
    payload: dict[str, object] = {
        "title": "Frieren: Episode 5",
        "url": "https://anilist.co/anime/154587?episode=5",
        "summary": "Episode 5 of 28 aired Mon 10 Nov · 18:00.",
        "published_at": PUBLISHED,
        "image": {
            "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx154587.jpg"
        },
    }
    payload.update(overrides)
    return payload


# --- The registry -------------------------------------------------------------


def test_every_source_the_paper_reads_has_an_adapter() -> None:
    """A source without an adapter is a source the engine cannot print."""
    # Facts-keep (23 Nov 2026): web_recipe gains an adapter, because its method and panel
    # are typed shape facts (ADR-0097 decision 22), not envelope-only material.
    assert set(ADAPTERS) == {"substack", "rss", "youtube", "anilist", "all_events", "web_recipe"}


# --- Creator and outlet (rule 1) ----------------------------------------------


def test_the_creator_is_the_name_the_source_states() -> None:
    facts = build_facts(version("substack", substack()))
    assert facts.creator.name == "Ana Ruiz"
    assert facts.outlet == "BBC News"


def test_a_creator_id_is_stable_and_carries_its_source() -> None:
    """Two people called Sam are two creators when they write on two sources."""
    assert creator_id("src1", "Ana  Ruiz") == creator_id("src1", "ana ruiz")
    assert creator_id("src1", "Sam") != creator_id("src2", "Sam")


def test_the_creator_id_is_derived_from_the_source_and_the_normalised_name() -> None:
    assert creator_id("src1", "Ana Ruiz") == "src1:ana-ruiz"


def test_an_outlet_stays_separate_from_the_creator() -> None:
    """The page prints the publication beside the maker (page kit §4)."""
    facts = build_facts(version("rss", rss()))
    assert (facts.creator.name, facts.outlet) == ("Eric Bangeman", "BBC News")


# --- Titles (rule 5) ----------------------------------------------------------


def test_a_title_loses_a_trailing_segment_that_equals_the_outlet() -> None:
    facts = build_facts(version("rss", rss()))
    assert facts.title == "Ferry adds a sailing"
    assert [(edit.kind, edit.text) for edit in facts.title_edits] == [("outlet", "| BBC News")]


def test_a_title_loses_a_trailing_segment_that_equals_its_creator() -> None:
    """A channel that repeats its own name after a pipe says nothing new."""
    payload = youtube(title="How a plane iron is ground | Cutting Board")
    facts = build_facts(version("youtube", payload))
    assert facts.title == "How a plane iron is ground"
    assert [edit.kind for edit in facts.title_edits] == ["creator"]


def test_trailing_hashtags_are_removed_and_recorded() -> None:
    payload = youtube(title="A plane iron #woodwork #sharpening")
    facts = build_facts(version("youtube", payload))
    assert facts.title == "A plane iron"
    assert [(edit.kind, edit.text) for edit in facts.title_edits] == [
        ("hashtags", "#woodwork #sharpening")
    ]


def test_an_episode_title_keeps_its_series_when_the_rest_is_only_a_number() -> None:
    """F2 (23 Nov 2026) supersedes the 15 Nov trim for this case: "Episode 5" does not
    identify the item, so the series name stays. The traced cause is the owner's review:
    the More page printed "Episode 7" twice and a reader could not tell them apart."""
    facts = build_facts(version("anilist", anilist()))
    assert facts.title == "Frieren: Episode 5"
    assert facts.title_edits == []


def test_a_series_prefix_that_is_not_the_whole_name_is_kept() -> None:
    """Negative control: only a prefix equal to the whole series name, and a separator."""
    assert trim_title("Frieren and the dragon: Episode 5", series="Frieren")[0] == (
        "Frieren and the dragon: Episode 5"
    )
    assert trim_title("Frierens: Episode 5", series="Frieren")[0] == "Frierens: Episode 5"


def test_a_series_prefix_never_empties_a_title() -> None:
    """Negative control: a title that is only the prefix keeps its whole text."""
    payload = anilist(title="Frieren:", url="https://anilist.co/anime/154587?episode=5")
    assert build_facts(version("anilist", payload)).title == "Frieren:"


def test_an_outlet_suffix_still_goes_when_the_series_is_kept_for_a_bare_position() -> None:
    """F2 (23 Nov 2026): the series stays because "Episode 5" does not identify the item;
    the repeated outlet still goes. The traced cause is the owner's More review."""
    title, edits = trim_title("Frieren: Episode 5 | AniList", outlet="AniList", series="Frieren")
    assert title == "Frieren: Episode 5"
    assert [(edit.kind, edit.text) for edit in edits] == [("outlet", "| AniList")]


def test_a_title_with_no_series_keeps_every_word() -> None:
    """Negative control: only an episode carries a series to repeat."""
    assert build_facts(version("rss", rss(title="Ferry adds a sailing"))).title_edits == []


def test_no_other_word_of_a_title_changes() -> None:
    """Negative control: a pipe inside a title is the source's own wording."""
    payload = rss(title="Ferry | bus | rail: the timetable")
    assert build_facts(version("rss", payload)).title == "Ferry | bus | rail: the timetable"


def test_a_title_is_never_emptied() -> None:
    """Negative control: a title that is only the outlet keeps its whole text."""
    payload = rss(title="| BBC News")
    assert build_facts(version("rss", payload)).title == "| BBC News"


def test_a_trim_names_what_it_removed() -> None:
    title, edits = trim_title("A ferry | BBC News", outlet="BBC News")
    assert title == "A ferry"
    assert [(edit.kind, edit.text) for edit in edits] == [("outlet", "| BBC News")]


# --- Length (rule 3) ----------------------------------------------------------


def test_a_video_length_is_stated_and_exact_to_the_minute() -> None:
    facts = build_facts(version("youtube", youtube()))
    assert facts.length is not None
    assert (facts.length.value, facts.length.unit, facts.length.source) == (31, "watch", "stated")


def test_a_video_with_no_stated_length_prints_none() -> None:
    """Negative control: no length rather than a guess."""
    payload = youtube(video={"id": "abc123", "channel_title": "Cutting Board"})
    facts = build_facts(version("youtube", payload))
    assert facts.length is None


def test_reading_minutes_are_counted_from_the_body_words() -> None:
    facts = build_facts(version("substack", substack()))
    assert facts.length is not None
    assert (facts.length.source, facts.length.unit) == ("counted", "read")
    words = count_words("The harbour board met on Tuesday.") + 300
    assert facts.length.value == -(-words // READING_WORDS_PER_MINUTE)


def test_a_reading_rate_is_one_number_the_paper_states() -> None:
    """Brysbaert 2019 (J. Mem. Lang. 109) puts silent reading of English at 238 wpm."""
    assert READING_WORDS_PER_MINUTE == 238


def test_a_part_minute_still_costs_a_minute() -> None:
    facts = build_facts(version("rss", rss()))
    assert facts.length is not None
    assert facts.length.value == 1


def test_a_body_of_no_words_has_no_length() -> None:
    """Negative control: a picture-only body is not a zero-minute article."""
    payload = substack(summary="", body=[], image={"url": "https://x.test/a_900x600.jpg"})
    assert build_facts(version("substack", payload)).length is None


def test_words_are_counted_per_block_so_a_preview_can_be_priced() -> None:
    facts = build_facts(version("rss", rss()))
    assert facts.deck == STANDFIRST
    first = count_words("A second boat joins the morning run.")
    assert [one.words for one in facts.body] == [first, count_words("Tickets stay the same."), 0]


def test_a_list_counts_its_items() -> None:
    assert count_words("one two", ["three four five"]) == 5


# --- text_extent (rule 4) -----------------------------------------------------


def test_a_whole_body_is_full_text() -> None:
    assert build_facts(version("substack", substack())).text_extent == "full"


def test_a_preview_body_is_an_excerpt() -> None:
    """The one source that can say a body is half a post: Substack's paywall."""
    payload = substack(paywall={"state": "paid", "body": "preview", "audience": "only_paid"})
    assert build_facts(version("substack", payload)).text_extent == "excerpt"


def test_an_unproved_body_is_an_excerpt_never_a_full_article() -> None:
    payload = substack(paywall={"state": "unverified", "body": "unknown"})
    assert build_facts(version("substack", payload)).text_extent == "excerpt"


def test_a_summary_with_no_body_is_an_excerpt() -> None:
    """Negative control: the source's own card copy is not the article."""
    payload = rss(body=[], image=None)
    facts = build_facts(version("rss", payload))
    assert (facts.body, facts.text_extent) == ([], "excerpt")


def test_an_item_with_no_text_at_all_has_no_extent() -> None:
    payload = youtube(body=[], summary="")
    assert build_facts(version("youtube", payload)).text_extent == "none"


def test_a_title_publishes_the_character_the_source_escaped() -> None:
    """A feed writes `can&#8217;t`; the paper prints the apostrophe the reader sees."""
    payload = rss(title="The ferry can&#8217;t sail | BBC News")
    facts = build_facts(version("rss", payload))
    assert facts.title == "The ferry can\u2019t sail"


def test_a_body_paragraph_publishes_the_character_the_source_escaped() -> None:
    payload = rss(body=[{"kind": "paragraph", "text": "The board said it can&#8217;t decide."}])
    facts = build_facts(version("rss", payload))
    assert facts.body[0].text == "The board said it can\u2019t decide."


def test_a_deck_publishes_the_character_the_source_escaped() -> None:
    said = "The harbour board can&#8217;t decide where the sailing berths, so it waits a week."
    payload = rss(summary=said)
    assert build_facts(version("rss", payload)).deck == said.replace("&#8217;", "\u2019")


def test_a_trailing_series_stays_when_the_rest_is_only_a_position() -> None:
    """F2 (23 Nov 2026): the remainder "Episode 5" does not identify the item, so the
    series name after the pipe stays; the traced cause is the same owner review."""
    title, edits = trim_title("Episode 5 | Lantern", series="Lantern")
    assert title == "Episode 5 | Lantern"
    assert not edits


def test_a_trailing_series_that_is_not_the_whole_name_is_kept() -> None:
    """Negative control: exact match only, the owner's rule."""
    assert trim_title("Episode 5 | Lanterns", series="Lantern")[0] == "Episode 5 | Lanterns"


# --- Feed chrome (rule 5) -----------------------------------------------------


def test_a_feed_s_link_label_is_not_a_paragraph() -> None:
    """A whole paragraph of chrome is the feed's navigation, not a sentence."""
    payload = rss(
        body=[
            {"kind": "paragraph", "text": "The boat joins the morning run."},
            {"kind": "paragraph", "text": "Read full article"},
            {"kind": "paragraph", "text": "Comments"},
        ]
    )
    facts = build_facts(version("rss", payload))
    assert [block.text for block in facts.body] == ["The boat joins the morning run."]
    assert [(edit.kind, edit.text) for edit in facts.body_edits] == [
        ("chrome", "Read full article"),
        ("chrome", "Comments"),
    ]


def test_a_paragraph_that_only_mentions_a_label_stays() -> None:
    """Negative control: a sentence with the words in it is the source's own."""
    said = "Read more about the harbour board's plan"
    payload = rss(body=[{"kind": "paragraph", "text": said}])
    facts = build_facts(version("rss", payload))
    assert [block.text for block in facts.body] == [said]
    assert facts.body_edits == []


def test_a_label_is_matched_whatever_its_case_and_punctuation() -> None:
    payload = rss(
        body=[
            {"kind": "paragraph", "text": "The boat joins the morning run."},
            {"kind": "paragraph", "text": "COMMENTS."},
        ]
    )
    facts = build_facts(version("rss", payload))
    assert [block.text for block in facts.body] == ["The boat joins the morning run."]
    assert [edit.text for edit in facts.body_edits] == ["COMMENTS."]


def test_a_body_that_says_it_withheld_text_is_an_excerpt() -> None:
    """The source's own label is the proof: "Read full article" means it stopped."""
    payload = rss(
        body=[
            {"kind": "paragraph", "text": "The boat joins the morning run."},
            {"kind": "paragraph", "text": "Read full article"},
        ]
    )
    assert build_facts(version("rss", payload)).text_extent == "excerpt"


def test_link_chrome_alone_leaves_a_whole_body_whole() -> None:
    """Negative control: a link to the comments says nothing about the text."""
    payload = rss(
        body=[
            {"kind": "paragraph", "text": "The boat joins the morning run."},
            {"kind": "paragraph", "text": "Comments"},
        ]
    )
    facts = build_facts(version("rss", payload))
    assert facts.text_extent == "full"
    assert [edit.text for edit in facts.body_edits] == ["Comments"]


# --- The characters (rule 7) --------------------------------------------------


def test_a_control_character_never_reaches_a_fact() -> None:
    """Extracted text is untrusted *characters*: a NUL fails the column, a BOM has no glyph."""
    payload = rss(
        title="The ferry\ufeff can\x00t sail",
        summary="The board met\u200bon Tuesday and agreed the sailing waits for the spring tide.",
        body=[
            {"kind": "paragraph", "text": "The quay\x0bwas closed\ufeff for repairs."},
            {"kind": "list", "items": ["one\u200e", "two\x00"]},
        ],
    )
    facts = build_facts(version("rss", payload))
    assert facts.title == "The ferry cant sail"
    assert facts.deck == "The board meton Tuesday and agreed the sailing waits for the spring tide."
    assert [block.text for block in facts.body if block.kind == "paragraph"] == [
        "The quaywas closed for repairs."
    ]
    assert [block.items for block in facts.body if block.kind == "list"] == [["one", "two"]]


def test_a_tab_and_a_newline_stay() -> None:
    """Negative control: a tab inside a line is the source's own spacing."""
    payload = rss(body=[{"kind": "paragraph", "text": "a\tb\nc"}])
    assert build_facts(version("rss", payload)).body[0].text == "a\tb\nc"


def test_text_is_normalised_to_nfc() -> None:
    """Two spellings of one accented letter are one word, so a search and a sort agree."""
    payload = rss(
        title="Cafe\u0301 opens",
        body=[{"kind": "paragraph", "text": "Cafe\u0301 opens."}],
    )
    facts = build_facts(version("rss", payload))
    assert facts.title == "Caf\u00e9 opens"
    assert facts.body[0].text == "Caf\u00e9 opens."


def test_a_zero_width_joiner_inside_an_emoji_sequence_stays() -> None:
    """Negative control: dropping the ZWJ would split one family into four people."""
    family = "\U0001f468\u200d\U0001f469\u200d\U0001f467"
    payload = rss(body=[{"kind": "paragraph", "text": f"The family {family} came aboard."}])
    assert build_facts(version("rss", payload)).body[0].text == f"The family {family} came aboard."


def test_a_plain_character_a_face_lacks_is_not_mine_to_drop() -> None:
    """Negative control: U+21A9 is a real character. Glyph coverage is the typesetter's."""
    payload = rss(body=[{"kind": "paragraph", "text": "A reply \u21a9 mark."}])
    assert build_facts(version("rss", payload)).body[0].text == "A reply \u21a9 mark."


# --- A tracking pixel is not a picture (rule 8) -------------------------------


def beacon_body(url: str, **block: object) -> dict[str, object]:
    """A payload whose body carries one picture, plus the prose around it."""
    return rss(
        body=[
            {"kind": "paragraph", "text": "The board met on Tuesday."},
            {"kind": "image", "url": url, "alt": "", **block},
        ]
    )


def test_a_named_beacon_is_not_a_picture() -> None:
    """DK0377 measured it: a 1x1 analytics GIF inside a story body drew an empty box."""
    payload = beacon_body("https://queue.simpleanalyticscdn.com/noscript.gif")
    facts = build_facts(version("rss", payload))
    assert [block.kind for block in facts.body] == ["paragraph"]
    assert [(edit.kind, edit.text) for edit in facts.body_edits] == [
        ("beacon", "https://queue.simpleanalyticscdn.com/noscript.gif")
    ]


@pytest.mark.parametrize(
    "url",
    [
        "https://example.test/pixel.gif",
        "https://example.test/p.gif?tr=abc",
        "https://www.google-analytics.com/collect?v=1",
        "https://stats.example.test/hit.png",
    ],
)
def test_a_beacon_shaped_address_is_not_a_picture(url: str) -> None:
    facts = build_facts(version("rss", beacon_body(url)))
    assert [block.kind for block in facts.body] == ["paragraph"]
    assert facts.body_edits[0].kind == "beacon"


def test_a_picture_smaller_than_the_minimum_is_not_a_picture() -> None:
    """A stated 1x1 is a beacon whatever it is called."""
    tiny = beacon_body("https://example.test/a.gif", width=1, height=1)
    facts = build_facts(version("rss", tiny))
    assert [block.kind for block in facts.body] == ["paragraph"]
    assert facts.body_edits[0].kind == "beacon"
    under = beacon_body("https://example.test/b.gif", width=31, height=31)
    small = build_facts(version("rss", under))
    assert [block.kind for block in small.body] == ["paragraph"]


def test_a_one_by_one_data_uri_is_not_a_picture() -> None:
    facts = build_facts(version("rss", beacon_body("data:image/gif;base64,R0lGODlhAQABAAAAACw=")))
    assert [block.kind for block in facts.body] == ["paragraph"]
    assert facts.body_edits[0].kind == "beacon"


def test_a_small_icon_under_the_minimum_goes_and_a_picture_above_it_stays() -> None:
    """The minimum is 64 px (DK0402): a 48 px favicon is furniture, a 80 px picture is not.

    Measured on the six private days: every stated size in the 32 to 64 band is an avatar,
    an identicon, a widget frame or a divider, and no photograph states one.
    """
    icon = build_facts(version("rss", beacon_body("https://example.test/icon-48.png")))
    assert [block.kind for block in icon.body] == ["paragraph"]
    assert icon.body_edits[0].kind == "beacon"
    picture = beacon_body("https://example.test/photo.png", width=80, height=80)
    kept = build_facts(version("rss", picture))
    assert [block.kind for block in kept.body] == ["paragraph", "image"]


def test_a_picture_with_no_stated_size_stays() -> None:
    """Negative control: an unmeasured picture is not a beacon; size is not guessed."""
    facts = build_facts(version("rss", beacon_body("https://example.test/photo.jpg")))
    assert [block.kind for block in facts.body] == ["paragraph", "image"]
    assert facts.body_edits == []


def test_a_beacon_lead_picture_is_dropped_and_recorded() -> None:
    payload = rss(image={"url": "https://queue.simpleanalyticscdn.com/noscript.gif", "alt": ""})
    facts = build_facts(version("rss", payload))
    assert facts.picture is None
    assert [(edit.kind, edit.text) for edit in facts.body_edits] == [
        ("beacon", "https://queue.simpleanalyticscdn.com/noscript.gif")
    ]


# --- A fetched story (ADR-0091) -----------------------------------------------


def test_a_fetched_story_is_a_fact_on_the_item() -> None:
    """The outcome is recorded so a reader of the record can see why a story is short."""
    payload = rss(story={"state": "fetched", "url": "https://example.test/story", "words": 812})
    story = build_facts(version("rss", payload)).story
    assert story is not None
    assert (story.state, story.url, story.words) == ("fetched", "https://example.test/story", 812)


def test_a_refusal_is_a_fact_too() -> None:
    payload = rss(story={"state": "paywall", "url": "https://example.test/story", "words": 40})
    story = build_facts(version("rss", payload)).story
    assert story is not None and story.state == "paywall"


def test_a_state_the_contract_does_not_carry_is_no_fact() -> None:
    """Negative control: an unknown outcome is not guessed at."""
    assert build_facts(version("rss", rss(story={"state": "maybe"}))).story is None
    assert build_facts(version("rss", rss(story=None))).story is None
    assert build_facts(version("rss", rss())).story is None


# --- A publisher's promotion (rule 6) -----------------------------------------


def test_a_body_picture_that_repeats_the_item_picture_is_dropped() -> None:
    """A cover picture drawn again on page three is one box twice, and a wasted hole."""
    payload = rss(
        image={"url": "https://ichef.bbci.co.uk/news/abc.jpg?width=240", "alt": ""},
        body=[
            {"kind": "paragraph", "text": "The boat joins the morning run."},
            {
                "kind": "image",
                "url": "https://ichef.bbci.co.uk/news/abc.jpg?width=800",
                "alt": "A boat",
            },
        ],
    )
    facts = build_facts(version("rss", payload))
    assert [block.kind for block in facts.body] == ["paragraph"]
    # One hero repeated at the top of the body is a layout duplicate, not a section
    # break: the lead stays and only the body copy is dropped (23 Nov risk ruling).
    assert [(edit.kind, edit.text) for edit in facts.body_edits] == [
        ("duplicate_picture", "https://ichef.bbci.co.uk/news/abc.jpg?width=800")
    ]
    assert facts.picture is not None


def test_a_body_picture_of_another_photograph_stays() -> None:
    """Negative control: the query string is ignored, the photograph is not."""
    payload = rss(
        image={"url": "https://ichef.bbci.co.uk/news/abc.jpg?width=240", "alt": ""},
        body=[
            {"kind": "paragraph", "text": "The boat joins the morning run."},
            {
                "kind": "image",
                "url": "https://ichef.bbci.co.uk/news/quay.jpg?width=800",
                "alt": "A quay",
            },
        ],
    )
    facts = build_facts(version("rss", payload))
    assert [block.kind for block in facts.body] == ["paragraph", "image"]
    assert facts.body_edits == []


def test_a_video_promo_line_is_dropped_and_recorded() -> None:
    """A description's call to action is the publisher's, not the video's content."""
    said = (
        "Subscribe to our channel and turn on notifications so you don't miss any videos: "
        "http://goo.gl/0bsAjO"
    )
    payload = youtube(
        body=[
            {"kind": "paragraph", "text": "The gorilla was found in Gabon."},
            {"kind": "paragraph", "text": said},
        ]
    )
    facts = build_facts(version("youtube", payload))
    assert [block.text for block in facts.body] == ["The gorilla was found in Gabon."]
    assert [(edit.kind, edit.text) for edit in facts.body_edits] == [("promo", said)]


def test_a_podcast_plug_is_dropped() -> None:
    """The one sentence a video description ends with to send the reader elsewhere."""
    said = "Hear more about it on Explain It To Me, wherever you get your podcasts."
    payload = youtube(body=[{"kind": "paragraph", "text": said}])
    assert build_facts(version("youtube", payload)).body == []


def test_a_prose_paragraph_that_mentions_a_podcast_stays() -> None:
    """Negative control: a guest is a podcast host, and the paragraph is the story."""
    said = (
        "Rachelle Hampton is a writer and a co-owner at the magazine, and the host of a podcast "
        "of anonymous listener-submitted stories about everyday drama, which she says is the "
        "most interesting work she has done in years and the reason she left her last job."
    )
    payload = rss(body=[{"kind": "paragraph", "text": said}])
    facts = build_facts(version("rss", payload))
    assert [block.text for block in facts.body] == [said]
    assert facts.body_edits == []


def test_a_paragraph_of_bare_links_is_dropped_and_recorded() -> None:
    """A line of store links is a way out of the article, not a paragraph of it."""
    said = (
        "Apple App Store: https://apps.apple.com/us/app/vox-news-video-podcasts/id6760492732 "
        "Google Play Store: https://play.google.com/store/apps/details?id=com.voxmedia.vox"
    )
    payload = youtube(
        body=[
            {"kind": "paragraph", "text": "The app brings the work together."},
            {"kind": "paragraph", "text": said},
        ]
    )
    facts = build_facts(version("youtube", payload))
    assert [block.text for block in facts.body] == ["The app brings the work together."]
    assert [(edit.kind, edit.text) for edit in facts.body_edits] == [("links", said)]


def test_a_prose_paragraph_with_a_link_at_its_end_stays() -> None:
    """Negative control: a paragraph is prose when it says something besides the address."""
    said = (
        "The board met on Tuesday and agreed to add the sailing after the ferry company "
        "published its timetable, which you can read here: https://harbournotes.example/tt"
    )
    payload = rss(body=[{"kind": "paragraph", "text": said}])
    facts = build_facts(version("rss", payload))
    assert [block.text for block in facts.body] == [said]
    assert facts.body_edits == []


# --- Kind, series and episode (rule 2) ----------------------------------------


def test_an_anilist_episode_is_an_episode() -> None:
    facts = build_facts(version("anilist", anilist()))
    assert (facts.kind, facts.series, facts.series_id, facts.episode, facts.of) == (
        "episode",
        "Frieren",
        "anilist:154587",
        5,
        28,
    )


def test_the_episode_total_may_be_unstated() -> None:
    payload = anilist(summary="Episode 5 aired Mon 10 Nov · 18:00.")
    facts = build_facts(version("anilist", payload))
    assert (facts.episode, facts.of) == (5, None)


def test_a_media_entry_with_no_episode_number_is_an_article() -> None:
    """Negative control: a trending title has no episode, so it states none."""
    payload = anilist(
        title="Frieren", url="https://anilist.co/anime/154587", summary="Trending anime on AniList."
    )
    facts = build_facts(version("anilist", payload))
    assert (facts.kind, facts.episode, facts.of) == ("article", None, None)


def test_an_episode_number_is_read_from_the_url_before_the_title() -> None:
    """Structured first: the address says episode 6, the title still says 5."""
    payload = anilist(url="https://anilist.co/anime/154587?episode=6")
    assert build_facts(version("anilist", payload)).episode == 6


def test_a_title_suffix_alone_cannot_make_a_series_id() -> None:
    """Negative control: a favourite names an id, and the title states none."""
    payload = anilist(url="https://anilist.co/user/ana/animelist?coming=2026-11-13")
    facts = build_facts(version("anilist", payload))
    assert (facts.kind, facts.series_id) == ("article", None)


def test_an_anilist_listing_states_the_outlet_because_it_names_no_maker() -> None:
    payload = anilist(
        title="Coming up on your list",
        url="https://anilist.co/user/ana/animelist?coming=2026-11-13",
        summary="2 episodes air in the next 7 days.",
        body=[{"kind": "list", "ordered": False, "items": ["Frieren, episode 6"]}],
    )
    facts = build_facts(version("anilist", payload))
    assert (facts.kind, facts.creator.name) == ("article", "BBC News")


def test_a_video_is_a_video_and_a_feed_item_is_an_article() -> None:
    assert build_facts(version("youtube", youtube())).kind == "video"
    assert build_facts(version("rss", rss())).kind == "article"


# --- Pictures (rule 6) --------------------------------------------------------


def test_a_cdn_url_states_the_pixel_size() -> None:
    facts = build_facts(version("substack", substack()))
    assert facts.picture is not None
    assert (facts.picture.px_w, facts.picture.px_h, facts.picture.aspect) == (1200, 630, "40:21")


def test_a_picture_with_no_stated_size_has_none() -> None:
    """Negative control: 0 of 17 RSS lead pictures state a size in the store."""
    facts = build_facts(version("rss", rss()))
    assert facts.picture is not None
    assert (facts.picture.url, facts.picture.px_w, facts.picture.px_h) == (
        "https://ichef.bbci.co.uk/news/240/cpsprodpb/abc.jpg",
        None,
        None,
    )


def test_a_body_picture_is_a_picture_of_its_own() -> None:
    facts = build_facts(version("rss", rss()))
    block = next(block for block in facts.body if block.kind == "image")
    assert block.picture is not None
    assert block.picture.url == "https://ichef.bbci.co.uk/news/800/cpsprodpb/abc.jpg"


def test_a_video_still_is_derived_in_the_sixteen_by_nine_form() -> None:
    """The API states hqdefault: 480x360 with black bars; the derived form is 16:9.

    The builder refuses this frame as story art (the play triangle and duration badge are
    printed into it); the derivation still holds for a caller that needs the source's shape.
    See `test_curated_facts_source_chrome.py`.
    """
    payload = youtube()
    still = video_still(payload, payload["video"])
    assert still is not None
    assert still.url == "https://i1.ytimg.com/vi/abc123/mqdefault.jpg"  # keeps the payload's host
    assert (still.px_w, still.px_h, still.aspect) == (320, 180, "16:9")
    assert still.kind == "video still"


def test_a_stated_sixteen_by_nine_thumbnail_is_not_rebuilt() -> None:
    """Negative control: a 16:9 payload still is not rebuilt by the derivation."""
    payload = youtube(
        image={
            "url": "https://i.ytimg.com/vi/abc123/maxresdefault.jpg",
            "width": 1280,
            "height": 720,
        }
    )
    still = video_still(payload, payload["video"])
    assert still is not None
    assert (still.url, still.px_w) == ("https://i.ytimg.com/vi/abc123/maxresdefault.jpg", 1280)


def test_a_picture_states_no_kind_the_source_never_gave() -> None:
    """Only a video names its picture: `thumbnails` is the source's own word."""
    facts = build_facts(version("rss", rss()))
    assert facts.picture is not None
    assert facts.picture.kind is None


def test_a_picture_carries_no_colour_because_nothing_computed_one() -> None:
    facts = build_facts(version("substack", substack()))
    assert facts.picture is not None
    assert (facts.picture.colour, facts.picture.label) == (None, None)


def test_picture_is_none_when_the_source_states_none() -> None:
    payload = substack(image=None)
    assert build_facts(version("substack", payload)).picture is None


# --- Time, language and the contract -----------------------------------------


def test_a_date_is_the_instant_the_source_published() -> None:
    facts = build_facts(version("rss", rss()))
    assert facts.when is not None
    assert (facts.when.at, facts.when.kind) == (AT, "published")


def test_an_item_with_no_date_states_none() -> None:
    assert build_facts(version("anilist", anilist(), published_at=None)).when is None


def test_language_is_stated_only_when_the_source_states_it() -> None:
    assert build_facts(version("rss", rss())).language is None
    facts = build_facts(
        version("youtube", youtube(video={"id": "abc123", "default_language": "ja"}))
    )
    assert facts.language == "ja"


def test_every_fact_names_the_version_it_came_from() -> None:
    facts = build_facts(version("rss", rss(), item_id="i9", version_id="v9", source_id="src9"))
    assert (facts.item_id, facts.version_id, facts.source_id) == ("i9", "v9", "src9")
    # Facts-keep (23 Nov 2026): ADR-0097 shape facts are a contract shape change, so the
    # curated schema version rises to 4 (AGENTS.md: the schema version rises with the shape).
    assert facts.schema_version == SCHEMA_VERSION


def test_a_deck_prints_and_the_body_starts_after_it() -> None:
    """The first paragraph is the summary 23 of 27 times, so the deck prints and the copy
    does not say it again (the mixed mockup's rule; DK0402 round 7)."""
    printed = build_facts(version("rss", rss()))
    assert printed.deck == STANDFIRST
    assert printed.body[0].text != printed.deck
    payload = substack(
        summary="A standfirst the body never repeats, and its own copy starts elsewhere."
    )
    kept = build_facts(version("substack", payload))
    assert kept.deck == payload["summary"]
    assert kept.body[0].text.startswith("The harbour")


def test_the_built_facts_are_a_contract_model() -> None:
    facts = build_facts(version("substack", substack()))
    assert isinstance(facts, ItemFacts)
    assert isinstance(facts.picture, Picture)
