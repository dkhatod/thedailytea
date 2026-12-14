"""The facts builder on the private corpus of real days (plan step 3, lane B).

`harness-local/corpus/real/` is the owner's captured days from real sources. It is
untracked, so this file skips — with the reason — in a clone that does not have
it. CI never sees it; the manager runs it where the corpus lives.

The table it prints is the per-source answer step 3's exit test asks for: what
each source can and cannot state, counted. The assertions are the rules that must
hold for *any* corpus, so a newly captured day tests the builder without editing
this file.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from datetime import datetime
from fractions import Fraction
from html import unescape
from pathlib import Path
from typing import get_args

import pytest

from app.curated.contracts.facts import (
    UNMEASURABLE_MAX_PX,
    BodyEditKind,
    ItemFacts,
    has_still,
)
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.body import site_menu
from app.curated.facts.clean import chrome_kind, promotion_kind
from app.curated.facts.pictures import is_beacon, same_photograph
from app.curated.facts.words import count_words, reading_minutes

#: An HTML entity a feed escaped: `&#8217;`, `&nbsp;`, `&amp;`.
ENTITY = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);")

CORPUS = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "real"

pytestmark = pytest.mark.skipif(
    not CORPUS.is_dir(),
    reason=f"the private corpus is not in this clone ({CORPUS}); harness-local/ is untracked",
)


def versions() -> list[tuple[str, StoredVersion]]:
    """Every stored version in the corpus, with the day it came from."""
    found: list[tuple[str, StoredVersion]] = []
    for path in sorted(CORPUS.glob("*.json")):
        day = json.loads(path.read_text())
        for item in day["items"]:
            source = str(item.get("source") or "")
            published = item.get("published_at")
            found.append(
                (
                    str(item["plugin"]),
                    StoredVersion(
                        item_id=str(item["item_id"]),
                        version_id=str(item["version_id"]),
                        source_id=f"src-{source}",
                        plugin_id=str(item["plugin"]),
                        type=str(item.get("kind") or "article"),
                        payload=item.get("payload") or {},
                        title=item.get("title"),
                        url=item.get("url"),
                        published_at=datetime.fromisoformat(published) if published else None,
                        outlet=source or None,
                    ),
                )
            )
    return found


@pytest.fixture(scope="module")
def built() -> list[tuple[str, ItemFacts]]:
    return [(plugin, build_facts(version)) for plugin, version in versions()]


def test_every_real_item_becomes_valid_facts(built: list[tuple[str, ItemFacts]]) -> None:
    """A real day must not need a rule the builder lacks."""
    assert built, "the corpus is present but empty"
    for _, facts in built:
        assert isinstance(facts, ItemFacts)
        assert facts.title.strip()
        assert facts.creator.name.strip()


def test_every_kind_agrees_with_its_episode_fields(built: list[tuple[str, ItemFacts]]) -> None:
    for _, facts in built:
        assert (facts.kind == "episode") == (facts.episode is not None)


def test_every_picture_size_agrees_with_its_shape(built: list[tuple[str, ItemFacts]]) -> None:
    for _, facts in built:
        pictures = [facts.picture] + [
            block.picture for block in facts.body if block.picture is not None
        ]
        for picture in pictures:
            if picture is None:
                continue
            assert (picture.px_w is None) == (picture.px_h is None)
            if picture.px_w is None:
                assert picture.aspect is None
                continue
            assert picture.px_h is not None
            ratio = Fraction(picture.px_w, picture.px_h)
            # A stated shape must agree with the stated size. Unstated is a
            # designed state, not a disagreement: the facts state an aspect
            # when the source did, and `flow.picture_width.aspect_of` derives
            # the shape from the pixels when the label is absent.
            if picture.aspect is not None:
                assert picture.aspect == f"{ratio.numerator}:{ratio.denominator}"


def test_every_block_word_count_is_the_block_it_counts(built: list[tuple[str, ItemFacts]]) -> None:
    for _, facts in built:
        for block in facts.body:
            assert block.words == count_words(block.text, block.items)


def test_a_length_says_how_it_was_known(built: list[tuple[str, ItemFacts]]) -> None:
    for _, facts in built:
        if facts.length is None:
            continue
        assert (facts.length.unit == "read") == (facts.length.source == "counted")


def test_no_extent_with_no_text(built: list[tuple[str, ItemFacts]]) -> None:
    for _, facts in built:
        if facts.text_extent == "none":
            assert not facts.body
            assert facts.deck is None


@pytest.mark.parametrize("field", ["title", "deck"])
def test_no_real_text_prints_an_html_entity(built: list[tuple[str, ItemFacts]], field: str) -> None:
    """A feed's escape (`can&#8217;t`) is not a word the paper may print (DK0378)."""
    escaped = [
        (facts.item_id, value)
        for _, facts in built
        if (value := getattr(facts, field)) is not None and unescape(value) != value
    ]
    assert escaped == []


def test_no_real_body_prints_an_html_entity(built: list[tuple[str, ItemFacts]]) -> None:
    """The rule, stated as a reader reads it: nothing the browser would decode is left.

    A pattern like `&H;` is not an entity — `html.unescape` leaves it alone, and so does
    the builder — so the check is "the text does not change under `unescape`", not "no
    ampersand and name anywhere". The first version of this test flagged a page's own
    `&H;` on the live corpus day and sent me looking for a bug that was not there.
    """
    escaped = [
        (facts.item_id, part)
        for _, facts in built
        for block in facts.body
        for part in [block.text, *block.items]
        if unescape(part) != part
    ]
    assert escaped == []


def test_no_real_body_prints_a_feed_s_link_label(built: list[tuple[str, ItemFacts]]) -> None:
    """The chrome is gone from every body, and the drop is recorded where it happened."""
    for _, facts in built:
        for block in facts.body:
            assert chrome_kind(block.text) is None, facts.item_id
        # A refused picture has no bearing on how much text the source withheld.
        dropped = sum(
            1
            for edit in facts.body_edits
            if edit.kind in ("chrome", "source_chrome")
            and not edit.text.startswith(("http://", "https://"))
        )
        assert dropped == 0 or facts.text_extent != "none"


def test_no_real_body_draws_a_picture_the_pipeline_cannot_vouch_for(
    built: list[tuple[str, ItemFacts]],
) -> None:
    """Every picture the paper may draw is one the pipeline can vouch for (DK0415).

    The live day drew a 7300 px, 12 MB Getty file on page 6 and the owner saw an empty
    photo: the file is past ingest's 3 MB decode ceiling, so nothing ever measured it. The
    rule refuses an unmeasured picture **when its stated size is past any plate** — the class
    that ceiling leaves unmeasured — and keeps the ordinary unmeasured picture, because a
    run's budget is not a fact about the file. The second assertion keeps the first honest.
    """
    drawn = 0
    refused = []
    for _, facts in built:
        for picture in [facts.picture, *(block.picture for block in facts.body)]:
            if picture is None or not picture.url:
                continue
            item = facts.model_copy(update={"picture": picture})
            if not has_still(item):
                continue
            drawn += 1
            measured = picture.sharpness is not None or picture.contrast is not None
            wide = max(picture.px_w or 0, picture.px_h or 0)
            if not measured and wide > UNMEASURABLE_MAX_PX:
                refused.append((facts.item_id, picture.url))
    assert refused == []
    assert drawn > 100, f"a rule that refused every picture would pass by printing no art: {drawn}"


def test_no_real_body_prints_a_site_menu(built: list[tuple[str, ItemFacts]]) -> None:
    """No printed list is a page's own menu, on any day in the corpus (DK0411).

    The live day printed `Blog / About / Search / Techdirt` under a story on page 16: three
    of the page's labels and the site's own name. The rule is a property of every item, not
    of the one day that showed it, so a newly captured day tests it without editing this
    file.
    """
    refused = [
        (facts.item_id, block.items)
        for _, facts in built
        for block in facts.body
        if block.kind == "list" and site_menu(block.items)
    ]
    assert refused == []


def test_the_corpus_keeps_real_lists(built: list[tuple[str, ItemFacts]]) -> None:
    """A rule that refused every list would pass the test above by taking good copy out."""
    kept = sum(1 for _, facts in built for block in facts.body if block.kind == "list")
    assert kept >= 100, kept


def test_a_real_body_that_says_it_withheld_text_is_an_excerpt(
    built: list[tuple[str, ItemFacts]],
) -> None:
    """The source's own label is the proof, so the paper never prints it as the article."""
    for plugin, facts in built:
        said = {edit.text.casefold().strip(" .!") for edit in facts.body_edits}
        if said & {"read full article", "read the full article", "continue reading", "read more"}:
            assert facts.text_extent == "excerpt", f"{plugin}: {facts.item_id}"


def test_no_real_body_repeats_the_item_s_picture(built: list[tuple[str, ItemFacts]]) -> None:
    """The cover's photograph drawn again inside the body is one box twice (review 2, item 1)."""
    for _, facts in built:
        if facts.picture is None or facts.picture.url is None:
            continue
        for block in facts.body:
            if block.picture is None or block.picture.url is None:
                continue
            assert not same_photograph(block.picture.url, facts.picture.url), facts.item_id


def test_no_real_body_prints_a_promotion(built: list[tuple[str, ItemFacts]]) -> None:
    """A description keeps its prose: no call to action, no plug line, no bare links.

    The rule removes a **paragraph** (`facts/body._removal`), so this checks paragraphs:
    a code block that reads `OPENTODO_BASE_URL=https://…` is the source's own code, and
    the first version of this test — every block kind — called it a bare link and failed
    on the live corpus day for a reason that was not a defect.
    """
    for plugin, facts in built:
        for block in facts.body:
            if block.kind != "paragraph":
                continue
            assert promotion_kind(block.text) is None, f"{plugin}: {facts.item_id}"


def test_a_real_removal_names_its_kind(built: list[tuple[str, ItemFacts]]) -> None:
    """Every drop is a fact with one of the kinds the contract states."""
    # The contract is the owner; a copy here drifted once (it lost `duplicate_paragraph`, which is
    # declared and emitted) and the test failed for its own transcription rather than for the code.
    # `type X = Literal[...]` is a TypeAliasType: get_args needs the value behind the alias.
    kinds = set(get_args(BodyEditKind.__value__))
    for _, facts in built:
        for edit in facts.body_edits:
            assert edit.kind in kinds
            assert edit.text.strip()


def test_no_real_text_keeps_a_character_nobody_can_print(
    built: list[tuple[str, ItemFacts]],
) -> None:
    """Extracted text is untrusted *characters* (DK0380): no Cc, and no Cf but a joiner.

    A control character breaks a column or a page, and a format character is invisible to
    the reader who is being shown a word they cannot see. The one exception is a
    zero-width joiner holding an emoji sequence together.
    """
    offenders: list[tuple[str, str, str]] = []
    for _, facts in built:
        texts = [facts.title, facts.deck or ""]
        texts += [part for block in facts.body for part in [block.text, *block.items]]
        labels = [
            picture.label
            for picture in [facts.picture, *(block.picture for block in facts.body)]
            if picture is not None and picture.label
        ]
        for text in [*texts, *labels]:
            for index, char in enumerate(text):
                category = unicodedata.category(char)
                if category == "Cc" and char not in "\t\n":
                    offenders.append((facts.item_id, category, repr(char)))
                elif category == "Cf":
                    before = ord(text[index - 1]) if index else 0
                    after = ord(text[index + 1]) if index + 1 < len(text) else 0
                    if not (char == "\u200d" and before >= 0x1F000 and after >= 0x1F000):
                        offenders.append((facts.item_id, category, repr(char)))
    assert offenders == []
    assert all(unicodedata.is_normalized("NFC", facts.title) for _, facts in built)


def test_no_real_item_keeps_a_beacon_as_its_picture(built: list[tuple[str, ItemFacts]]) -> None:
    """A tracking pixel is a counter, not a picture: none survives on a real day (DK0377)."""
    kept = [
        (facts.item_id, picture.url)
        for _, facts in built
        for picture in [facts.picture, *(block.picture for block in facts.body)]
        if picture is not None and is_beacon(picture.url, width=picture.px_w, height=picture.px_h)
    ]
    assert kept == []


def test_a_real_body_edit_that_names_a_beacon_matches_a_dropped_picture(
    built: list[tuple[str, ItemFacts]],
) -> None:
    """The record and the removal agree: a beacon edit names an address, none prints it."""
    for _, facts in built:
        printed = {
            picture.url
            for picture in [facts.picture, *(block.picture for block in facts.body)]
            if picture is not None
        }
        for edit in facts.body_edits:
            if edit.kind == "beacon":
                assert edit.text.strip()
                assert edit.text not in printed


def test_an_unknown_plugin_prints_through_the_generic_adapter() -> None:
    """Negative control: a source the corpus does not name still prints, and says so."""
    version = StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="s1",
        plugin_id="no_such_plugin",
        type="event",
        payload={"title": "A wake"},
        outlet="Town hall",
    )
    facts = build_facts(version)
    assert facts.generic is True
    assert (facts.kind, facts.text_extent) == ("event", "none")


def test_the_two_real_impossible_lengths_are_stated_as_issues(
    built: list[tuple[str, ItemFacts]],
) -> None:
    """A stated length outside the bounds is a fact, not a silence (DK0393).

    The NASA video states 32,905 seconds (549 minutes). The PDF copy on the old days
    states 596,104 fetched words; ADR-0091 rule 5 keeps that stated figure on the
    record, so `facts` must say the length is unusable. The 28 November captures hold
    the same PDF with `story.state=capped` and no words: they carry no impossible
    figure to state, and the negative control below must not invent an issue for them.
    """
    pdf = [facts for _, facts in built if "Coffeehouses" in facts.title]
    nasa = [facts for _, facts in built if facts.title == "U.S. Spacewalk 100"]
    assert pdf and nasa, "the corpus no longer holds the measured cases"
    fetched = [
        facts
        for facts in pdf
        if facts.story is not None
        and facts.story.state == "fetched"
        and facts.story.words is not None
    ]
    assert fetched, "no captured copy still states the impossible fetched word count"
    for facts in fetched:
        assert facts.story is not None and facts.story.words is not None
        assert reading_minutes(facts.story.words) is None, "the stated count is not impossible"
        assert facts.length is None
        assert facts.length_issue == "implausible"
    for facts in nasa:
        assert facts.length is None
        assert facts.length_issue == "implausible"


def test_a_capped_pdf_copy_does_not_invent_an_impossible_length(
    built: list[tuple[str, ItemFacts]],
) -> None:
    """Negative control: a capped fetch keeps the row, not a length it never stated.

    ADR-0091 amendment 01 keeps an entry with no story as a rundown row until the
    story lands; rule 7 records `capped` with no words. There is no fact from which
    to derive an impossible length, so `length_issue` must stay unstated.
    """
    capped = [
        facts
        for _, facts in built
        if "Coffeehouses" in facts.title
        and facts.story is not None
        and facts.story.state == "capped"
    ]
    assert capped, "the 28 November capped captures are not in this corpus"
    for facts in capped:
        assert facts.story is not None and facts.story.words is None
        assert not facts.body
        assert facts.length is None
        assert facts.length_issue is None


def test_no_other_real_item_claims_an_impossible_length(
    built: list[tuple[str, ItemFacts]],
) -> None:
    """Negative control: the issue names the artefact, not a rule that never fires."""
    names = sorted({facts.title for _, facts in built if facts.length_issue is not None})
    assert len(names) <= 3, names


def test_print_the_per_source_fact_table(built: list[tuple[str, ItemFacts]]) -> None:
    """The table plan step 3 asks for, counted from the corpus itself."""
    rows: list[str] = []
    header = (
        "source    | items | kinds           | creator | length | extent (full/excerpt/none)"
        " | lead picture | size | series | episode"
    )
    rows.append(header)
    for plugin in sorted({plugin for plugin, _ in built}):
        items = [facts for name, facts in built if name == plugin]
        kinds = Counter(facts.kind for facts in items)
        extents = Counter(facts.text_extent for facts in items)
        pictures = [facts.picture for facts in items if facts.picture is not None]
        rows.append(
            " | ".join(
                [
                    f"{plugin:<9}",
                    f"{len(items):>5}",
                    f"{', '.join(f'{k}:{n}' for k, n in sorted(kinds.items())):<15}",
                    f"{sum(1 for f in items if f.creator.name):>7}",
                    f"{sum(1 for f in items if f.length):>6}",
                    f"{extents['full']:>4}/{extents['excerpt']}/{extents['none']}",
                    f"{len(pictures):>12}",
                    f"{sum(1 for p in pictures if p.px_w):>4}",
                    f"{sum(1 for f in items if f.series):>6}",
                    f"{sum(1 for f in items if f.episode):>7}",
                ]
            )
        )
    rows.append(
        "totals    | "
        f"titles trimmed: {sum(1 for _, f in built if f.title_edits)}, "
        f"decks kept: {sum(1 for _, f in built if f.deck)}, "
        f"unstated lengths: {sum(1 for _, f in built if f.length is None)}"
    )
    table = "\n".join(rows)
    print(f"\n{table}\n")
    assert table
