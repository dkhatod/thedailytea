"""The styles the engine composes with, and the loader that reads them.

A style ships as fragments, one per concern, because one document is over the file
ceiling: a designer reads and edits one concern at a time. This package holds the
directories (`magazine/…json`) and the loader that merges and validates them, so
a test and the engine load a style the same way.

Merging is a top-level key update in `STYLE_PARTS` order: no fragment restates a
key of another, and a restatement would be a silent overwrite, so the order is
written down here rather than discovered.

Two values extend instead of replace, because the covers add blocks to the block
map rather than restating it:

- a **list** in a later fragment extends the earlier list with the same key;
- a **list of objects that state `id`** in a later fragment extends an earlier *map*:
  each object becomes the entry under its `id`, without the `id` field. A block id
  stated twice — in the earlier fragment or in the later one — is refused by name,
  because it is a silent overwrite otherwise.

A scalar or a separate map still replaces.
"""

from __future__ import annotations

import copy
import json
from functools import cache
from pathlib import Path
from typing import Any

from ..contracts.style import Style
from ..contracts.tokens import sheet_for

#: Where the styles live: one directory per style, one fragment per concern.
STYLES = Path(__file__).parent

#: A style ships as these fragments, merged in this order. `faces` comes first: it states
#: the cuts every other fragment names, and a role that resolves to one of them. `covers`
#: comes after `blocks` because it extends the block map with the cover shapes and the
#: shared blocks must be in place before it is read. `looks` follows `paper` because a
#: Look's palette names the same colours the tokens hold.
STYLE_PARTS = (
    "faces",
    "paper",
    "looks",
    "blocks",
    "effects",
    "covers",
    "rules",
    "desks",
    "forms",
    "bid_terms",
    "words",
    "mood",
    "art",
    "beat",
    "pictures",
)


def merge_fragment(document: dict[str, Any], part: str, fragment: dict[str, Any]) -> dict[str, Any]:
    """Merge one fragment into the document, extending lists and adding named entries.

    `part` is the fragment's name, used in the error a repeated block id raises: a style
    that names `cover-lead` twice has to say which file did it.
    """
    for key, value in fragment.items():
        earlier = document.get(key)
        if key == "schema_version" and earlier is not None and earlier != value:
            raise ValueError(f"{part}.json has a conflicting schema_version")
        if isinstance(value, list) and isinstance(earlier, list):
            document[key] = [*earlier, *value]
        elif isinstance(value, list) and isinstance(earlier, dict):
            entries = dict(earlier)
            for entry in value:
                if not isinstance(entry, dict) or "id" not in entry:
                    raise ValueError(
                        f"{part}.json extends {key!r} with a list, so every entry states an `id`"
                    )
                name = entry["id"]
                if name in entries:
                    raise ValueError(f"{part}.json states the {key[:-1]} id {name!r} twice")
                entries[name] = {one: rest for one, rest in entry.items() if one != "id"}
            document[key] = entries
        else:
            document[key] = value
    return document


@cache
def _style_document(name: str) -> dict[str, Any]:
    """The named style's fragments merged, resolved against the token sheet, as cached.

    The sheet is read first: it owns the type roles, each frame's geometry and the palette,
    so a fragment states a role name or a reference and never a value. A reference that
    names nothing raises here, with its path, and never falls back to a default.
    """
    document: dict[str, Any] = {}
    for part in STYLE_PARTS:
        fragment = json.loads((STYLES / name / f"{part}.json").read_text())
        merge_fragment(document, part, fragment)
    return sheet_for(document, STYLES / name / "tokens.json")


def style_document(name: str = "magazine") -> dict[str, Any]:
    """The named style as plain data, for a caller that breaks one field.

    A caller gets its own copy: this is the one style cache that holds plain mutable data, and
    a caller that edits it (a test breaking one field on purpose) would edit it for every
    caller after — a suite that passes alone and fails in a shuffled order (round 7).
    """
    return copy.deepcopy(_style_document(name))


def load_style(name: str = "magazine") -> Style:
    """The named style, merged from its fragments and validated against the contract.

    The model is frozen (`contracts.common.CuratedModel`), but its lists and dicts are not:
    sharing one validated style would let a caller that edits `fit.scale_steps` or a block
    change every edition composed after it. The merged document stays cached; validating a
    fresh copy for each caller is about 1.7 ms and keeps the containers private.
    """
    return Style.model_validate(_style_document(name))
