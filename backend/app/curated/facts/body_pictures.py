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

from app.curated.contracts.blocks import BodyPicture, CreditLabel
from app.curated.contracts.facts import BodyBlock, Picture
from app.curated.contracts.picture_facts import content_size, of
from app.curated.contracts.picture_floors import PictureFloors, PictureRung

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
    before a credit, so a caption and a credit line under a picture read the same words. Nothing is
    guessed: a caption that names no credit states none, and its label says which medium the source
    itself stated.
    """
    text = " ".join((caption or "").split())
    if not text:
        return None, None, None
    match = _CAPTION_CREDIT.search(text)
    if match is None:
        return text, None, None
    credit = (match.group("mark") or match.group("after") or "").strip(" \t.;:|\u2013\u2014-")
    words = text[: match.start()].rstrip(" \t,;:|\u2013\u2014-")
    return words or None, credit or None, _label(match)


def _label(match: re.Match[str]) -> CreditLabel | None:
    """The closed label a caption's credit stated, or `None` when it named another word."""
    if match.group("mark"):
        return "copyright"
    word = (match.group("word") or "").strip().lower()
    for label in ("photograph", "photo", "illustration", "image", "video", "credit"):
        if word.startswith(label):
            return label  # type: ignore[return-value]
    return None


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
