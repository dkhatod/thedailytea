"""The promotional-mark class: which addresses are a brand's or an institution's own mark.

The owner ruled on 15 December 2026 (**decisions** row 28): an institution or brand mark
printed as a story's picture reads like an ad and breaks the immersion, so it is not a
picture. Two questions follow, and they are different classes with different owners:

| question | class | the code that answers it |
|---|---|---|
| does this address count readers? | `beacon` | `picture_facts.is_beacon` |
| is this a promotional mark? | `promotional_mark` | this module |

`is_beacon` decides from geometry and a beacon host or path; this module decides from the
source's own name for the file. Keeping them apart is the whole point: a beacon is a counter
nobody was meant to see, a mark is an offer the source printed on purpose, and the colophon
owes the reader the right one. A mark is therefore **never** recorded as a beacon.

The address is the only measure. Shape and size corroborate and must never convict: on the
14-day corpus 327 printed pictures are small and near square and every one is a photograph
or a card, so a geometry-only rule would turn real art into ads. The corpus read holds no
bytes for these addresses (1 181 rows are unmeasured), so an alpha channel is not evidence
this rule can use; it is not evidence it needs.
"""

from __future__ import annotations

#: The address labels that name a promotional mark and no other class. `logo` covers
#: `institutionlogo`, a wire's own release picture; `presse` is the German wire's path.
PROMOTIONAL_MARK_LABELS = ("logo", "logotype", "wordmark", "brandmark", "wappen", "/presse")


def is_promotional_mark(url: str | None) -> bool:
    """Whether the source's own name for this file says it is a brand or institution mark."""
    if not isinstance(url, str):
        return False
    address = url.strip().casefold()
    return any(label in address for label in PROMOTIONAL_MARK_LABELS)
