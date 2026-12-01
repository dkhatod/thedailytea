"""The page's furniture that a reader meets as a truncated cut (TASK-DK0463).

Breaks' eye test (TASK-DK0453) found that every preview cut which read as truncation stood
in front of a block the *page* printed, not the writer: a byline widget, an app promo, a
speaker-bio panel, a week's rundown one paragraph per line. On the open corpus the rules
that existed caught none of them. Each shape here is synthetic, taken from the classes
mined over the open corpus; no source text is copied. Every rule has a preserve case where
the same shape is the writer's own words.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.facts import BodyEdit
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.body_chrome import (
    byline_close_line,
    credit_line,
    name_line,
    not_text,
    person_panel,
    rundown_line,
)

AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)
STORY = "The council approved the budget after a long debate in the old town hall."
MORE = "The mayor said the vote would be published on Tuesday morning."
#: A deck the M2 rule keeps: twelve words or more, and nothing the title or opening says.
STANDFIRST = "A different standfirst about the vote, and what the chamber said before it opened."


def version(
    body: list[dict],
    *,
    summary: str = STANDFIRST,
    url: str = "https://news.example.test/council-vote",
) -> StoredVersion:
    payload: dict[str, object] = {
        "title": "A council vote",
        "url": url,
        "author": "Ana Ruiz",
        "summary": summary,
        "body": body,
    }
    return StoredVersion(
        item_id="panels-1",
        version_id="panels-v1",
        source_id="news",
        plugin_id="rss",
        type="article",
        payload=payload,
        title="A council vote",
        url=url,
        published_at=AT,
        outlet="News",
    )


def text_of(facts: object) -> list[str]:
    return [block.text or " ".join(block.items) for block in facts.body]  # type: ignore[attr-defined]


def kinds_of(facts: object) -> list[str]:
    return [block.kind for block in facts.body]  # type: ignore[attr-defined]


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


# --- the byline widget -----------------------------------------------------------


def test_a_byline_widget_is_removed_with_an_edit() -> None:
    widget = "by Jess WeatherbedClose"
    facts = build_facts(version([paragraph(STORY), paragraph(widget), paragraph(MORE)]))
    assert widget not in text_of(facts)
    assert BodyEdit(kind="chrome", text=widget) in facts.body_edits


def test_a_byline_of_a_writer_named_close_is_kept() -> None:
    byline = "by Ruth Close"
    facts = build_facts(version([paragraph(STORY), paragraph(byline), paragraph(MORE)]))
    assert byline in text_of(facts)
    assert not facts.body_edits


def test_a_sentence_that_ends_in_close_is_kept() -> None:
    line = "The shop on the corner is close to the station."
    facts = build_facts(version([paragraph(STORY), paragraph(line), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not facts.body_edits


def test_the_rule_reads_the_weld_and_not_the_word_close() -> None:
    assert byline_close_line("by Jess WeatherbedClose")
    assert byline_close_line("By Andrew LiszewskiClose")
    assert not byline_close_line("by Ruth Close")
    assert not byline_close_line("Florence Close is a reporter at the paper.")


# --- the app promo ---------------------------------------------------------------


def test_an_app_promo_before_a_headline_is_removed_with_an_edit() -> None:
    promo = "Download the Harbour App Politics 3 min read"
    facts = build_facts(
        version(
            [
                paragraph(promo),
                {"kind": "heading", "level": 2, "text": "A council vote"},
                paragraph(STORY),
                paragraph(MORE),
            ]
        )
    )
    assert promo not in text_of(facts)
    assert BodyEdit(kind="promo", text=promo) in facts.body_edits


def test_a_qr_code_install_line_is_removed_with_an_edit() -> None:
    line = "Scan the QR code to download the Harbour app on Google Play."
    facts = build_facts(version([paragraph(line), paragraph(STORY), paragraph(MORE)]))
    assert line not in text_of(facts)
    assert BodyEdit(kind="promo", text=line) in facts.body_edits


def test_an_instruction_to_download_a_report_is_kept() -> None:
    line = "Download the report and read the appendix before the hearing."
    facts = build_facts(version([paragraph(line), paragraph(STORY), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not facts.body_edits


def test_a_paragraph_about_an_app_launch_is_kept() -> None:
    line = (
        "The app is now available for download, and enrollment starts today, with the council "
        "looking for up to 200,000 households to take part. Participants over 21 must bring a "
        "proof of address and a phone that can run the software."
    )
    facts = build_facts(version([paragraph(line), paragraph(STORY), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not facts.body_edits


# --- the person panel ------------------------------------------------------------


def test_a_speaker_panel_is_removed_line_by_line() -> None:
    lines = [
        "Rumman Chowdhury - former science envoy for AI and chief executive of Humane",
        "Tabitha Goldstaub - co-founder of LichenAI and former chair of the AI council",
        "Lara Lewington - technology journalist",
    ]
    facts = build_facts(
        version([paragraph(STORY), *[paragraph(line) for line in lines], paragraph(MORE)])
    )
    for line in lines:
        assert line not in text_of(facts)
        assert BodyEdit(kind="chrome", text=line) in facts.body_edits


def test_one_credit_line_alone_is_kept() -> None:
    line = "Rumman Chowdhury - former science envoy for AI and chief executive of Humane"
    facts = build_facts(version([paragraph(STORY), paragraph(line), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not facts.body_edits


def test_the_author_box_the_page_split_in_two_is_removed() -> None:
    name = "Jess Weatherbed"
    bio = (
        "is a news writer focused on creative industries, computing, and internet culture. "
        "Jess started her career at a hardware magazine, covering noise-cancelling headphones."
    )
    widget = "by Jess WeatherbedClose"
    facts = build_facts(
        version(
            [
                paragraph(STORY),
                paragraph(widget),
                paragraph(name),
                paragraph(bio),
                paragraph(MORE),
            ]
        )
    )
    assert name not in text_of(facts)
    assert bio not in text_of(facts)
    assert BodyEdit(kind="chrome", text=name) in facts.body_edits
    assert BodyEdit(kind="chrome", text=bio) in facts.body_edits


def test_a_name_line_on_its_own_is_kept() -> None:
    facts = build_facts(version([paragraph(STORY), paragraph("Ana Ruiz"), paragraph(MORE)]))
    assert "Ana Ruiz" in text_of(facts)
    assert not facts.body_edits


def test_a_bio_that_opens_with_a_capital_is_kept() -> None:
    line = "The writer is a news reporter for the paper and lives by the harbour."
    facts = build_facts(version([paragraph(STORY), paragraph(line), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not facts.body_edits


def test_a_bio_fragment_after_a_code_block_is_kept() -> None:
    facts = build_facts(
        version(
            [
                paragraph(STORY),
                {"kind": "code", "text": "WINUDF.VXD"},
                paragraph("is a file system driver for Windows 95 with long names."),
                paragraph(MORE),
            ]
        )
    )
    assert "is a file system driver for Windows 95 with long names." in text_of(facts)


def test_the_panel_rules_read_a_neighbour() -> None:
    assert credit_line("Lara Lewington - technology journalist")
    assert not credit_line("Tesla is inviting people to buy one — but read the fine print")
    assert name_line("Jess Weatherbed")
    assert not name_line("Jess Weatherbed is a writer.")
    assert person_panel("Jess Weatherbed", "is a news writer focused on the industry.")


# --- the rundown ------------------------------------------------------------------


def test_a_rundown_becomes_one_list_and_loses_no_word() -> None:
    rows = [
        "Friday \u2192 HBO, A24 Collab On \u201980s IP, PAR\u2019s Next Movie Buy",
        "Thursday → HBO MAX Enters David E. Kelley Biz, NETFLIX Launches Instadocs",
        "Wednesday → NETFLIX Gets Biggest Doc Viewership In Years",
    ]
    facts = build_facts(
        version([paragraph(STORY), *[paragraph(row) for row in rows], paragraph(MORE)])
    )
    lists = [block for block in facts.body if block.kind == "list"]
    assert len(lists) == 1
    assert lists[0].items == rows
    printed = "\n".join(text_of(facts))
    for row in rows:
        assert row in printed
    assert not facts.body_edits
    assert sum(block.words or 0 for block in facts.body) >= sum(len(row.split()) for row in rows)


def test_a_single_day_line_stays_a_paragraph() -> None:
    row = "Friday \u2192 HBO, A24 Collab On \u201980s IP, PAR\u2019s Next Movie Buy"
    facts = build_facts(version([paragraph(STORY), paragraph(row), paragraph(MORE)]))
    assert "list" not in kinds_of(facts)
    assert row in text_of(facts)


def test_a_sentence_that_opens_with_a_weekday_is_kept() -> None:
    line = "Monday morning began with a call from the harbour master."
    facts = build_facts(version([paragraph(STORY), paragraph(line), paragraph(MORE)]))
    assert line in text_of(facts)
    assert kinds_of(facts).count("paragraph") == 3
    assert not rundown_line(line)


# --- not text ---------------------------------------------------------------------


def test_a_body_of_bytes_is_refused_with_an_edit() -> None:
    bytes_line = " ".join(["6L\u253c\u253c\u253cFX\u01d6\u253c\u253c{7D\u253c\u253cm\u253cI"] * 120)
    blocked = [paragraph(bytes_line)]
    facts = build_facts(version([*blocked, paragraph(STORY)]))
    assert bytes_line not in text_of(facts)
    assert BodyEdit(kind="source_chrome", text=bytes_line) in facts.body_edits
    assert not_text(bytes_line) is not None
    assert text_of(facts) == [STORY]


def test_a_short_line_of_symbols_is_kept() -> None:
    line = "3? No, +, ++"
    facts = build_facts(version([paragraph(STORY), paragraph(line), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not_text(line) is None


def test_a_body_in_another_script_is_kept() -> None:
    # Another script's own punctuation is the point here, so the escapes stay escaped.
    line = " ".join(
        f"\u7b2c{number}\u6bb5\uff1a\u5e02\u8bae\u4f1a\u4eca\u5929"
        f"\u4e0b\u5348\u8ba8\u8bba\u4e86\u9884\u7b97\u6848\uff0c"
        f"\u5e76\u542c\u53d6\u4e86{number}\u4f4d\u5c45\u6c11\u7684"
        f"\u53d1\u8a00\u3002"
        for number in range(1, 41)
    )
    facts = build_facts(version([paragraph(line), paragraph(STORY)]))
    assert line in text_of(facts)
    assert not_text(line) is None


def test_the_not_text_reason_states_what_it_measured() -> None:
    reason = not_text(" ".join(["6L\u253c\u253c\u253cFX\u01d6{7D\u253c"] * 120))
    assert reason is not None
    assert reason["code"] == "mostly_non_language"
    assert reason["params"]["letters"] < 0.6
    assert reason["params"]["words"] >= 100


# --- the page dateline and the sentences that resemble one ------------------------


def test_a_page_dateline_is_removed_with_an_edit() -> None:
    stamp = "Nov 16, 2026, 11:00 AM UTC"
    facts = build_facts(version([paragraph(STORY), paragraph(stamp), paragraph(MORE)]))
    assert stamp not in text_of(facts)
    assert BodyEdit(kind="chrome", text=stamp) in facts.body_edits


def test_a_sentence_carrying_a_date_and_a_time_is_kept() -> None:
    line = (
        "The hearing resumes Nov 16, 2026, 11:00 AM in the old town hall, where the council "
        "will hear the harbour master's report."
    )
    facts = build_facts(version([paragraph(STORY), paragraph(line), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not facts.body_edits


# --- the preserve set the brief names: a genuine sentence is never deleted --------


def test_a_short_paragraph_poem_keeps_every_word() -> None:
    poem = [
        "I have eaten",
        "the plums",
        "that were in",
        "the icebox",
        "and which",
        "you were probably",
        "saving",
        "for breakfast",
    ]
    facts = build_facts(
        version([paragraph(STORY), *[paragraph(line) for line in poem], paragraph(MORE)])
    )
    printed = " ".join(text_of(facts))
    for line in poem:
        assert line in printed
    assert not facts.body_edits


def test_a_qa_interview_keeps_every_word() -> None:
    turns = [
        "Q: How did the vote go?",
        "A: It went better than we expected.",
        "Q: What happens next?",
        "A: The budget takes effect in January.",
    ]
    facts = build_facts(
        version([paragraph(STORY), *[paragraph(line) for line in turns], paragraph(MORE)])
    )
    printed = " ".join(text_of(facts))
    for line in turns:
        assert line in printed
    assert not facts.body_edits


def test_a_recipe_step_keeps_every_word() -> None:
    steps = [
        "1. Heat the oven to 180 degrees.",
        "2. Fold the sugar into the butter.",
        "3. Bake for twenty minutes.",
    ]
    facts = build_facts(
        version([paragraph(STORY), *[paragraph(line) for line in steps], paragraph(MORE)])
    )
    printed = " ".join(text_of(facts))
    for line in steps:
        assert line.split(". ", 1)[-1].rstrip(".") in printed
    assert "list" in kinds_of(facts)
    assert not facts.body_edits


def test_a_genuine_one_line_paragraph_is_kept() -> None:
    line = "So I cleared it."
    facts = build_facts(version([paragraph(STORY), paragraph(line), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not facts.body_edits


def test_no_rule_removes_a_block_that_reads_as_prose() -> None:
    lines = [
        "The harbour board met on Thursday and voted to dredge the channel.",
        "Its chair, Ana Ruiz, said the work would begin in the spring.",
        "Residents have asked for a footpath beside the new quay.",
        "The board will publish the plan on its website.",
    ]
    facts = build_facts(version([paragraph(line) for line in lines]))
    assert text_of(facts) == lines
    assert not facts.body_edits


def test_no_removal_cuts_a_sentence_in_half() -> None:
    """A removal is a whole block: no printed block may begin mid-sentence because of it."""
    facts = build_facts(
        version(
            [
                paragraph(STORY),
                paragraph("by Jess WeatherbedClose"),
                paragraph("Download the Harbour App Politics 3 min read"),
                paragraph(MORE),
            ]
        )
    )
    assert text_of(facts) == [STORY, MORE]
    assert {edit.kind for edit in facts.body_edits} == {"chrome", "promo"}


def test_a_name_and_a_bio_alone_in_the_article_are_kept() -> None:
    """The owner's ruling: mid-article, a name and a role are the article's own words.

    Only a pair that stands inside the page's module (a chrome removal beside it) or at
    the body's tail is the author box.
    """
    name = "Ana Ruiz"
    bio = "is a reporter at the paper, and she covers the harbour every week."
    facts = build_facts(
        version(
            [
                paragraph(STORY),
                paragraph(name),
                paragraph(bio),
                paragraph(MORE),
                paragraph("The board will meet again in the spring."),
            ]
        )
    )
    assert name in text_of(facts)
    assert bio in text_of(facts)
    assert not facts.body_edits


def test_a_real_sentence_that_starts_with_a_name_and_is_a_is_kept() -> None:
    line = "Ana Ruiz is a reporter at the paper and has covered the harbour for years."
    facts = build_facts(version([paragraph(STORY), paragraph(line), paragraph(MORE)]))
    assert line in text_of(facts)
    assert not facts.body_edits


def test_the_author_box_at_the_body_s_tail_is_removed() -> None:
    name = "Jess Weatherbed"
    bio = "is a news writer focused on creative industries and internet culture."
    facts = build_facts(
        version([paragraph(STORY), paragraph(MORE), paragraph(name), paragraph(bio)])
    )
    assert name not in text_of(facts)
    assert bio not in text_of(facts)
