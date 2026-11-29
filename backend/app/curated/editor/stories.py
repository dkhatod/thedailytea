"""Group a day's items into stories with a conservative, model-free lexical match.

The rule is the r11 study's: tokenise each item's own title and deck with a fixed stop list,
drop source chrome, and weight the tokens by inverse document frequency over the items given
here, so a word in more than a tenth of the day cannot be evidence.
Two items from different sources match when their IDF-weighted token overlap divided by the
smaller item's weight reaches ``MIN_SCORE`` and their stated times are at most ``MAX_AGE_HOURS``
apart; a missing time is neutral and ``now`` supplies the clock for it.
Each story is centred on its principal — the longest reading body first, then a still, then
the earliest — and admits only members that match that principal directly, so a chain cannot
hide a story that never mentions the event the principal reports.
The pairwise source guard against the principal bars a candidate only when it shares the
principal's source: two members may share a source when each matches the principal directly.
Every member keeps its own facts and its own headline; an admitted member carries a structured
``editor/story_member`` reason with the score and shared tokens, which lets a reader check the
grouping and phase 2 print each story once (ADR-0088 amendment 10 §4).
A stated catalogue record is an identity, not a title: two items join only when their
``dedup.catalog_key`` agrees, so two AniList media ids or a catalogue entry and an event never
merge on words they happen to share.
"""

from __future__ import annotations

import hashlib
import html
import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import AlsoLine, format_minutes
from app.curated.contracts.facts import ItemFacts, has_still, printed_source_name
from app.curated.editor.dedup import catalog_key

#: The study's stop list (evidence/r11-stories/matcher.py), including words that occur in
#: nearly every headline. Kept here because the study lives in the private, untracked corpus.
_STOP_WORDS = """a an and are as at be been but by for from had has have he her his i in into is it
    its of on or our she that the their them they this to was were will with you your we us
    not new says said after over how what why who when where up out about more than all can
    could would should just now one two also s t d m re ve ll first last year years day days
    week weeks month months time times today tonight yesterday latest live update updates"""
STOP = frozenset(_STOP_WORDS.split())  # the study's word list, kept in one shape
TAG = re.compile(r"<[^>]*>")
URL = re.compile(r"https?://\S+|www\.\S+|\b\w+\.(?:com|org|net|io)\b", re.I)
HASH = re.compile(r"#\w+")
WORD = re.compile(r"[a-z0-9]+(?:['\u2019-][a-z0-9]+)*", re.I)
PROMO = re.compile(
    r"discount|promo|use code|money.back|risk.free|subscribe|patreon|sponsor|"
    r"newsletter|download .{0,30}app|visit .{0,30}website|link in (?:our|the) (?:bio|description)|"
    r"follow us|click here|sign up|affiliate",
    re.I,
)

MIN_SCORE = 0.335
MAX_AGE_HOURS = 72.0
IDF_FLOOR = 1.0
COMMON_FRACTION = 0.10
MIN_COMMON_CAP = 2
MIN_PARAGRAPH_CHARS = 40
MILLI = 1000
STORY_ID_PREFIX = "story-"
STORY_ID_HEX = 16
#: Cross-source coverage is a small, capped importance signal, never a second score for
#: the same event. A third source says no more than the second.
COVERAGE_CAP = 2
COVERAGE_POINTS_PER_SOURCE = 6


@dataclass(frozen=True)
class Story:
    """One story: its members, the principal among them, and why the others joined."""

    story_id: str
    principal_id: str
    member_ids: tuple[str, ...]
    member_reasons: tuple[tuple[str, Reason], ...] = ()

    def reason_for(self, item_id: str) -> Reason | None:
        """The reason this member joined, or None for a principal or a singleton."""
        return next((reason for ident, reason in self.member_reasons if ident == item_id), None)


@dataclass(frozen=True)
class _Match:
    item_id: str
    score_milli: int
    shared_tokens: int


def group_stories(items: Sequence[ItemFacts], *, now: datetime) -> tuple[Story, ...]:
    """Every item in one story, with singletons kept as one-member stories."""
    pool = list(items)
    if len({item.item_id for item in pool}) != len(pool):
        raise ValueError("group_stories needs unique item ids")
    if not pool:
        return ()
    df, cap = _document_frequency(pool)
    weights = {item.item_id: _weighted(item, df, cap, len(pool)) for item in pool}
    ordered = sorted(pool, key=lambda item: _principal_key(item, now))
    stories: list[Story] = []
    assigned: set[str] = set()
    for position, principal in enumerate(ordered):
        if principal.item_id in assigned:
            continue
        matches = []
        for candidate in ordered[position + 1 :]:
            if candidate.item_id in assigned:
                continue
            # Identity guard: no stated record on either side, or the same record.
            if catalog_key(principal) != catalog_key(candidate):
                continue
            # Pairwise source guard against the principal, not against other members.
            if candidate.source_id == principal.source_id:
                continue
            if _hours_apart(principal, candidate, now) > MAX_AGE_HOURS:
                continue
            match = _match(principal, candidate, weights)
            if match is not None:
                matches.append(match)
        assigned.update(match.item_id for match in matches)
        member_ids = (principal.item_id, *(match.item_id for match in matches))
        reasons = tuple(
            (
                match.item_id,
                Reason(
                    kind="editor",
                    code="story_member",
                    params={
                        "principal_id": principal.item_id,
                        "score_milli": match.score_milli,
                        "shared_tokens": match.shared_tokens,
                    },
                ),
            )
            for match in matches
        )
        stories.append(Story(_story_id(member_ids), principal.item_id, member_ids, reasons))
    return tuple(stories)


def coverage_points(source_count: int) -> int:
    """The capped points a story earns for being reported by more than one source."""
    extra = min(max(0, source_count - 1), COVERAGE_CAP)
    return extra * COVERAGE_POINTS_PER_SOURCE


def source_count(story: Story, by_id: Mapping[str, ItemFacts]) -> int:
    """How many sources report this story, counted once each."""
    return len({by_id[item_id].source_id for item_id in story.member_ids})


def also_lines(story: Story, by_id: Mapping[str, ItemFacts]) -> tuple[AlsoLine, ...]:
    """The members that print under the principal, with their own words and reasons.

    Every member is carried, not just the three the page sets: the ledger counts the rest
    for the "+N more" line and the plan accounts for them once, under their principal.
    """
    out: list[AlsoLine] = []
    for item_id in story.member_ids[1:]:
        reason = story.reason_for(item_id)
        if reason is None:
            raise ValueError(f"a story member `{item_id}` has no reason")
        item = by_id[item_id]
        out.append(
            AlsoLine(
                item_id=item_id,
                headline=item.title,
                # One source-name rule for every printed line (ADR a10 §8).
                source=printed_source_name(item),
                length=_member_length(item),
                reason=reason,
            )
        )
    return tuple(out)


def _member_length(item: ItemFacts) -> str:
    """The length or kind this member's line states, from the source's own fact."""
    value = format_minutes(item.length.value) if item.length is not None else ""
    if item.kind in ("video", "audio"):
        return f"{item.kind} {value}".strip()
    return f"{value} min read" if value else ""


def _match(
    principal: ItemFacts, candidate: ItemFacts, weights: dict[str, dict[str, float]]
) -> _Match | None:
    """The study's title-and-deck score, or None when the pair is below threshold."""
    left, right = weights[principal.item_id], weights[candidate.item_id]
    shared = left.keys() & right.keys()
    weight = sum(min(left[token], right[token]) for token in shared)
    smaller = min(sum(left.values()), sum(right.values()))
    score = weight / smaller if smaller else 0.0
    if score < MIN_SCORE:
        return None
    return _Match(candidate.item_id, round(score * MILLI), len(shared))


def _document_frequency(items: Sequence[ItemFacts]) -> tuple[Counter[str], int]:
    """Pool IDF, including each body's first paragraph as the study did."""
    df: Counter[str] = Counter()
    for item in items:
        df.update(tokens(f"{item.title} {item.deck or ''} {_first_paragraph(item)}"))
    cap = max(MIN_COMMON_CAP, math.ceil(COMMON_FRACTION * len(items)))
    return df, cap


def _first_paragraph(item: ItemFacts) -> str:
    """The body's first real paragraph, the study's extra evidence for IDF only."""
    for block in item.body:
        if block.kind == "paragraph" and len(block.text.strip()) >= MIN_PARAGRAPH_CHARS:
            return block.text
    return ""


def _weighted(item: ItemFacts, df: Counter[str], cap: int, total: int) -> dict[str, float]:
    """Title-and-deck tokens with a positive weight; common tokens carry no evidence."""
    out: dict[str, float] = {}
    for token in tokens(f"{item.title} {item.deck or ''}"):
        count = df[token]
        if count == 0 or count > cap:
            continue
        out[token] = math.log((total + 1) / (count + 1)) + IDF_FLOOR
    return out


def _principal_key(item: ItemFacts, now: datetime) -> tuple[int, int, datetime, str]:
    """The longest reading body outranks a still, which outranks no print material."""
    return (
        _printability(item),
        -len(_first_paragraph(item).split()),
        _at(item, now),
        item.item_id,
    )


def _printability(item: ItemFacts) -> int:
    """What a page can print from the item: body, still, or neither (0, 1, 2)."""
    has_body = item.text_extent != "none" and any(
        block.kind == "paragraph" and len(block.text.strip()) >= MIN_PARAGRAPH_CHARS
        for block in item.body
    )
    return 0 if has_body else 1 if has_still(item) else 2


def _at(item: ItemFacts, now: datetime) -> datetime:
    """A source's stated time, or the reference clock when the source stated none."""
    at = item.when.at if item.when is not None else now
    return at if at.tzinfo is not None else at.replace(tzinfo=UTC)


def _hours_apart(left: ItemFacts, right: ItemFacts, now: datetime) -> float:
    return abs((_at(left, now) - _at(right, now)).total_seconds()) / 3600.0


def _story_id(member_ids: tuple[str, ...]) -> str:
    """A stable id from the sorted member ids, whatever order the pool arrived in."""
    digest = hashlib.sha256("\x00".join(sorted(member_ids)).encode()).hexdigest()
    return f"{STORY_ID_PREFIX}{digest[:STORY_ID_HEX]}"


def _clean(value: str) -> str:
    value = html.unescape(value or "")
    value = HASH.sub(" ", URL.sub(" ", TAG.sub(" ", value)))
    return "\n".join(line for line in value.splitlines() if not PROMO.search(line))


def tokens(value: str) -> set[str]:
    """Content words of a title or deck, with source chrome and common words removed."""
    return {word.lower().strip("'\u2019-") for word in WORD.findall(_clean(value))} - STOP
