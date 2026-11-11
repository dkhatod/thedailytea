"""The picture policy: which pictures an item states, which may print, and why one may not.

A picture is content (`docs/page-contract.md` §6), so the questions here are the ones a page has
to answer before it can draw one: is this occurrence a picture at all (a name may say it is a
rule), has this picture already printed, what does it state about its own size, and what does it
say under itself. Two rules are the corpus's, not this module's: the divider test is
`dividers.divider_evidence` (a *name* decides; a shape never does), and sameness is
`identity_of`'s (it unwraps the resizer's URL and names its doubt).

An uncertain identity never suppresses an occurrence — a doubt prints rather than deletes
(`docs/adr/0075`; `harness-local/answers.md` Q87.1) — and a picture is refused only for a reason
the source gives: `separator.divider`, `picture.repeat`, `picture.no-url`. An aspect nobody
states is `unmeasured`, and the picture still prints.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.composition.intent.dividers import divider_evidence
from app.composition.intent.quotation import squash
from app.composition.intent.terms import Reason, identity_of
from app.composition.items import text_or_none
from app.composition.page_bounds import image_size

__all__ = ["Picture", "pictures"]


@dataclass(frozen=True)
class Picture:
    """One picture the item states, and what a page needs before it can print it.

    `block` is the body index the picture sits at, or None when it is the item's own `image`
    that the body does not repeat. `plate` says the item itself offers this picture as its cover,
    so a page may crop it to the plate's role aspect.

    `aspect` is width over height, and `aspect_source` says where the number came from:
    `metadata` (the block states both dimensions), `filename-hint` (the numbers were parsed out
    of the asset's own name, which is a hint and never a measurement) or `unmeasured`. A picture
    the item carries is never suppressed for being unknown: it stands in `printable_pictures`
    with `aspect = None`.
    """

    block: int | None
    url: str
    aspect: float | None
    aspect_source: str
    caption: str | None
    plate: bool
    #: Fields two occurrences of one picture disagree about: `[{field, values, blocks}]`. The
    #: record keeps the first declaration and says a choice was made, rather than dropping the
    #: later one silently (`harness-local/answers.md`, Q87.3).
    disagreements: tuple[Mapping[str, Any], ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "block": self.block,
            "url": self.url,
            "aspect": None if self.aspect is None else round(self.aspect, 4),
            "aspect_source": self.aspect_source,
            "caption": self.caption,
            "plate": self.plate,
            "disagreements": [dict(row) for row in self.disagreements],
        }


def pictures(
    item: Mapping[str, Any], title: str, body: Sequence[Mapping[str, Any]]
) -> tuple[tuple[Picture, ...], tuple[Picture, ...], tuple[Reason, ...]]:
    """Every picture the item states, the ones a page may print, and why the rest may not.

    Three lists, because a ledger has to be able to say all three: the picture is in the source
    (`source_pictures`, one row per occurrence, as declared), the picture may print
    (`printable_pictures`, one row per *picture*), and this occurrence will not
    (`refused_pictures`). The refusal codes are never one for the other:

    * `separator.divider` — the source's own words name it a rule (`dividers.divider_evidence`
      reads `alt`, `role` and the asset's name). A *shape* is not evidence of intent, so an
      unnamed 1600x100 strip is a picture and prints.
    * `picture.repeat` — this picture already has a printable occurrence earlier in the item.
      Sameness is `identity_of`'s answer, not a string compare: it unwraps the resizer's URL and
      **names its doubt**, and an uncertain identity never suppresses an occurrence
      (`docs/adr/0075`; `harness-local/answers.md`, Q87.1). A previously *refused* occurrence is
      not proof that anything printed, so only printed pictures are remembered.

    One picture can be declared more than once — the item's own `image` and a body block
    carrying the same asset. The declarations are reconciled rather than replaced: the first one
    that states an aspect keeps it (with the provenance of that declaration), a caption comes
    from whichever occurrence states one, and a field two occurrences disagree about is kept in
    `disagreements` so the record says a choice was made (Q87.3).
    """
    cover = None
    image = item.get("image")
    if isinstance(image, Mapping):
        cover = text_or_none(image.get("url"))

    declared: list[tuple[int | None, Mapping[str, Any], str]] = []
    refused: list[Reason] = []
    if cover is not None:
        declared.append((None, image if isinstance(image, Mapping) else {}, cover))
    for index, block in enumerate(body):
        if str(block.get("kind")) != "image":
            continue
        url = text_or_none(block.get("url"))
        if url is None:
            refused.append(
                Reason("picture", "no-url", {"block": index, "after_block": _after(index)})
            )
            continue
        declared.append((index, block, url))

    source: list[Picture] = [
        _picture(block, url, origin, title, plate=url == cover) for block, origin, url in declared
    ]
    printable: list[Picture] = []
    printed: dict[str, int | None] = {}

    for position, (block, origin, url) in enumerate(declared):
        evidence = divider_evidence(origin, identity_of(url), _size(origin))
        if evidence is not None:
            refused.append(
                Reason(
                    "picture",
                    "separator.divider",
                    {"block": block, "after_block": _after(block), "signal": evidence.signal},
                )
            )
            continue
        identity = identity_of(url)
        key = identity.asset if identity.certain else None
        if key is not None and key in printed:
            refused.append(
                Reason(
                    "picture",
                    "picture.repeat",
                    {
                        "block": block,
                        "after_block": _after(block),
                        "first_block": printed[key],
                    },
                )
            )
            continue
        if key is not None:
            printed[key] = block
        same = [position] if key is None else [
            other
            for other in range(position, len(declared))
            if identity_of(declared[other][2]).certain
            and identity_of(declared[other][2]).asset == key
        ]
        printable.append(_reconciled(declared, same, title, plate=url == cover))

    return tuple(source), tuple(printable), tuple(refused)


def _reconciled(
    declared: Sequence[tuple[int | None, Mapping[str, Any], str]],
    positions: Sequence[int],
    title: str,
    *,
    plate: bool,
) -> Picture:
    """One picture from every declaration of it: first aspect wins, captions fill in, doubts stay.

    `positions` is in source order, so `positions[0]` is the declaration that prints. Nothing is
    dropped: a field the declarations disagree about is listed in `disagreements` with both
    values and both blocks, because the page prints one of them and a reader can check which.
    """
    first_block, first_origin, first_url = declared[positions[0]]
    aspect, aspect_source = _aspect(first_origin)
    caption = _caption(first_origin.get("alt"), title)
    aspect_values: list[tuple[float, int | None]] = []
    caption_values: list[tuple[str, int | None]] = []
    if aspect is not None:
        aspect_values.append((round(aspect, 4), first_block))
    if caption is not None:
        caption_values.append((caption, first_block))
    for position in positions[1:]:
        block, origin, _url = declared[position]
        later_aspect, _later_source = _aspect(origin)
        if later_aspect is not None:
            aspect_values.append((round(later_aspect, 4), block))
            if aspect is None:
                aspect, aspect_source = later_aspect, _later_source
        later_caption = _caption(origin.get("alt"), title)
        if later_caption is not None:
            caption_values.append((later_caption, block))
            if caption is None:
                caption = later_caption

    disagreements: list[Mapping[str, Any]] = []
    if len({value for value, _block in aspect_values}) > 1:
        disagreements.append(
            {
                "field": "aspect",
                "values": [value for value, _block in aspect_values],
                "blocks": [block for _value, block in aspect_values],
            }
        )
    if len({value for value, _block in caption_values}) > 1:
        disagreements.append(
            {
                "field": "caption",
                "values": [value for value, _block in caption_values],
                "blocks": [block for _value, block in caption_values],
            }
        )
    return Picture(
        block=first_block,
        url=first_url,
        aspect=aspect,
        aspect_source=aspect_source,
        caption=caption,
        plate=plate,
        disagreements=tuple(disagreements),
    )


def _after(block: int | None) -> int | None:
    """The block a picture follows in source order: where a page resumes printing around it."""
    if block is None:
        return None
    return block - 1 if block else None


def _size(source: Mapping[str, Any]) -> tuple[int, int] | None:
    """The source size in pixels, or None when nothing readable states a usable one.

    A size parsed from a filename can state a zero (`123x00.png`), which is not a dimension but
    a broken name: it is treated as unknown, so nothing divides by it and the picture stays.
    """
    size = image_size(source)
    if size is None or size[0] <= 0 or size[1] <= 0:
        return None
    return size


def _aspect(source: Mapping[str, Any]) -> tuple[float | None, str]:
    """The picture's aspect, and where the number came from.

    `metadata` when the block states both dimensions; `filename-hint` when they were parsed out
    of the asset's own name — a hint, never a measurement; `unmeasured` when neither states a
    usable number. A number from a filename may not be described as measured.
    """
    width = source.get("width")
    height = source.get("height")
    if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
        return width / height, "metadata"
    size = _size(source)
    if size is not None:
        return size[0] / size[1], "filename-hint"
    return None, "unmeasured"


def _picture(
    block: int | None, url: str, source: Mapping[str, Any], title: str, *, plate: bool
) -> Picture:
    """One picture, with the aspect read from the item or said to be unmeasured."""
    aspect, aspect_source = _aspect(source)
    return Picture(
        block=block,
        url=url,
        aspect=aspect,
        aspect_source=aspect_source,
        caption=_caption(source.get("alt"), title),
        plate=plate,
    )


def _caption(alt: object, title: str) -> str | None:
    """The source's own words for a picture, when they are a caption and not its headline.

    A publisher that repeats the headline in `alt` is labelling the picture for a screen
    reader; printing that as a caption prints the headline twice. In the frozen corpus 34 of 65
    pictures do exactly that, 30 carry no `alt` at all, and one states a caption — so a page
    that prints captions prints almost none, which is the material's fact and not a choice.
    """
    words = squash(alt)
    if not words or words == squash(title):
        return None
    return str(alt).strip()


