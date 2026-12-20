"""Four rules the mixed mockup proved a sub-editor needs (DK0402, round 7).

Every case below is real material from `harness-local/corpus/real/live-2026-11-16.json`:

1. a title that repeats its outlet ("Is the AI party over… | BBC News", source
   "YouTube BBCNews") or ends in hashtags;
2. a body whose first paragraph says the deck again ("Audrey Hobert: The Art of
   Observation", "Against Against Handover");
3. a source that prints as "hnrss" or "theverge" instead of the publisher's own name;
4. a picture ingest could not fetch, which the page must not draw a box for.

At HEAD none of the four facts exists (`grep -c "source_name\\|dedeck\\|missing"
backend/app/curated/contracts/facts.py` at fe6d6755 is 0).
"""

from __future__ import annotations

import pytest

from app.curated.facts import build_facts
from app.curated.facts.adapter_types import StoredVersion
from app.curated.facts.body import cleaned
from app.curated.facts.body_summary import dedeck
from app.curated.facts.pictures import sized
from app.curated.facts.titles import same_display_name, trim_title


def version(
    payload: dict,
    *,
    title: str,
    outlet: str | None = None,
    source_id: str = "src",
    stated_name: str | None = None,
) -> StoredVersion:
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id=source_id,
        plugin_id="rss",
        type="article",
        payload={"author": "A Writer", **payload},
        title=title,
        url="https://example.test/a",
        outlet=outlet,
        stated_name=stated_name,
    )


# --- 1. the title's trailing outlet segment ---------------------------------------------


def test_a_trailing_outlet_segment_goes() -> None:
    title, edits = trim_title(
        "Is the AI party over after a week from hell? | BBC News", source="YouTube BBCNews"
    )
    assert title == "Is the AI party over after a week from hell?"
    assert [edit.kind for edit in edits] == ["outlet"]


def test_a_slug_and_a_masthead_are_one_outlet() -> None:
    title, _ = trim_title(
        "Tesla is inviting people to buy a Cybercab | The Verge", outlet="theverge"
    )
    assert title == "Tesla is inviting people to buy a Cybercab"
    assert same_display_name("The Verge", "theverge") is True


def test_a_segment_that_is_not_the_outlet_stays() -> None:
    title, edits = trim_title("Part 2 | Lantern Season", outlet="theverge")
    assert title == "Part 2 | Lantern Season" and edits == ()


def test_trailing_hashtags_go() -> None:
    title, edits = trim_title(
        "How do computer servers work? #Microsoft #BBCNews", source="YouTube BBCNews"
    )
    assert title == "How do computer servers work?"
    assert [edit.kind for edit in edits] == ["hashtags"]


def test_a_real_title_with_a_dash_is_not_trimmed() -> None:
    title = "Winudf \u2013 DVD / BluRay driver for DOS, Windows 1.x \u2013 3x / 95 / 98 / ME"
    assert trim_title(title, source="hnrss")[0] == title


# --- 2. the excerpt starts after the deck ------------------------------------------------


def test_a_paragraph_that_is_only_the_deck_goes() -> None:
    said = "The harbour board met on Tuesday."
    raw = [{"kind": "paragraph", "text": said}, {"kind": "paragraph", "text": "Copy."}]
    blocks = cleaned(raw).blocks
    assert [block.text for block in dedeck(blocks, said)] == ["Copy."]


def test_a_deck_the_body_never_repeats_is_kept() -> None:
    blocks = cleaned([{"kind": "paragraph", "text": "Other words entirely."}]).blocks
    assert [block.text for block in dedeck(blocks, "A standfirst")] == ["Other words entirely."]


def test_a_picture_before_the_repeated_paragraph_does_not_hide_it() -> None:
    said = "The harbour board met on Tuesday."
    raw = [
        {"kind": "image", "url": "https://cdn.test/picture.jpg", "alt": ""},
        {"kind": "paragraph", "text": said},
        {"kind": "paragraph", "text": "Copy."},
    ]
    blocks = cleaned(raw).blocks
    rest = dedeck(blocks, said)
    assert [block.kind for block in rest] == ["image", "paragraph"]
    assert rest[-1].text == "Copy."


def test_a_picture_before_an_unrepeated_paragraph_keeps_it() -> None:
    raw = [
        {"kind": "image", "url": "https://cdn.test/picture.jpg", "alt": ""},
        {"kind": "paragraph", "text": "Copy."},
    ]
    blocks = cleaned(raw).blocks
    assert [block.text for block in dedeck(blocks, "A standfirst")] == ["", "Copy."]


def test_the_builder_drops_a_paragraph_repeated_after_a_picture() -> None:
    said = "The harbour board met on Tuesday and agreed the new sailing waits for spring."
    facts = build_facts(
        version(
            {
                "summary": said,
                "body": [
                    {"kind": "image", "url": "https://cdn.test/picture.jpg", "alt": ""},
                    {"kind": "paragraph", "text": said},
                    {"kind": "paragraph", "text": "Copy."},
                ],
                "image": {"url": "https://cdn.test/lead.jpg", "alt": ""},
            },
            title="T",
        )
    )
    assert facts.deck == said
    assert [block.text for block in facts.body if block.text] == ["Copy."]


# --- 3. the source's own name -----------------------------------------------------------


def test_a_source_name_the_plugin_states_is_the_fact() -> None:
    body = [{"kind": "paragraph", "text": "Copy."}]
    facts = build_facts(version({"source_name": "BBC News", "body": body}, title="T"))
    assert facts.source_name == "BBC News"


def test_without_a_stated_name_the_url_domain_is_used() -> None:
    facts = build_facts(
        version({"body": [{"kind": "paragraph", "text": "Copy."}]}, title="T", outlet="hnrss")
    )
    assert facts.source_name == "example.test"
    assert facts.source_name_kind == "domain"


# --- 4. a picture that could not be fetched carries a mark ------------------------------


def test_a_missing_picture_says_so() -> None:
    """ADR-0094 amendment 02 §2: one refusal code, and the reason says which absence it is.

    Restated at gate 23. This case asked for a second signal — a picture that states no
    size is *not* missing. The accepted amendment settles it the other way: a frame the
    page cannot draw keeps the code `missing_file` whether the file is gone or nobody has
    decoded it, and `measured` plus `unmeasured_reason` are what tell the two apart. So
    the fact a reader reads is `measured`, and the reason is stated only where the
    caller knows one.
    """
    gone = sized(url="https://cdn.test/a.jpg", missing=True, unmeasured_reason="absent")
    assert gone is not None
    assert gone.facts.affordance.refusal == "missing_file"
    assert gone.facts.affordance.measured is False
    assert gone.facts.affordance.unmeasured_reason == "absent"

    undecoded = sized(url="https://cdn.test/b.jpg")
    assert undecoded is not None, "the address is still a picture the page may print"
    assert undecoded.facts.affordance.refusal == "missing_file", "no number, one code"
    assert undecoded.facts.affordance.measured is False
    assert undecoded.facts.affordance.unmeasured_reason is None, "no reason invented here"


def test_a_missing_picture_reaches_the_facts() -> None:
    facts = build_facts(
        version(
            {
                "body": [
                    {"kind": "paragraph", "text": "Copy."},
                    {"kind": "image", "url": "https://cdn.test/gone.jpg", "missing": True},
                ]
            },
            title="T",
        )
    )
    pictures = [block.picture for block in facts.body if block.kind == "image"]
    assert pictures and pictures[0] is not None and pictures[0].missing is True
    assert facts.body[1].kind == "image", "the mark is stated; flow decides whether to draw"


@pytest.mark.parametrize("name", ["theverge", "pewdiepie", "astralcodexten", "hnrss", "feeds"])
def test_no_site_name_is_written_in_the_rules(name: str) -> None:
    """The rules read a name from the record; none of these labels appears in the module."""
    from pathlib import Path

    rules = Path(__file__).resolve().parents[1] / "app" / "curated" / "facts" / "titles.py"
    source = rules.read_text().casefold()
    assert name not in source


# --- (a) a headline keeps no sentence full stop -----------------------------------------


@pytest.mark.parametrize(
    ("title", "kept"),
    [
        (
            "SpaceX catches part of Starship rocket on return to Earth.",
            "SpaceX catches part of Starship rocket on return to Earth",
        ),
        ("Is the AI party over?", "Is the AI party over?"),
        ("Wait!", "Wait!"),
        ("And then\u2026", "And then\u2026"),
        ("He lives in the U.S.", "He lives in the U.S."),
        ("Huang joins Nvidia Inc.", "Huang joins Nvidia Inc."),
    ],
)
def test_a_headline_keeps_no_sentence_full_stop(title: str, kept: str) -> None:
    trimmed, edits = trim_title(title)
    assert trimmed == kept
    assert [edit.kind for edit in edits] == (["stop"] if trimmed != title else [])


# --- (b) a programme of the same organisation is the outlet -----------------------------


def test_a_programme_of_the_same_organisation_is_the_outlet() -> None:
    """The channel states "BBC News" and prints "BBC Radical": both name one organisation."""
    title, edits = trim_title(
        "Does climate activism need violence? | BBC Radical",
        source="BBC News",
        siblings=("YouTube Vox", "YouTube BBC News"),
    )
    assert title == "Does climate activism need violence?"
    assert [edit.kind for edit in edits] == ["outlet"]


def test_a_programme_of_another_organisation_stays() -> None:
    title, edits = trim_title(
        "How to fight dictators and tech CEOs | The Gray Area",
        source="BBC News",
        siblings=("YouTube Vox",),
    )
    assert title.endswith("| The Gray Area") and edits == ()


# --- 5. the publisher's name, never a domain (F1, 23 November 2026) ----------------------


def test_the_source_row_stated_name_is_the_printed_publisher() -> None:
    """A source learned its feed title; an old item version still prints it."""
    facts = build_facts(version({"body": []}, title="T", stated_name="BBC News"))
    assert facts.source_name == "BBC News"
    assert facts.source_name_kind == "stated"


def test_the_plugin_label_is_the_last_publisher_and_a_domain_is_never_one() -> None:
    """AniList is its own publisher; a bare URL domain is not a name a page prints."""
    anilist = StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src-anilist",
        plugin_id="anilist",
        type="article",
        payload={"title": "T", "url": "https://anilist.co/anime/1"},
        title="T",
        url="https://anilist.co/anime/1",
        outlet="AniList dhawk",
    )
    facts = build_facts(anilist)
    assert (facts.source_name, facts.source_name_kind) == ("AniList", "label")
