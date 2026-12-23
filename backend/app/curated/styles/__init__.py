"""The styles the engine composes with, and the loader that reads them.

A style ships as fragments, one per concern, because one document is over the file
ceiling: a designer reads and edits one concern at a time. A style/desk pack lives in
its own folder with a manifest and additive rows. `style_packs` owns reading and merging
both; this package owns the public, cached style entry points.
"""

from __future__ import annotations

import copy
from functools import cache
from typing import Any

from ..contracts.style import Style
from ..style_packs import STYLE_PARTS as STYLE_PARTS
from ..style_packs import STYLES as STYLES
from ..style_packs import merge_fragment as merge_fragment
from ..style_packs import resolve_document


@cache
def _style_document(name: str) -> dict[str, Any]:
    """The named style's fragments merged, resolved against the token sheet, as cached.

    The sheet is read first: it owns the type roles, each frame's geometry and the palette,
    so a fragment states a role name or a reference and never a value. A reference that
    names nothing raises here, with its path, and never falls back to a default. A name
    may resolve either a house style directory or an installed pack folder.
    """
    return resolve_document(name)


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
