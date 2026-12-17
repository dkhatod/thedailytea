"""Judge what an item is before judging how important it is.

Video and audio come from the source's own kind, never from a title.
Commerce needs two independent signs: prices, purchase language, retailer links, or a deals title.
A transcript needs dialogue and a programme cue; a code listing needs a dominant code share.
Every other item stays an article, because a wrong demotion buries writing.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.curated.contracts.common import JsonScalar
from app.curated.contracts.facts import BodyBlock, ItemFacts, Length

Form = Literal["article", "commerce", "transcript", "code", "notice", "event", "video", "audio"]
Basis = Literal["source", "body", "default"]

#: A price mention is not commerce; a product listing repeats prices.
PRICE_MIN = 3
PRICES_PER_1K_MIN = 5
#: One "buy" block is an incidental mention; two make a purchase instruction.
PURCHASE_BLOCKS_MIN = 2
RETAILER_BLOCKS_MIN = 2
COMMERCE_SIGNALS_MIN = 2
#: Dialogue needs sustained turns, not one quoted question.
QA_PAIRS_MIN = 4
SPEAKER_TURNS_MIN = 3
SPEAKER_QA_MIN = 2
#: A code share high enough that the body is a listing, not a tutorial.
CODE_SHARE_MIN_PCT = 60

_PRICE = re.compile(r"(?:[$£€]\s*\d|\b\d+(?:[.,]\d+)?\s*(?:USD|dollars?|bucks?)\b)", re.I)
_DEAL_TITLE = re.compile(
    r"(?:\b(?:deals?|sale|discount|cheapest|lowest price|best (?:gifts?|deals?)|"
    r"gift guide|doorbuster|clearance|coupons?|promos?|promotions?|free shipping)\b|"
    r"under\s*\$\d+|\d+\s*(?:%|percent)\s+off|\$\d+\s+off|save\s*\$\d+)",
    re.I,
)
_PURCHASE = re.compile(
    r"(?:\b(?:where to buy|buy (?:it|now|here|something from a link)|"
    r"shop (?:now|here|on our shopping page)|add to cart|promo code|coupons?|"
    r"affiliate|earn a commission|doorbuster|shopping page|price drop)\b|"
    r"\d+\s*(?:%|percent)\s+off|\$\d+\s+off|under\s*\$\d+)",
    re.I,
)
_RETAILER = re.compile(
    r"\b(?:amazon|rei|best buy|walmart|target|ebay|backcountry|garmin|epilogue|"
    r"nordstrom|costco|home depot|ikea|micro center|b&h|sjv\.io|skimresources)\b",
    re.I,
)
_QUESTION_END = re.compile(r"[?]\s*[\"”\u2019']?$")
_SPEAKER = re.compile(r"(?m)^\s*(?:[A-Z][\w.'-]{1,24}|[A-Z][A-Z .'-]{1,20}):\s+\S")
_OPENER = re.compile(
    r"\b(?:today,? i(?:'m| am) talking (?:with|to)|i sat down with|"
    r"i(?:'m| am) joined (?:by|with)|in our (?:full )?conversation|"
    r"here'?s what they asked|we spoke about|listen to the full conversation)\b",
    re.I,
)
_LISTEN_STRONG = re.compile(
    r"\b(?:listen (?:on|now|anywhere)|listen to the full (?:conversation|episodes?)|"
    r"wherever you get podcasts|apple podcasts|full episodes?|new episodes?|"
    r"podcast episodes?|you'?ll hear)\b",
    re.I,
)
_LISTEN_WEAK = re.compile(r"\b(?:this episode|episode of)\b", re.I)


@dataclass(frozen=True)
class FormEvidence:
    """One stated reason for a form, with its measured values."""

    code: str
    params: Mapping[str, JsonScalar] = field(default_factory=dict)


@dataclass(frozen=True)
class FormJudgement:
    """A form, the evidence that states it, and where that evidence came from."""

    form: Form
    evidence: tuple[FormEvidence, ...] = ()
    basis: Basis = "default"


def judge_form(
    *,
    title: str | None,
    deck: str | None,
    body: Sequence[BodyBlock],
    kind: str | None = None,
    platform: str | None = None,
    length: Length | None = None,
    url: str | None = None,
) -> FormJudgement:
    """State the form of one item from the sources the facts builder already holds.

    `platform` is the adapter id or source id; `length` is the source's stated
    duration when it has one. The function reads no repository state, so a
    caller can use the same rules on a stored item or a hand-made version.
    """
    source = _media_form(kind)
    if source is not None:
        return FormJudgement(source, (FormEvidence("source_kind", {"kind": source}),), "source")

    whole = "\n".join(_text(block) for block in body)
    plain = _plain(whole)
    share = _code_share(body)
    if share >= CODE_SHARE_MIN_PCT:
        return FormJudgement(
            "code",
            (FormEvidence("code_share", {"pct": share}),),
            "body",
        )

    transcript = _transcript_evidence(title, deck, plain, body, platform, url, length)
    if transcript is not None:
        return FormJudgement("transcript", transcript, "body")

    commerce = _commerce_evidence(title, deck, body, whole)
    if len(commerce) >= COMMERCE_SIGNALS_MIN:
        return FormJudgement("commerce", tuple(commerce), "body")

    return FormJudgement("article", (), "default")


#: A bounded memo for a pure rule: many callers judge the same immutable item version.
#: `item_versions` are append-only (docs/data-model.md §4, §8), and facts are built from one
#: version (facts/build.py), so the id is stable; the content part also keeps hand-made facts
#: that reuse an id from borrowing an answer. Only the printed form is stored.
_FORM_MAX = 4096
_FORMS: dict[tuple[object, ...], Form] = {}
#: Fast path by the item object itself: the same immutable facts object asks for its form
#: many times in one editorial pass (a weak reference, so no facts are kept alive here).
_ITEM_FORMS: dict[int, tuple[object, Form]] = {}


def _item_form(item: "ItemFacts") -> Form | None:
    hit = _ITEM_FORMS.get(id(item))
    if hit is not None and hit[0]() is item:  # type: ignore[operator]
        return hit[1]
    return None


def _form_key(item: ItemFacts) -> tuple[object, ...]:
    """The values `judge_form` reads, in a hashable form."""
    length = item.length
    return (
        item.version_id,
        item.title,
        item.deck,
        tuple((b.kind, b.text, b.words, tuple(b.items)) for b in item.body),
        item.kind,
        item.source_id,
        None if length is None else (length.value, length.unit, length.source),
        item.url,
    )


def form_of(item: ItemFacts) -> Form:
    """One item's form, read from facts alone, for the editor and the composer.

    Both layers read this rule: the editor refuses a commerce lead, and the composer
    names the same form on a printed row. One function keeps them from disagreeing.
    """
    known = _item_form(item)
    if known is not None:
        return known
    key = _form_key(item)
    form = _FORMS.get(key)
    if form is None:
        form = judge_form(
            title=item.title,
            deck=item.deck,
            body=item.body,
            kind=item.kind,
            platform=item.source_id,
            length=item.length,
            url=item.url,
        ).form
        if len(_FORMS) >= _FORM_MAX:
            _FORMS.clear()
        _FORMS[key] = form
    if len(_ITEM_FORMS) >= _FORM_MAX:
        _ITEM_FORMS.clear()
    import weakref

    _ITEM_FORMS[id(item)] = (weakref.ref(item), form)
    return form


def _media_form(kind: str | None) -> Literal["video", "audio"] | None:
    """The source's own media kind, before any body is read.

    The kind is the fact the adapter stated (`facts/adapters`), so no source's name reaches this
    rule: a new video source that declares `kind="video"` gets the video form with no engine line.
    """
    if kind == "video":
        return "video"
    if kind in ("audio", "podcast"):
        return "audio"
    return None


def _commerce_evidence(
    title: str | None, deck: str | None, body: Sequence[BodyBlock], whole: str
) -> list[FormEvidence]:
    """The independent signs that the primary material helps a reader buy."""
    words = sum(block.words or 0 for block in body)
    prices = len(_PRICE.findall(whole))
    per_1k = round(1000 * prices / words) if words else 0
    purchase_blocks = sum(bool(_PURCHASE.search(_text(block))) for block in body)
    purchase_head = bool(_PURCHASE.search(_plain(deck or ""))) or any(
        block.kind == "heading" and bool(_PURCHASE.search(_plain(block.text))) for block in body
    )
    retailer_blocks = sum(
        bool(_RETAILER.search(_text(block))) and bool(_PURCHASE.search(_text(block)))
        for block in body
    )
    signals: list[FormEvidence] = []
    if prices >= PRICE_MIN and per_1k >= PRICES_PER_1K_MIN:
        signals.append(FormEvidence("price_density", {"prices": prices, "per_1k_words": per_1k}))
    if purchase_head or purchase_blocks >= PURCHASE_BLOCKS_MIN:
        signals.append(FormEvidence("purchase_language", {"blocks": purchase_blocks}))
    if retailer_blocks >= RETAILER_BLOCKS_MIN:
        signals.append(FormEvidence("retailer_link_share", {"blocks": retailer_blocks}))
    if _DEAL_TITLE.search(_plain(title or "")):
        signals.append(FormEvidence("deals_title"))
    return signals


def _transcript_evidence(
    title: str | None,
    deck: str | None,
    body: str,
    blocks: Sequence[BodyBlock],
    platform: str | None,
    url: str | None,
    length: Length | None,
) -> tuple[FormEvidence, ...] | None:
    """Dialogue plus a programme cue; neither alone names a transcript."""
    prose = [
        _text(block) for block in blocks if block.kind in ("paragraph", "quote", "heading", "list")
    ]
    questions = [
        i for i, text in enumerate(prose) if _QUESTION_END.search(text.strip()) and len(text) < 420
    ]
    qa_pairs = sum(
        1
        for i in questions
        if i + 1 < len(prose) and not _QUESTION_END.search(prose[i + 1].strip())
    )
    turns = len(_SPEAKER.findall(body))
    head = _plain(" ".join(x for x in (title, deck, platform, url) if x))
    opener = bool(_OPENER.search(head + " " + body[:900]))
    dialogue = (
        qa_pairs >= QA_PAIRS_MIN
        or opener
        or (turns >= SPEAKER_TURNS_MIN and qa_pairs >= SPEAKER_QA_MIN)
    )
    if not dialogue:
        return None

    cue: tuple[FormEvidence, ...] = ()
    if _LISTEN_STRONG.search(head):
        cue = (FormEvidence("listen_cue", {"in": "metadata"}),)
    elif _LISTEN_STRONG.search(body):
        cue = (FormEvidence("listen_cue", {"in": "body"}),)
    elif _LISTEN_WEAK.search(head) and opener:
        cue = (FormEvidence("listen_cue", {"in": "metadata"}),)
    elif _LISTEN_WEAK.search(body) and turns >= SPEAKER_TURNS_MIN:
        cue = (FormEvidence("listen_cue", {"in": "body"}),)
    if length is not None and length.unit == "listen":
        cue += (FormEvidence("listening_length", {"minutes": length.value}),)
    if not cue:
        return None

    spoken = (
        (FormEvidence("speaker_turns", {"turns": turns, "qa_pairs": qa_pairs}),)
        if turns >= SPEAKER_TURNS_MIN
        else ()
    )
    if opener:
        spoken += (FormEvidence("interview_opener"),)
    return spoken + cue


def _code_share(body: Sequence[BodyBlock]) -> int:
    """The share of the body's characters that are code blocks, as a percent."""
    total = sum(len(_text(block)) for block in body)
    if not total:
        return 0
    code = sum(len(block.text) for block in body if block.kind == "code")
    return round(100 * code / total)


def _text(block: BodyBlock) -> str:
    return block.text or "\n".join(block.items)


def _plain(text: str) -> str:
    return text.replace("\u2019", "'").replace("\u2018", "'")
