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
_UNSAFE_ID = re.compile(r"[^\w]+")


def normalise_name(name: str) -> str:
    """A display name reduced to the form two spellings of it can share."""
    folded = unicodedata.normalize("NFKC", name).casefold().strip()
    return " ".join(folded.split())


def creator_id(source_id: str, name: str) -> str:
    """The stable id of a creator: its source, then its normalised name."""
    slug = _UNSAFE_ID.sub("-", normalise_name(name)).strip("-")
    return f"{source_id}:{slug}"


def _remove_name(text: str, kind: str, name: str | None) -> tuple[str, TitleEdit | None]:
    """Remove `name` from the end of `text`, and say what was removed."""
    if not name or not name.strip():
        return text, None
    spelled = r"\s+".join(re.escape(part) for part in name.split())
    match = re.search(_SEPARATOR + spelled + r"\s*$", text, re.IGNORECASE)
    if match is None:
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
    if not shortened:
        return text, None
    return shortened, TitleEdit(kind="series", text=match.group(0).strip())


def trim_title(
    title: str,
    *,
    outlet: str | None = None,
    creator: str | None = None,
    series: str | None = None,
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
    for kind, name in (("outlet", outlet), ("creator", creator), ("series", series)):
        text, edit = _remove_name(text, kind, name)
        if edit is not None:
            edits.append(edit)
    return text, tuple(edits)
