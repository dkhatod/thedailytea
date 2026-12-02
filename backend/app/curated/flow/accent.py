"""One accent for an article, a show, a channel or a day: the colour the art lends it.

ADR-0113 §2. The paper has no decorative colour: a page's one accent is taken from a picture
that votes for it, and the page states why. Three answers, in order:

- **named by the words** — the piece names a colour ("the green of the car's hands-free
  icon") and a voting picture holds it: that colour wins, because the author already told the
  reader where to look;
- **from the picture** — otherwise the strongest chromatic swatch, by `chroma² · share^.3`,
  where only a picture that votes may enter (a story photograph; never a head shot, an icon,
  a logotype, a title card or an animation). A large low-chroma blue in the upper third is
  sky and takes no part (the eye study, rule 2; `core.picture_quality`);
- **ink** — no chromatic winner: the page prints the house ink and says so.

`vivid` is the swatch as printed (marks, rules, a ring); `deep` is the same hue walked down
until it clears 4.5:1 on the house paper (a drop cap, a word, a numeral). Both come from one
arithmetic (`core.picture_quality.tones_for`), so every scope states one pair.

No consumer but the News read yet: the scopes are here so a show's poster, a channel's
kicker and the day's mood all read one resolver rather than three.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from app.core.picture_quality import PAPER_HEX, _contrast_hex, _hex_rgb, _oklch, tones_for

from ..contracts.blocks import Picture
from ..contracts.common import Reason
from ..contracts.picture_facts import PaletteCluster, PictureFacts

#: Where the accent is spoken for: the piece, its show, its channel, or the whole day.
AccentScope = Literal["article", "show", "channel", "day"]

#: The house ink, printed when no picture states a usable colour. `_palette_of`'s `INK_TONE`.
INK_HEX = "#1b221f"

#: The colour words a piece may use, and the OKLCH hue each names (0..360).
NAMED_HUES: dict[str, float] = {
    "red": 29.0,
    "orange": 65.0,
    "yellow": 100.0,
    "green": 145.0,
    "teal": 195.0,
    "blue": 264.0,
    "purple": 305.0,
    "pink": 350.0,
}

#: A word the world uses for a colour without naming it. Small and stated, not a model.
NAMED_BY_MEANING: dict[str, str] = {"canceled": "red", "cancelled": "red"}

#: How far a picture's swatch may sit from the named colour and still be that colour.
HUE_TOLERANCE = 35.0

#: The share a named colour's cluster must hold to be the thing the author meant. The
#: prototype found the Mercedes hands-free icon's green in a crop at 0.006; the printing
#: palette's own floor is higher, and a word the author wrote is evidence the swatch is the
#: work's, not an artefact (ADR-0113 §2, NR1d 3).
NAMED_MIN_SHARE = 0.006

#: The kinds that vote for an article's accent: a story photograph, never the publisher's art.
STORY_KINDS: tuple[str, ...] = ("photograph", "video still")

#: The kinds that never vote anywhere: they are marks, not the work's colour.
SILENT_KINDS: frozenset[str] = frozenset({"avatar_or_logo", "title_card", "animated"})


@dataclass(frozen=True)
class Accent:
    """One resolved accent: its two tones, the swatch it came from, and why."""

    vivid: str
    deep: str
    source_hex: str | None
    reason: Reason


def is_story(picture: Picture) -> bool:
    """Whether this picture may lend an article its colour: a measured photograph.

    FX2's picture kinds are not landed on this branch, so the test is the smallest honest
    one: a kind the desk measured as a mark (logo, title card, animation) never votes, a
    stated illustration or screenshot never votes, and a frame with no kind still votes when
    its pixels were measured — a photograph is never *inferred*, only never refused. A
    measured frame is one that states a palette: only a decode writes one.
    """
    from ..contracts.picture_facts import of

    if picture.kind in SILENT_KINDS:
        return False
    if picture.kind is not None and picture.kind not in STORY_KINDS:
        return False
    return of(picture).palette is not None


def voting(pictures: Iterable[Picture]) -> list[tuple[Picture, PictureFacts]]:
    """The pictures that vote, with their facts, strongest swatch first."""
    voters = []
    for picture in pictures:
        facts = picture.facts
        palette = facts.palette
        if palette is None or palette.vivid is None or palette.vivid_hue is None:
            continue
        if not is_story(picture):
            continue
        voters.append((picture, facts))
    return sorted(voters, key=lambda pair: _strength(pair[1]), reverse=True)


def _strength(facts: PictureFacts) -> float:
    """`chroma² · share^.3`, the eye study's weight: loud and large, never merely large."""
    palette = facts.palette
    if palette is None or palette.vivid_source is None:
        return 0.0
    chroma = _oklch(_hex_rgb(palette.vivid_source))[1]
    share = palette.vivid_share or 0.0
    return chroma**2 * share**0.3


def named_colour(words: str) -> tuple[str, float] | None:
    """The first colour a piece names, and the hue it means, or `None`.

    The first mention wins: an author who opens with "the green light" meant green before
    they wrote "the red queue", and a page states one accent.
    """
    first: tuple[int, str] | None = None
    lowered = words.lower()
    for word, hue_name in NAMED_BY_MEANING.items():
        found = re.search(rf"\b{re.escape(word)}\b", lowered)
        if found and (first is None or found.start() < first[0]):
            first = (found.start(), hue_name)
    for word in NAMED_HUES:
        found = re.search(rf"\b{word}\b", lowered)
        if found and (first is None or found.start() < first[0]):
            first = (found.start(), word)
    return (first[1], NAMED_HUES[first[1]]) if first is not None else None


def named_swatch(pictures: Sequence[Picture], hue: float) -> tuple[PaletteCluster, float] | None:
    """The strongest cluster within the named hue at the lower floor, and its strength.

    A story photograph that names no voting swatch can still hold the colour its author
    wrote about: the icon in the instrument cluster, not the sky over the car. The scan is
    over the measured clusters (`_palette_of`'s 8), at `NAMED_MIN_SHARE`, and it never reads
    a picture that is not a story.
    """
    best: tuple[PaletteCluster, float] | None = None
    for picture in pictures:
        if not is_story(picture):
            continue
        palette = picture.facts.palette
        if palette is None:
            continue
        for cluster in palette.clusters:
            if cluster.share < NAMED_MIN_SHARE:
                continue
            if _hue_gap(cluster.H, hue) > HUE_TOLERANCE:
                continue
            strength = cluster.C**2 * cluster.share**0.3
            if best is None or strength > best[1]:
                best = (cluster, strength)
    return best


def _named_accent(
    cluster: PaletteCluster, scope: AccentScope, item: str | None, word: str
) -> Accent:
    """One named cluster's two tones, stated as the colour the words named."""
    vivid, deep = tones_for(cluster.hex)
    params = _params(scope, item, source_hex=cluster.hex, word=word, source="text")
    params["hue"] = round(cluster.H, 1)
    params["chroma"] = round(cluster.C, 3)
    params["share"] = cluster.share
    params["contrast"] = round(_contrast_hex(deep, PAPER_HEX), 2)
    return Accent(
        vivid=vivid,
        deep=deep,
        source_hex=cluster.hex,
        reason=Reason(kind="accent", code="accent.named_by_text", params=params),
    )


def accent_of(
    pictures: Sequence[Picture],
    words: str = "",
    scope: AccentScope = "article",
    *,
    item: str | None = None,
) -> Accent:
    """One accent for `scope`, from the pictures that vote and the words that name a colour."""
    voters = voting(pictures)
    named = named_colour(words)
    if named is not None:
        name, hue = named
        for _picture, facts in voters:
            palette = facts.palette
            if palette is None or palette.vivid_hue is None:
                continue
            if _hue_gap(palette.vivid_hue, hue) <= HUE_TOLERANCE:
                return _accent(facts, "accent.named_by_text", scope, item, word=name)
        # No voting swatch holds the word: search the story pictures' own clusters at the
        # lower floor the author's word justifies, before falling back to the picture's own
        # strongest swatch (NR1d 3).
        held = named_swatch(pictures, hue)
        if held is not None:
            return _named_accent(held[0], scope, item, name)
    if voters:
        return _accent(voters[0][1], "accent.from_picture", scope, item)
    return Accent(
        vivid=INK_HEX,
        deep=INK_HEX,
        source_hex=None,
        reason=Reason(
            kind="accent",
            code="accent.ink",
            params=_params(scope, item, why="no chromatic winner"),
        ),
    )


def _accent(
    facts: PictureFacts,
    code: str,
    scope: AccentScope,
    item: str | None,
    **extra: str,
) -> Accent:
    """One voting picture's two tones, stated with the reason that chose it."""
    palette = facts.palette
    if palette is None or palette.vivid is None or palette.deep is None:
        raise ValueError("a voting picture states its two tones")
    source = palette.vivid_source or palette.vivid
    params = _params(scope, item, source_hex=source, **extra)
    params["hue"] = round(_oklch(_hex_rgb(source))[2], 1)
    params["chroma"] = round(_oklch(_hex_rgb(source))[1], 3)
    params["share"] = palette.vivid_share or 0.0
    params["contrast"] = _contrast_hex(palette.deep, PAPER_HEX)
    return Accent(
        vivid=palette.vivid,
        deep=palette.deep,
        source_hex=source,
        reason=Reason(kind="accent", code=code, params=params),
    )


def _params(scope: AccentScope, item: str | None, **extra: str | float) -> dict[str, str | float]:
    """The reason's params: the scope, the item it is spoken for, and the values it used."""
    params: dict[str, str | float] = {"scope": scope}
    if item:
        params["item"] = item
    params.update({key: value for key, value in extra.items() if value is not None})
    return params


def _hue_gap(one: float, other: float) -> float:
    """The shorter way round the wheel between two hues."""
    gap = abs(one - other) % 360.0
    return min(gap, 360.0 - gap)


#: A tone for a colour the words name but no picture holds: the resolver's only use of
#: `tones_for` outside a measured swatch. Kept here so the arithmetic is named once.
def tones_of(hex_colour: str) -> tuple[str, str]:
    """One colour's two printable tones, for a caller that already holds a named hex."""
    return tones_for(hex_colour)


__all__ = [
    "HUE_TOLERANCE",
    "INK_HEX",
    "NAMED_HUES",
    "Accent",
    "AccentScope",
    "accent_of",
    "is_story",
    "named_colour",
    "tones_of",
    "voting",
]
