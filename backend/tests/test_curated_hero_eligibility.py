"""Hero eligibility: refused art and transcripts never take a hero slot.

The real 28 November reel carried a Chess.com promo, an Ars brand mark and an Apple TV
stock logo as heroes, and printed a podcast transcript as a two-page long read. These
tests start from those facts and end at the consuming paths: the lead cascade, the
feature selector, the long-read record and the rundown reason the reader sees.
"""

from __future__ import annotations

from app.curated.contracts.facts import (
    BodyBlock,
    ItemFacts,
    can_dominate,
    recorded_refusal,
    refusal_of,
)
from app.curated.contracts.picture_facts import facts_for
from app.curated.editor.eligibility import eligibility_of
from app.curated.editor.longread import long_read_reason, long_reads
from app.curated.editor.order import eligible_leads
from app.curated.editor.types import Placement
from app.curated.facts import StoredVersion, build_facts
from tests.curated_editor_fixtures import edit, edition, facts, legacy_picture
from tests.test_curated_editor_corpus import requires_corpus

CHESS = (
    "https://platform.theverge.com/wp-content/uploads/sites/2/2026/11/"
    "classic-games-home-page-trimmed.jpeg?quality=90&strip=all&w=2400"
)
ARS = "https://cdn.arstechnica.net/wp-content/uploads/2026/11/ars-petri-dish-640x360.jpg"
APPLE = (
    "https://platform.theverge.com/wp-content/uploads/sites/2/2025/11/"
    "STK069_APPLE_TV_C.jpg?quality=90&strip=all&w=2400"
)
PHOTO = "https://cdn.arstechnica.net/wp-content/uploads/2026/09/epb.jpg"


def _stored(url: str) -> StoredVersion:
    """One stored version with the real address and no manufactured measurement."""
    return StoredVersion(
        item_id="chrome",
        version_id="chrome@1",
        source_id="theverge",
        plugin_id="rss",
        type="article",
        title="A story with one picture",
        url="https://news.example.test/story",
        outlet="Test outlet",
        payload={
            "title": "A story with one picture",
            "url": "https://news.example.test/story",
            "author": "Ana Ruiz",
            "image": {"url": url},
            "body": [{"kind": "paragraph", "text": "The council approved the budget."}],
        },
    )


def _chrome_fact() -> ItemFacts:
    """A hand-built item whose picture carries the refusal the classifier recorded."""
    picture = legacy_picture(url=CHESS, px_w=1600, px_h=1000)
    refused = picture.model_copy(update={"facts": facts_for(url=CHESS, refusal="source_chrome")})
    return facts("chrome", minutes=1, picture=True).model_copy(update={"picture": refused})


def _transcript(item_id: str = "pod", words: int = 1500) -> ItemFacts:
    """A long podcast transcript: a listen cue, speaker turns and question/answer pairs."""
    one = facts(item_id, words=1, minutes=20, creator="Podcast Host")
    body = [
        BodyBlock(
            kind="paragraph",
            text="Listen on Apple Podcasts or wherever you get podcasts.",
            words=300,
        ),
        BodyBlock(kind="paragraph", text="Alex: What changed in the studio this year?", words=300),
        BodyBlock(
            kind="paragraph",
            text="Sam: We replaced every microphone with a smaller one, and the sound improved.",
            words=300,
        ),
        BodyBlock(kind="paragraph", text="Alex: Did the audience notice?", words=300),
        BodyBlock(kind="paragraph", text="Sam: Yes, they wrote to us the same week.", words=300),
    ]
    return one.model_copy(
        update={
            "title": "Can Anthropic afford to put safety first?",
            "deck": "A full conversation from the show.",
            "body": body,
            "text_extent": "full",
            "when": None,
        }
    )


def _interview(item_id: str = "news") -> ItemFacts:
    """A written interview with one quotation: the legitimate case that must still run."""
    one = facts(item_id, words=1500, minutes=8)
    body = [
        BodyBlock(kind="paragraph", text=" ".join(["word"] * 1498), words=1498),
        BodyBlock(
            kind="paragraph",
            text="The minister said the scheme would continue after the next review.",
            words=2,
        ),
    ]
    return one.model_copy(update={"title": "The minister on the budget", "body": body})


def test_the_three_real_hero_pictures_are_refused_in_built_facts() -> None:
    """The consuming boundary drops chrome so ingest can promote the story's own art."""
    for url in (CHESS, ARS, APPLE):
        item = build_facts(_stored(url))
        assert item.picture is None, url
        assert any(edit.kind == "source_chrome" and edit.text == url for edit in item.body_edits)
        assert recorded_refusal(item) == "source_chrome", url


def test_a_real_photograph_stays_a_work_of_art() -> None:
    """The name families must not swallow a real picture from the same publisher.

    Restated at gate 23. The case read `refusal_of(…) is None`, and that is not what it is
    about: ADR-0094 amendment 02 §2 gives a picture that holds no number the same
    `missing_file` code a gone file gets, and this payload carries no manufactured
    measurement. What the name families must never do is convict this address of
    `source_chrome` — that is the fact this case guards, and the suite asserts it now.
    """
    refusal = refusal_of(build_facts(_stored(PHOTO)))
    assert refusal != "source_chrome", "a photograph's own address is not page chrome"
    assert refusal == "missing_file", "nobody decoded it yet, so it holds no number"


def test_a_refused_picture_cannot_dominate_even_when_it_is_large() -> None:
    """The breather and the poster move ask `can_dominate` without `has_still`."""
    chrome = _chrome_fact().picture
    assert chrome is not None and recorded_refusal(_chrome_fact()) == "source_chrome"
    capacity = chrome.facts.capacity.model_copy(update={"px_w": 1600, "px_h": 1000})
    facts = chrome.facts.model_copy(update={"capacity": capacity})
    assert can_dominate(chrome.model_copy(update={"facts": facts})) is False


def test_a_transcript_is_refused_but_a_written_interview_is_not() -> None:
    """One predicate states both facts; the art refusal names the recorded code."""
    transcript = eligibility_of(_transcript())
    assert transcript.eligible is False
    assert transcript.reason is not None
    assert transcript.reason.model_dump() == {
        "kind": "editor",
        "code": "lead_refused",
        "params": {"form": "transcript"},
    }
    assert eligibility_of(_interview()).eligible is True
    chrome = eligibility_of(build_facts(_stored(CHESS)))
    assert chrome.picture_ok is False
    assert chrome.reason is not None
    assert chrome.reason.code == "hero_picture_refused"
    assert chrome.reason.params == {"refusal": "source_chrome"}


def test_a_refused_picture_cannot_make_a_notice_the_pictured_lead() -> None:
    """The lead cascade asks the predicate, not merely whether an address exists."""
    chrome = Placement(item=_chrome_fact(), mode="notice", weight=10, net_weight=10, reasons=())
    photo = Placement(
        item=facts("photo", minutes=1, picture=True),
        mode="notice",
        weight=9,
        net_weight=9,
        reasons=(),
    )
    assert eligible_leads([chrome])[0].reason.params["rule"] == "heaviest_notice"
    assert eligible_leads([chrome, photo])[0].item_id == "photo"
    assert eligible_leads([chrome, photo])[0].reason.params["rule"] == "pictured_notice"


def test_a_transcript_leaves_the_features_and_lands_in_more_with_a_reason() -> None:
    """The consuming plan, not a helper, places the transcript in the rundown."""
    transcript = _transcript()
    plan = edit(edition(_interview(), transcript))
    assert transcript.item_id not in {feature.item_id for feature in plan.features}
    groups = [group for group in plan.rundown if transcript.item_id in group.item_ids]
    assert groups, "a transcript must still run as a row"
    reason = plan.rundown_reasons.get(transcript.item_id)
    assert reason is not None
    assert reason.kind == "editor" and reason.code == "lead_refused"
    assert reason.params == {"form": "transcript"}


def test_a_transcript_is_never_a_long_read() -> None:
    """Even a 27-minute transcript with 118 turns cannot earn two reading pages."""
    transcript = _transcript()
    plan = edit(edition(_interview(), transcript)).model_copy(
        update={"order": [_interview().item_id, transcript.item_id]}
    )
    facts_by_id = {
        _interview().item_id: _interview(),
        transcript.item_id: transcript,
    }
    assert transcript.item_id not in {read.item_id for read in long_reads(plan, facts_by_id)}
    reason = long_read_reason(plan, facts_by_id, transcript.item_id)
    assert reason.code == "lead_refused"
    assert reason.params == {"form": "transcript"}


@requires_corpus
def test_the_real_anthropic_transcript_leaves_long_reads() -> None:
    """On the pinned nightly day the real item is refused, with its typed reason."""
    import json
    from pathlib import Path

    from app.curated.dev import review

    corpus = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "nightly"
    raw = json.loads((corpus / "day-2026-11-28.json").read_text())
    known = next(item for item in raw["items"] if "Can Anthropic afford" in item["title"])
    edition_data = review.one_day_edition("day-2026-11-28", directory=corpus, desks=True)
    item = next(one for one in edition_data.pool if one.item_id == known["item_id"])
    assert eligibility_of(item).eligible is False
    assert item.item_id not in {
        read.item_id
        for read in long_reads(edition_data.plan, {one.item_id: one for one in edition_data.pool})
    }
    in_rows = any(item.item_id in group.item_ids for group in edition_data.plan.rundown)
    in_more = any(item.item_id in group.item_ids for group in edition_data.plan.rundown_more)
    assert in_rows or in_more, "the refused transcript must stay accounted for"
    if in_rows:
        assert edition_data.plan.rundown_reasons[item.item_id].code == "lead_refused"
