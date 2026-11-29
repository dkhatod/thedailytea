"""Grouping cross-source items into stories: conservative, lexical, principal-centred.

The synthetic tests name the failure that would hide a story: two sources reporting one
event join; a common word or a chain that never reaches the principal does not. Under the
pairwise source guard, two items from one source join only when each matches the principal.
The private-corpus test is the outside judge: id-and-label only, no corpus text is copied
into this file, and an unlabelled grouping fails instead of passing silently.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import combinations
from pathlib import Path

import pytest

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.facts import (
    BodyBlock,
    Creator,
    ItemFacts,
    When,
)
from app.curated.editor.stories import group_stories
from app.curated.facts.adapters import anilist
from tests.curated_editor_fixtures import facts

DAY = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)

ROOT = Path(__file__).resolve().parents[2]
REAL = ROOT / "harness-local" / "corpus" / "real"
LABELS = ROOT / "harness-local" / "corpus" / "labels"
GOLD = LABELS / "story_pairs.gold.jsonl"
PROPOSALS = LABELS / "story_proposals.labels.jsonl"
#: Ratchet measured on 22 Nov 2026 after the six implied same-source pairs were blind-labelled
#: `same_event` (`origin: stories-1b` in PROPOSALS). Do not lower it without new labels.
MIN_RECALL = 24 / 58


def item(
    ident: str,
    source: str,
    title: str,
    *,
    when: datetime | None = None,
    deck: str = "",
    words: int = 200,
    kind: str = "article",
    series: str | None = None,
    series_id: str | None = None,
) -> ItemFacts:
    """One briefing row: a stated headline, deck and time, with a reading body."""
    row = facts(
        ident,
        source=source,
        minutes=4,
        published=when or DAY,
        words=words,
        kind=kind,
        series=series,
        series_id=series_id,
    )
    return row.model_copy(update={"title": title, "deck": deck or None})


def test_two_sources_reporting_one_event_form_one_story() -> None:
    a = item("a", "src1", "Harbour bridge reopens after storm repairs")
    b = item("b", "src2", "Harbour bridge reopens after storm repairs")
    pool = [
        a,
        b,
        item("d", "src3", "Museum gains a new director"),
        item("e", "src4", "Postage stamps rise in price"),
        item("f", "src5", "Local bakery wins an award"),
    ]
    stories = group_stories(pool, now=DAY)
    assert [s.member_ids for s in stories if len(s.member_ids) > 1] == [("a", "b")]
    reason = stories[0].reason_for("b")
    assert reason is not None
    assert reason.kind == "editor"
    assert reason.code == "story_member"
    assert set(reason.params) == {"principal_id", "score_milli", "shared_tokens"}
    assert reason.params["principal_id"] == "a"
    assert int(reason.params["score_milli"]) > 0
    assert int(reason.params["shared_tokens"]) > 0


def test_one_source_never_groups_with_itself() -> None:
    a = item("a", "src1", "Harbour bridge reopens after storm repairs")
    b = item("b", "src1", "Harbour bridge reopens after storm repairs")
    pool = [
        a,
        b,
        item("d", "src3", "Museum gains a new director"),
        item("e", "src4", "Postage stamps rise in price"),
        item("f", "src5", "Local bakery wins an award"),
    ]
    assert all(len(s.member_ids) == 1 for s in group_stories(pool, now=DAY))


def test_pairwise_source_guard_allows_two_members_from_one_source() -> None:
    # The Verge item is the principal: it has the longest reading body.
    verge = item("v", "theverge", "Storm damage closes harbour bridge", words=300)
    first_bbc = item("b1", "bbc", "Storm damage forces detours downtown")
    second_bbc = item("b2", "bbc", "Harbour bridge closed for repairs")
    extras = [
        item("d", "src3", "Museum gains a new director"),
        item("e", "src4", "Postage stamps rise in price"),
    ]
    stories = group_stories([verge, first_bbc, second_bbc, *extras], now=DAY)
    grouped = next(s for s in stories if s.principal_id == "v")
    assert set(grouped.member_ids) == {"v", "b1", "b2"}, (
        "two BBC items join when each matches the Verge principal directly"
    )
    assert all(grouped.reason_for(ident) is not None for ident in ("b1", "b2"))

    # Two BBC items that match only each other never become a story on their own.
    unrelated = item("v", "theverge", "Railway timetable changes next month", words=300)
    only_bbc = [
        item("b1", "bbc", "Storm damage forces detours downtown"),
        item("b2", "bbc", "Harbour bridge closed for repairs"),
        unrelated,
        *extras,
    ]
    assert all(len(s.member_ids) == 1 for s in group_stories(only_bbc, now=DAY))


def test_a_word_in_every_headline_is_not_evidence() -> None:
    titles = [
        "Council approves the tram extension",
        "Council rejects the museum budget",
        "Council sells the old library",
        "Council mends the harbour road",
        "Council hires a new conductor",
        "Council plants a hundred trees",
    ]
    pool = [
        item(ident, f"src{i}", title)
        for i, (ident, title) in enumerate(zip("abcdef", titles, strict=True))
    ]
    assert all(len(s.member_ids) == 1 for s in group_stories(pool, now=DAY))


def test_a_chain_member_that_misses_the_principal_stays_out() -> None:
    a = item("a", "src1", "Harbour bridge reopens after storm repairs", when=DAY)
    b = item(
        "b", "src2", "Harbour bridge reopens as commuters return", when=DAY + timedelta(minutes=1)
    )
    c = item(
        "c", "src3", "Commuters return to the railway station", when=DAY + timedelta(minutes=2)
    )
    pool = [
        a,
        b,
        c,
        item("d", "src4", "Museum gains a new director"),
        item("e", "src5", "Postage stamps rise in price"),
        item("f", "src6", "Local bakery wins an award"),
    ]
    stories = group_stories(pool, now=DAY + timedelta(hours=1))
    grouped = [s.member_ids for s in stories if len(s.member_ids) > 1]
    assert grouped == [("a", "b")], "C matches B, not the principal A"
    assert next(s for s in stories if "c" in s.member_ids).member_ids == ("c",)


def test_more_than_72_hours_apart_does_not_group() -> None:
    a = item("a", "src1", "Harbour bridge reopens after storm repairs", when=DAY)
    b = item(
        "b", "src2", "Harbour bridge reopens after storm repairs", when=DAY + timedelta(hours=73)
    )
    pool = [
        a,
        b,
        item("d", "src3", "Museum gains a new director"),
        item("e", "src4", "Postage stamps rise in price"),
        item("f", "src5", "Local bakery wins an award"),
    ]
    assert all(len(s.member_ids) == 1 for s in group_stories(pool, now=DAY + timedelta(hours=74)))


def test_story_id_survives_reordering_and_every_item_is_accounted_for() -> None:
    a = item("a", "src1", "Harbour bridge reopens after storm repairs", when=DAY)
    b = item(
        "b", "src2", "Harbour bridge reopens after storm repairs", when=DAY + timedelta(minutes=1)
    )
    c = item("c", "src3", "Museum gains a new director", when=DAY)
    pool = [a, b, c]
    forward = group_stories(pool, now=DAY)
    backward = group_stories(list(reversed(pool)), now=DAY)
    assert {(s.story_id, s.principal_id, s.member_ids) for s in forward} == {
        (s.story_id, s.principal_id, s.member_ids) for s in backward
    }
    placed = [i for s in forward for i in s.member_ids]
    assert sorted(placed) == ["a", "b", "c"]
    assert len(placed) == len(set(placed))


def test_catalogue_identity_is_the_only_identity_a_join_can_cross() -> None:
    """Lookalike titles are not one story unless both items state the same record."""

    def pool(*lookalikes: ItemFacts) -> list[ItemFacts]:
        # Enough different headlines for the shared words to carry IDF weight.
        return [
            *lookalikes,
            *(item(f"x{i}", f"src{i}", f"An unrelated headline number {i}") for i in range(9)),
        ]

    blue = item("blue", "AniList dhawk", "Blue Box", series="Blue Box", series_id="anilist:189123")
    twin = item(
        "twin", "AniList itsac3d", "Blue Box", series="Blue Box", series_id="anilist:189123"
    )
    other = item(
        "other",
        "AniList xinil",
        "Blue Box",
        series="A Wild Last Boss",
        series_id="anilist:204389",
    )
    event = item("event", "London events", "Blue Box", kind="event")

    for lookalike in (other, event):
        assert all(len(s.member_ids) == 1 for s in group_stories(pool(blue, lookalike), now=DAY))
    together = group_stories(pool(blue, twin), now=DAY)
    assert [s.member_ids for s in together if len(s.member_ids) > 1] == [("blue", "twin")]


# --- The private corpus: outside judge, ids and labels only --------------------

requires_corpus = pytest.mark.skipif(
    not REAL.is_dir() or not GOLD.is_file() or not PROPOSALS.is_file(),
    reason="the private corpus and its labels are not in this clone",
)


@dataclass(frozen=True)
class LabelledDay:
    name: str
    pool: list[ItemFacts]
    now: datetime


def _published(row: dict) -> datetime | None:
    payload = row.get("payload") or {}
    raw = row.get("published_at") or payload.get("published_at")
    if not isinstance(raw, str) or not raw:
        return None
    when = datetime.fromisoformat(raw)
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def _first_paragraph(row: dict) -> str:
    payload = row.get("payload") or {}
    for block in payload.get("body") or []:
        if not isinstance(block, dict) or block.get("kind") != "paragraph":
            continue
        text = str(block.get("text") or "")
        if len(text.strip()) >= 40:
            return text
    return ""


def _facts(row: dict) -> ItemFacts:
    """The stored row's facts the rule reads, including the identity its adapter derives.

    The corpus row states the kind and the address. The product's AniList adapter derives a
    catalogue id from them with `anilist._episode`; carrying it here restores an input the
    rig dropped, it does not relax the grouping rule.
    """
    payload = row.get("payload") or {}
    digest = row.get("facts") or {}
    source = str(row.get("source") or "unknown")
    title = str(row.get("title") or "")
    summary = str(payload.get("summary") or "")
    url = str(row.get("url") or payload.get("url") or "")
    kind = str(row.get("kind") or "article")
    series = series_id = None
    episode = of = None
    if row.get("plugin") == anilist.PLUGIN:
        series_id, series, episode, of, _ = anilist._episode(url, title, summary, payload)
        if episode is not None:
            kind = "episode"
    when = _published(row)
    paragraph = _first_paragraph(row)
    address = digest.get("picture_url")
    return ItemFacts(
        schema_version=SCHEMA_VERSION,
        item_id=str(row["item_id"]),
        version_id=str(row.get("version_id") or f"{row['item_id']}@1"),
        source_id=source,
        kind=kind,  # type: ignore[arg-type]
        title=title,
        creator=Creator(creator_id=source, name=source),
        # The rule never reads language; the stored row states none, so do not claim one.
        language="unspecified",
        deck=summary or None,
        when=When(at=when, kind="published") if when else None,
        series=series,
        series_id=series_id,
        episode=episode,
        of=of,
        text_extent="excerpt" if paragraph else "none",
        body=[BodyBlock(kind="paragraph", text=paragraph, words=len(paragraph.split()))]
        if paragraph
        else [],
        picture={"url": address} if isinstance(address, str) and address else None,
    )


def _days() -> list[LabelledDay]:
    days: list[LabelledDay] = []
    for path in sorted(REAL.glob("*.json")):
        rows = json.loads(path.read_text()).get("items") or []
        pool = [_facts(row) for row in rows]
        times = [f.when.at for f in pool if f.when is not None]
        days.append(LabelledDay(path.stem, pool, max(times, default=DAY)))
    return days


def _labels(path: Path) -> dict[tuple[str, str, str], bool]:
    out: dict[tuple[str, str, str], bool] = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("same") is None:
            continue
        first, second = sorted((str(row["a"]), str(row["b"])))
        out[(str(row["day"]), first, second)] = bool(row["same"])
    return out


@requires_corpus
def test_corpus_groups_are_true_and_recover_gold() -> None:
    gold = _labels(GOLD)
    blind = _labels(PROPOSALS)
    positives = {key for key, same in gold.items() if same}
    predicted: set[tuple[str, str, str]] = set()
    for day in _days():
        for story in group_stories(day.pool, now=day.now):
            predicted.update(
                (day.name, *pair) for pair in combinations(sorted(story.member_ids), 2)
            )
    hits = predicted & positives
    false_on_gold = [key for key in predicted if gold.get(key) is False]
    unlabelled = [key for key in predicted if key not in gold and key not in blind]
    recall = len(hits) / len(positives) if positives else 0.0
    assert not false_on_gold, f"{len(false_on_gold)} gold-negative pairs grouped"
    assert not unlabelled, (
        f"{len(unlabelled)} grouped pairs have no same label in gold or proposals"
    )
    assert recall >= MIN_RECALL, f"gold recall {recall:.3f} ({len(hits)}/{len(positives)})"
