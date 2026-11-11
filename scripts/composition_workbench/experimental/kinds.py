"""What each kind of source may print as.

One `Item` carries a `kind`. The kind decides which body blocks are legal, which
devices may print it, and which typographic events it can carry. A new kind is one
row here, not a branch in the planner, so the catalogue can grow without editing
the core.

A kind never invents a treatment. If no device is allowed, the planner degrades to
the quiet measure and records why (see `select.fallback`).
"""

from __future__ import annotations

from dataclasses import dataclass

from ..model import Item


@dataclass(frozen=True, slots=True)
class Kind:
    """One shape of material and the treatments it accepts."""

    name: str
    label: str
    blocks: frozenset[str]
    """Body blocks this kind may contain. A kind outside its set fails on load."""
    devices: frozenset[str] | None
    """Devices that may print it. None means any device the material allows."""
    events: frozenset[str]
    """Typographic events it may carry, by event name."""
    fallback: str = "any-page"
    """The layout the planner degrades to when no allowed device can print it."""

    brief_able: bool = True
    """Whether the item may print as a brief. A video, an episode or a picture
    story may not: a brief box is a few lines of type, and a poster picture in one
    is either clipped or printed at a size that is not the point."""


ARTICLE = Kind(
    name="article",
    label="a story with body copy",
    blocks=frozenset({"paragraph", "heading", "quote", "list", "image"}),
    devices=None,
    events=frozenset({"drop-cap", "pull-quote", "number-panel"}),
)

PICTURE_STORY = Kind(
    name="picture-story",
    label="a picture with a caption and a short text",
    blocks=frozenset({"image", "paragraph", "heading"}),
    devices=frozenset(
        {
            "opening-pair",
            "picture-column",
            "primary-rail",
            "stacked-bands",
            "quiet-close",
            "photo-band",
            "picture-panel",
            # A continuation page is not a treatment of the item's *kind*: any
            # story split across pages needs somewhere to land.
            "catch-up",
        }
    ),
    events=frozenset({"drop-cap", "pull-quote"}),
    brief_able=False,
)

DATA_REPORT = Kind(
    name="data-report",
    label="a figure and what it measures",
    blocks=frozenset({"paragraph", "heading", "list", "quote"}),
    devices=None,
    events=frozenset({"number-panel", "pull-quote"}),
)

LISTING = Kind(
    name="listing",
    label="a set of entries, printed whole",
    blocks=frozenset({"paragraph", "list"}),
    devices=None,
    events=frozenset(),
    fallback="brief",
)

VIDEO = Kind(
    name="video",
    label="a video",
    blocks=frozenset({"paragraph", "image"}),
    devices=frozenset({"media-panel", "picture-panel", "primary-rail", "quiet-close", "catch-up"}),
    events=frozenset(),
    brief_able=False,
)

AUDIO = Kind(
    name="audio",
    label="an episode of audio",
    blocks=frozenset({"paragraph", "image"}),
    devices=frozenset({"media-panel", "picture-panel", "primary-rail", "quiet-close", "catch-up"}),
    events=frozenset(),
    brief_able=False,
)

KINDS: dict[str, Kind] = {
    kind.name: kind for kind in (ARTICLE, PICTURE_STORY, DATA_REPORT, LISTING, VIDEO, AUDIO)
}


def of(item: Item) -> Kind:
    """The kind of this item, or the article rules when the kind is unknown.

    An unknown kind is a corpus error the loader refuses; this fallback exists so
    a hand-built Item in a test still has rules to obey.
    """
    return KINDS.get(item.kind, ARTICLE)


def check(item: Item) -> list[str]:
    """Every reason this item breaks its own kind. Empty means it is legal."""
    kind = of(item)
    problems = [
        f"{item.id}: block {index} is {block.get('kind')!r}, not allowed for {kind.name!r}"
        for index, block in enumerate(item.body)
        if block.get("kind") not in kind.blocks
    ]
    if item.kind not in KINDS:
        problems.append(f"{item.id}: unknown kind {item.kind!r}")
    return problems


def allows_device(item: Item, device: str) -> bool:
    kind = of(item)
    return kind.devices is None or device in kind.devices


def allows_event(item: Item, event: str) -> bool:
    return event in of(item).events


__all__ = [
    "ARTICLE",
    "AUDIO",
    "DATA_REPORT",
    "KINDS",
    "LISTING",
    "PICTURE_STORY",
    "VIDEO",
    "Kind",
    "allows_device",
    "allows_event",
    "check",
    "of",
]
