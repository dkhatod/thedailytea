"""Who made an item, and the words the builder removes from a title.

Two rules live here, and both exist because a fact must be the source's word:

- **A creator is a name plus a stable id.** No source states an id, so one is
  derived from the source that listed the item and the normalised name. Two
  people called Sam on two publications are two creators; the same Sam under two
  versions of one source is one, which is what a favourite needs.
- **A title loses only what repeats a name the record itself states** — a
  trailing segment equal to the outlet's name, to the maker's, or to the item's
  own series name, trailing hashtags, and a leading segment equal to the series
  name. The owner approved the outlet-or-creator trim and the series prefix on 15
  November 2026, and the trailing series on 16 November 2026 (`DK0378`), with "no
  other word changes". Every removal is recorded
  (`contracts.facts.TitleEdit`), because the paper changed a word the source
  wrote and a reader is owed the reason. A title is never emptied.

  Measured, so the rule cannot be wider than the material: the outlet trim fires
  0 times on the private corpus (the stored source name is the owner's label, not
  the publisher's brand), the creator trim 7 times, hashtags 5 times, and the
  series prefix on every AniList episode (5 of 5 in the store).

Measured on the store (20,911 versions, 15 Nov 2026): 0 titles end in a segment
equal to their source's name, 6 end in the source name itself, and 17 of 52
YouTube candidates end in their channel's name. The stored source name is the
owner's label for the source, not the publisher's brand, so the *creator* suffix
is the rule that fires on real material.
"""

from __future__ import annotations

import re
import unicodedata

from app.curated.contracts.facts import TitleEdit

#: Trailing hashtags: `#word`, one or more, at the end of the title.
_TRAILING_HASHTAGS = re.compile(r"(?:\s+#[^\s#]+)+\s*$")

#: A trailing segment: whitespace, one separator, the name, end of string.
_SEPARATOR = r"\s+[|\u2013\u2014-]\s+"

#: A title that names a position and nothing else: "Episode 7", "Part 2", "Vol. 3".
#: Such a remainder does not identify its item, so the series name must stay (F2, 23 Nov).
_BARE_POSITION = re.compile(
    r"^(?:episode|ep\.?|part|chapter|ch\.?|vol\.?|volume|book|season)\s*\d+"
    r"\s*(?:$|\s+[|\u2013\u2014-]\s+)",
    re.IGNORECASE,
)
_UNSAFE_ID = re.compile(r"[^\w]+")


def normalise_name(name: str) -> str:
    """A display name reduced to the form two spellings of it can share."""
    folded = unicodedata.normalize("NFKC", name).casefold().strip()
    return " ".join(folded.split())


def creator_id(source_id: str, name: str) -> str:
    """The stable id of a creator: its source, then its normalised name."""
    slug = _UNSAFE_ID.sub("-", normalise_name(name)).strip("-")
    return f"{source_id}:{slug}"


def same_display_name(segment: str, name: str) -> bool:
    """Whether a title's trailing segment is a name the record states, in any spelling.

    A source is stored under the owner's label ("YouTube BBCNews") while the page writes the
    publisher's name ("BBC News"); a source's slug and its masthead are the same outlet when
    their letters and digits agree. Two spellings are one name when those agree, or when one
    is the other's tail — a label carries the channel in front of the brand, never behind.
    """
    left, right = _letters(segment), _letters(name)
    if not left or not right:
        return False
    if left == right:
        return True
    shorter, longer = sorted((left, right), key=len)
    return len(shorter) >= 4 and longer.endswith(shorter)


def _letters(text: str) -> str:
    """A name's letters and digits only: "BBC News" and "BBCNews" are one string."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    return "".join(char for char in folded if char.isalnum())


def _remove_name(
    text: str, kind: str, names: tuple[str | None, ...]
) -> tuple[str, TitleEdit | None]:
    """Remove a trailing segment equal to any of `names`, and say what was removed."""
    stated = [name for name in names if name and name.strip()]
    if not stated:
        return text, None
    match = re.search(_SEPARATOR + r"(.+?)\s*$", text)
    if match is None:
        return text, None
    segment = match.group(1).strip()
    if not any(same_display_name(segment, name) for name in stated):
        return text, None
    shortened = text[: match.start()].rstrip()
    if not shortened:
        return text, None
    return shortened, TitleEdit(kind=kind, text=match.group(0).strip())  # type: ignore[arg-type]


def _remove_series(text: str, series: str | None) -> tuple[str, TitleEdit | None]:
    """Remove a leading segment equal to the item's own series name."""
    if not series or not series.strip():
        return text, None
    spelled = r"\s+".join(re.escape(part) for part in series.split())
    match = re.match(spelled + r"\s*[|:\u2013\u2014-]\s+", text, re.IGNORECASE)
    if match is None:
        return text, None
    shortened = text[match.end() :].lstrip()
    if not shortened or _BARE_POSITION.match(shortened):
        return text, None
    return shortened, TitleEdit(kind="series", text=match.group(0).strip())


#: The last words that end a title with a full stop of their own: an abbreviation, not a
#: sentence. A headline is not a sentence, so its own stop goes ("... return to Earth." ->
#: "... return to Earth"); these keep theirs ("U.S.", "Inc.", "vs.").
ABBREVIATIONS = frozenset(
    {
        "inc.",
        "ltd.",
        "co.",
        "corp.",
        "jr.",
        "sr.",
        "st.",
        "dr.",
        "mr.",
        "mrs.",
        "ms.",
        "vs.",
        "etc.",
        "no.",
        "fig.",
        "vol.",
        "approx.",
        "dept.",
        "est.",
        "u.s.",
        "u.k.",
        "u.n.",
        "e.u.",
        "a.m.",
        "p.m.",
    }
)

#: A dotted abbreviation, in any spelling: "U.S.", "U.S.A.", "Ph.D.".
_DOTTED = re.compile(r"^(?:[A-Za-z]\.)+[A-Za-z]?\.?$")


def _is_abbreviation(word: str) -> bool:
    """Whether a title's last word ends in a full stop that belongs to the abbreviation."""
    lowered = word.casefold()
    if lowered in ABBREVIATIONS:
        return True
    if _DOTTED.match(word) is not None:
        return True
    # A single capital and its stop is an initial ("John F."), never a sentence's end.
    return len(word) == 2 and word[0].isupper() and word[1] == "."


def _remove_stop(text: str) -> tuple[str, TitleEdit | None]:
    """A headline keeps no sentence full stop; "?", "!" and an ellipsis are not one."""
    trimmed = text.rstrip()
    if not trimmed.endswith(".") or trimmed.endswith(("..", "...")):
        return text, None
    last = trimmed.split()[-1]
    if _is_abbreviation(last):
        return text, None
    shortened = trimmed[:-1].rstrip()
    if not shortened:
        return text, None
    return shortened, TitleEdit(kind="stop", text=".")


def _brand_words(name: str) -> list[str]:
    """A source name's words after its platform word: "YouTube BBCNews" -> ["BBCNews"]."""
    words = name.split()
    return words[1:] if len(words) > 1 else []


def _remove_platform(
    text: str, source: str | None, siblings: tuple[str, ...]
) -> tuple[str, TitleEdit | None]:
    """A trailing " | <programme>" of the same organisation is the outlet, not the title.

    A channel states one display name ("BBC News") and prints a programme's own beside it
    ("… | BBC Radical"). The paper's other sources on that platform state the organisation's
    name, so a segment whose first word begins one of those names is the outlet's
    ("BBC" begins "BBCNews"), and it goes. A programme with no such word stays ("The Gray
    Area", "America, Actually").
    """
    match = re.search(_SEPARATOR + r"(.+?)\s*$", text)
    if match is None:
        return text, None
    segment = match.group(1).strip()
    first = _letters(segment.split()[0]) if segment.split() else ""
    if len(first) < 3:
        return text, None
    names = (source or "", *siblings)
    for name in names:
        for word in _brand_words(name):
            if _letters(word).startswith(first):
                shortened = text[: match.start()].rstrip()
                if shortened:
                    return shortened, TitleEdit(kind="outlet", text=match.group(0).strip())
    return text, None


def trim_title(
    title: str,
    *,
    outlet: str | None = None,
    creator: str | None = None,
    series: str | None = None,
    source: str | None = None,
    siblings: tuple[str, ...] = (),
) -> tuple[str, tuple[TitleEdit, ...]]:
    """The title with a series prefix, trailing hashtags and repeated names removed.

    The order is the order the words sit in: the series prefix leads, hashtags
    trail everything, and a name that follows them is then at the end. A series
    is a name like the outlet and the maker: a feed that writes it after a pipe
    (`Episode 5 | Frieren`) repeats it the same way (`DK0378`, 16 November 2026).
    """
    text = title.strip()
    edits: list[TitleEdit] = []
    text, series_edit = _remove_series(text, series)
    if series_edit is not None:
        edits.append(series_edit)
    if (match := _TRAILING_HASHTAGS.search(text)) is not None:
        shortened = text[: match.start()].rstrip()
        if shortened:
            text = shortened
            edits.append(TitleEdit(kind="hashtags", text=match.group(0).strip()))
    for kind, names in (
        ("outlet", (outlet, source)),
        ("creator", (creator,)),
        ("series", (series,)),
    ):
        before = text
        text, edit = _remove_name(text, kind, names)
        if edit is not None and kind == "series" and _BARE_POSITION.match(text.strip()):
            # F2 (23 Nov 2026): the remainder names a position, not the item, so the
            # series name stays and no word is removed. A title that identifies its item
            # still loses a repeated series name.
            text, edit = before, None
        if edit is not None:
            edits.append(edit)
    text, platform_edit = _remove_platform(text, source or outlet, siblings)
    if platform_edit is not None:
        edits.append(platform_edit)
    text, stop_edit = _remove_stop(text)
    if stop_edit is not None:
        edits.append(stop_edit)
    return text, tuple(edits)
