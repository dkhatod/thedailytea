"""The item-kind vocabulary, in one place.

A kind word in a selector means "an item of this kind", not "a source that
carries this word". Both the matcher (`services.compose`) and the source-side
kind seeding (`services.sources`) read the vocabulary from here, so the two
cannot drift apart: a word one side seeds and the other does not recognise would
silently turn a kind selector back into a whole-source selector.

The set is *derived*, not listed again. `DEFAULT_LOOKS` is the app's registry of
item types (a type absent there prints as a brief), and the facet adapters name
the types with a typed view. A plugin kind outside both is not a kind word, so
`test_dk0164_kind_vocabulary.py` fails when an installed plugin declares one.
"""

from __future__ import annotations

from app.composition.facets import _ADAPTERS
from app.composition.looks import DEFAULT_LOOKS

KIND_WORDS = frozenset(DEFAULT_LOOKS) | frozenset(_ADAPTERS)

__all__ = ["KIND_WORDS"]
