"""Who made an item, and the words the builder removes from a title.

Two rules live here, and both exist because a fact must be the source's word:

- **A creator is a name plus a stable id.** No source states an id, so one is
  derived from the source that listed the item and the normalised name. Two
  people called Sam on two publications are two creators; the same Sam under two
  versions of one source is one, which is what a favourite needs.
- **A title loses only what repeats a name the record itself states** — a
  trailing segment equal to the outlet's name or to the maker's, and trailing
  hashtags. Every removal is recorded (`contracts.facts.TitleEdit`), because the
  paper changed a word the source wrote and a reader is owed the reason. No other
  word changes, and a title is never emptied.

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


def trim_title(
    title: str, *, outlet: str | None = None, creator: str | None = None
) -> tuple[str, tuple[TitleEdit, ...]]:
    """The title with the outlet, the creator and trailing hashtags removed.

    The order is what a source writes: hashtags trail everything, so they go
    first, and a name that follows them is then at the end.
    """
    text = title.strip()
    edits: list[TitleEdit] = []
    if (match := _TRAILING_HASHTAGS.search(text)) is not None:
        shortened = text[: match.start()].rstrip()
        if shortened:
            text = shortened
            edits.append(TitleEdit(kind="hashtags", text=match.group(0).strip()))
    for kind, name in (("outlet", outlet), ("creator", creator)):
        text, edit = _remove_name(text, kind, name)
        if edit is not None:
            edits.append(edit)
    return text, tuple(edits)
