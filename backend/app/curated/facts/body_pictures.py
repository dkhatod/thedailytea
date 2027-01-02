"""A story body's pictures as the records a page shape reads (`docs/picture-facts.md`).

A lead picture is one picture the payload states (`facts.pictures`). A body is a read, and its
pictures carry the figure's words beside them: a caption, the credit inside that caption, the
picture's place in the read, and the identity of one photograph (`photo_key`, so a CDN's two sizes
of one frame are one picture). The rung a picture earns is read here too, from the picture's own
content pixels, so every page shape asks the same ladder the same question.

This module states facts, not rules: it chooses no shape and prints nothing. A picture the body
refused, and a copy that repeats the lead, are not in the body's blocks; `Body.edits` states that
reason once, so one rule decides what prints.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, get_args

from app.curated.contracts.blocks import BodyPicture, CreditLabel
from app.curated.contracts.facts import BodyBlock, BodyEditKind, Picture
from app.curated.contracts.picture_facts import content_size, of
from app.curated.contracts.picture_floors import PictureFloors, PictureRung

from .clean import readable
from .frame_signals import CREDIT_WORDS
from .pictures import photo_key

#: The credit a figure's caption states: a copyright mark, or one of the label words a page puts
#: before an attribution (`Photo: AP`). The label list is `frame_signals`'s one list.
_CAPTION_CREDIT = re.compile(
    rf"(?:\u00a9|\(c\)|copyright)\s*(?P<mark>[^.;|]+)"
    rf"|(?P<word>{CREDIT_WORDS})\s*[:\-\u2013\u2014]\s*(?P<after>[^.;|]+)",
    re.IGNORECASE,
)


def split_credit(caption: str | None) -> tuple[str | None, str | None, CreditLabel | None]:
    """A figure's words, the credit it states, and the word it put before the credit.

    `A street. Photo: AP` -> (`A street.`, `AP`, `photo`). One label table names what a page puts
    before a credit, so a caption and a credit line under a picture read the same words. A page
    also states a credit with no label at all, as the caption's last line: the maker and the
    outlet that prints them, joined by a slash (`… vintage Apple stuff. Eric Bangeman/Ars
    Technica`). That line is the credit and its medium is unstated, which is the honest answer:
    the page named no medium, so no shape may claim one. Nothing else is guessed.
    """
    text = " ".join((caption or "").split())
    if not text:
        return None, None, None
    match = _CAPTION_CREDIT.search(text)
    if match is None:
        tail = _credit_tail(text)
        if tail is not None:
            return tail
        return text, None, None
    credit = (match.group("mark") or match.group("after") or "").strip(" \t.;:|\u2013\u2014-")
    words = text[: match.start()].rstrip(" \t,;:|\u2013\u2014-")
    return words or None, credit or None, _label(match)


#: The most words a credit's tail line holds. `Eric Bangeman/Ars Technica` is three; one word
#: of the page's own may lead it (`by sdominick/Getty`).
CREDIT_TAIL_MAX_WORDS = 5

#: A caption that is *only* its credit is short: a maker, an outlet, and nothing to say.
CREDIT_ONLY_MAX_WORDS = 4

#: The words a page sets in front of a maker when it names no medium: "Debit card by
#: sdominick/Getty". Distinct from `CREDIT_WORDS`, which names a medium ("Photo: AP").
_CREDIT_HEAD_WORDS = frozenset({"by", "via"})

#: What a caption's name may carry at its edge, and what it may not carry at all: a dot is an
#: address or a file, a digit is a date or a ratio, and `@ : ? = # _` only a link uses.
_NAME_EDGE = ".,;:!?\"'\u2018\u2019\u201c\u201d()[]"
_NAME_FORBIDDEN = ".@:?=#_\\"


def _credit_tail(text: str) -> tuple[str | None, str | None, None] | None:
    """The caption's words without a `Name/Outlet` credit line, and that line, or `None`.

    A page sets a credited figure's maker on the caption's last line, with the slash as its
    own mark that a person stands beside the outlet that prints them. Three facts make the
    line a credit and not the writer's prose: it ends the caption, it names exactly one maker
    for one outlet, and it stands on its own -- after a sentence's end, or as the caption's
    whole words, or led by the one lower-case word a page puts before a name.
    """
    words = text.split()
    run = _credit_run(words)
    if run is None:
        return None
    figure = " ".join(words[:-run]).rstrip(" \t,;:|\u2013\u2014-")
    return figure or None, " ".join(words[-run:]), None


def _credit_run(words: list[str]) -> int | None:
    """How many of the caption's last words name its maker, or `None` when they do not."""
    run = 0
    while run < min(len(words), CREDIT_TAIL_MAX_WORDS):
        word = words[-1 - run]
        if _maker_word(word):
            run += 1
            continue
        if run and _leads_credit(word):
            run += 1  # the page's own word before the name: "by sdominick/Getty"
        break
    if run < 2:
        return None
    tail = words[-run:]
    if sum(1 for word in tail if "/" in word) != 1:
        return None  # one maker per outlet: two slashes are a date, a path or a pair
    if not any(char.isupper() for word in tail for char in word):
        return None  # "and/or" names no one
    whole = run == len(words)
    if whole:
        return run if run <= CREDIT_ONLY_MAX_WORDS else None
    if _ends_a_sentence(words[-run - 1]) or _leads_credit(tail[0]):
        return run
    return None  # a name inside a sentence is the sentence's, not a credit line


def _maker_word(word: str) -> bool:
    """Whether one word of a caption's tail can be part of a name.

    A name is a capitalised word ("Eric", "Technica") or the slash pair itself
    ("Bangeman/Ars", "sdominick/Getty"); a lower-case word of prose is neither, so the run
    stops at the figure's last sentence and never eats it.
    """
    bare = word.strip(_NAME_EDGE)
    if len(bare) < 2 or not any(char.isalpha() for char in bare):
        return False
    if any(char.isdigit() or char in _NAME_FORBIDDEN for char in bare):
        return False
    if not all(char.isalpha() or char in "&'\u2019-/" for char in bare):
        return False
    return bare[:1].isupper() or "/" in bare


def _leads_credit(word: str) -> bool:
    """Whether one word is the page's own introduction to the name that follows it.

    A page sets a word of its own in front of the maker ("Debit card by sdominick/Getty") and
    that word is part of the credit line it printed. The words are the ones a page uses to
    introduce an attribution, never a preposition of prose: "with iOS and/or Android" is a
    sentence, not a credit.
    """
    return word.strip(_NAME_EDGE).casefold() in _CREDIT_HEAD_WORDS


def _ends_a_sentence(word: str) -> bool:
    """Whether a word ends the sentence before the credit line."""
    return word.endswith((".", "!", "?", "\u2026"))


def _label(match: re.Match[str]) -> CreditLabel | None:
    """The closed label a caption's credit stated, or `None` when it named another word."""
    if match.group("mark"):
        return "copyright"
    word = (match.group("word") or "").strip().lower()
    for label in ("photograph", "photo", "illustration", "image", "video", "credit"):
        if word.startswith(label):
            return label  # type: ignore[return-value]
    return None


def lead_words(image: Mapping[str, Any]) -> dict[str, Any]:
    """The words a lead picture states, as the fields `facts.pictures.sized` reads.

    The lead's cutline is the figure's under the headline, kept by the SDK as `caption`
    (`thedailytea_sdk.feedparse._image_card`); a source that states a credit of its own
    (AniList) keeps it when the caption names none. An alt is never either.
    """
    caption, credit, label = split_credit(_text(image.get("caption")))
    return {
        "cutline": caption,
        "credit": credit or _text(image.get("credit")),
        "credit_label": label,
    }


def _text(value: object) -> str | None:
    """A non-empty string, or `None` — a payload's whitespace is not a value."""
    return value.strip() if isinstance(value, str) and value.strip() else None


def essay_pictures(blocks: list[BodyBlock], lead: Picture | None = None) -> list[BodyPicture]:
    """The body's pictures as the records a page shape reads.

    One photograph states one record: a copy of the lead, or a copy of a picture already in the
    body, is the same photograph at another size (`photo_key`). Each record keeps the figure's
    caption and credit, the picture's place in the read, and its photograph identity.
    """
    lead_key = photo_key(lead.url) if lead is not None else ""
    seen: set[str] = set()
    pictures: list[BodyPicture] = []
    for position, block in enumerate(blocks):
        picture = block.picture if block.kind == "image" else None
        if picture is None or not picture.url:
            continue
        key = photo_key(picture.url)
        if key == lead_key or key in seen:
            continue
        seen.add(key)
        caption, credit, credit_label = split_credit(block.caption)
        pictures.append(
            BodyPicture(
                picture=picture,
                caption=caption,
                credit=credit,
                credit_label=credit_label,
                position=position,
                dedupe_key=key,
            )
        )
    return pictures


def rung_of(picture: Picture, floors: PictureFloors) -> PictureRung | None:
    """The highest rung the picture's own content pixels earn (art direction §5).

    The frame decides, not the file's edges: a letterboxed still is smaller than its file, and a
    picture with no stated pixels earns no rung.
    """
    width, height = content_size(of(picture).capacity)
    if not width or not height:
        return None
    return floors.rung_for(max(width, height), min(width, height))


def without_caption_copies(
    blocks: list[BodyBlock],
) -> tuple[list[BodyBlock], list[tuple[BodyEditKind, str]]]:
    """A figure's words print beside the picture, never again as a paragraph.

    A page writes the caption twice: once in the figure, which the harvest keeps on the
    picture (`BodyBlock.caption`), and once as text of its own, with the credit welded on
    ("The main instrument display … hands-free mode. Credit: Jonathan Gitlin", the Ars
    Mercedes page). The paragraph is the page's repetition, so it goes — and a sentence the
    writer set after it stays. The record states the words removed, as the body's own
    `chrome` edit.

    Only a caption the harvest states can be repeated: a body converted before the harvest
    (every stored day) carries no caption, so nothing here can match, and nothing is lost.
    """
    captions: dict[int, str | None] = {
        index: block.caption for index, block in enumerate(blocks) if block.kind == "image"
    }
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    for index, block in enumerate(blocks):
        text = block.text if block.kind == "paragraph" else None
        if text is None:
            kept.append(block)
            continue
        repeated = _repeated_caption(text, index, captions)
        if repeated is None:
            kept.append(block)
            continue
        removed, rest = repeated
        edits.append(("chrome", removed))
        if rest:
            kept.append(block.model_copy(update={"text": rest, "words": len(rest.split())}))
    return kept, edits


#: How far from its picture a repeated caption may stand: a control line can sit between.
CAPTION_WINDOW = 2


def _repeated_caption(
    text: str, index: int, captions: dict[int, str | None]
) -> tuple[str, str] | None:
    """The caption this paragraph prints again and the sentence after it, or `None`."""
    words = text.split()
    for at, caption in captions.items():
        if caption is None or at == index or abs(at - index) > CAPTION_WINDOW:
            continue
        figure, credit, _label = split_credit(caption)
        stated = (figure or "").split()
        if not stated or [_fold(word) for word in words[: len(stated)]] != [
            _fold(word) for word in stated
        ]:
            continue
        cut = len(stated)
        if credit and cut < len(words) and _credit_label(words[cut]):
            cut += 1
            credit_words = credit.split()
            if [_fold(word) for word in words[cut : cut + len(credit_words)]] == [
                _fold(word) for word in credit_words
            ]:
                cut += len(credit_words)
        return " ".join(words[:cut]), " ".join(words[cut:])
    return None


def _credit_label(word: str) -> bool:
    """Whether a word is a credit's own label (`Credit:`, `Photo:`), from the closed set."""
    low = word.casefold().strip("\"'([")
    return low.endswith(":") and low[:-1] in get_args(CreditLabel)


def _fold(word: str) -> str:
    """One word as the comparison reads it: case and edge punctuation do not count."""
    return word.casefold().strip(".,;:!?\u2019\u2018\"'()[]")


#: The longest paragraph a doubled caption can be: a figure's words, not prose.
CAPTION_MAX_WORDS = 90

#: The shortest doubled run that is a caption and not a phrase the writer repeated.
CAPTION_RUN_WORDS = 8


def bound_captions(
    blocks: list[BodyBlock],
) -> tuple[list[BodyBlock], list[tuple[BodyEditKind, str]]]:
    """A caption the page printed twice prints once, on the picture above it.

    A stored body converted before the harvest keeps no `<figcaption>`: the page's caption
    arrives as a paragraph of its own, its words set twice (the Ars pages, 36 on three
    measured days: "…San Francisco. Credit: Mercedes-Benz Mercedes' new point-to-point…").
    Dropping the block loses the picture's words; printing it prints the caption twice. It
    belongs to the picture just above it, so the paragraph goes and the picture keeps it
    once — the same record `essay_pictures` reads for a harvested figure.

    Only a paragraph whose own run of `CAPTION_RUN_WORDS` words (or a third of it) stands
    twice counts, and only when the block above is a picture with no words of its own: a
    writer's refrain inside a long paragraph is prose and stays.
    """
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    for block in blocks:
        text = block.text if block.kind == "paragraph" else None
        split = _doubled_caption(text) if text else None
        if split is None:
            kept.append(block)
            continue
        first, removed = split
        # The words belong to the picture above; when that picture was the lead's copy and
        # went as `duplicate_picture`, the words go with it (the lead states them itself on
        # a re-ingested body, `facts.pictures.lead_picture`).
        edits.append(("chrome", removed))
        if kept and kept[-1].kind == "image" and kept[-1].caption is None:
            kept[-1] = kept[-1].model_copy(update={"caption": readable(first)})
    return kept, edits


def _doubled_caption(text: str) -> tuple[str, str] | None:
    """The caption's words and the paragraph, when the same run stands twice in it."""
    words = text.split()
    count = len(words)
    if count < 2 * CAPTION_RUN_WORDS or count > CAPTION_MAX_WORDS:
        return None
    run = max(CAPTION_RUN_WORDS, count // 3)
    seen: dict[tuple[str, ...], int] = {}
    for start in range(count - run + 1):
        key = tuple(_fold(word) for word in words[start : start + run])
        if key in seen:
            return " ".join(words[:start]), " ".join(words)
        seen[key] = start
    return None
