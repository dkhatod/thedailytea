"""Designers: the stances that compose an edition out of an artist's vocabulary.

An artist decides what a page may look like — the palette, the devices, the
events. A designer decides how an edition is *built* from that: what a page costs,
whether a department may start on a sheet another department ended short of, how
willingly the edition spends a page to protect a page's shape.

The stance is data. It is weights plus two knobs, so a new designer is one entry
and a name in the studio, never a branch in the search. That is what lets the
contact sheet run every artist against every designer.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import rules


@dataclass(frozen=True, slots=True)
class Policy:
    """How a designer treats the edition as a whole."""

    page: int | None = None
    """What one more page costs. `None` takes the look's weight."""

    share_sheets: bool = True
    """May a department start on a sheet the previous department ended short of."""

    min_tail: int = 6
    """Rows a shared sheet must find for the next department before it is worth it.
    Below this the opening reads as a fragment, not a department."""

    beam: int = 8
    """States kept per page. A wider beam finds better sequences and costs time."""


@dataclass(frozen=True, slots=True)
class Designer:
    """One composing stance: a name, a stance in words, and its numbers."""

    name: str
    label: str
    stance: str
    weights: dict[str, int]
    policy: Policy

    def weights_for(self, base: rules.Weights) -> rules.Weights:
        """The artist's weights, with the designer's stance laid over them."""
        known = {key: value for key, value in self.weights.items() if key in rules.FIELDS}
        return rules.Weights(**{**{f: getattr(base, f) for f in rules.FIELDS}, **known})


DESIGNERS: tuple[Designer, ...] = (
    Designer(
        name="daily",
        label="Daily desk",
        stance="A balanced sheet: variety over repetition, no page closed short.",
        weights={},
        policy=Policy(),
    ),
    Designer(
        name="imposter",
        label="Imposter",
        stance=(
            "Fits the edition backwards from the last page. A page is expensive, so "
            "material is placed to fill the sheet it is on, and departments share a "
            "sheet rather than open a new one."
        ),
        weights={"page": 170, "leftovers": 34, "extra_item": 26},
        policy=Policy(page=170, share_sheets=True, min_tail=8),
    ),
    Designer(
        name="picture-editor",
        label="Picture editor",
        stance=(
            "Leads with pictures. A plate or a picture column is worth more than a "
            "quiet page, and an event on the page is worth keeping."
        ),
        weights={"picture": 120, "opening": 80, "event": 44, "close": 10},
        policy=Policy(page=70),
    ),
    Designer(
        name="department-keeper",
        label="Department keeper",
        stance=(
            "Keeps every department on its own sheets and every page a distinct "
            "arrangement. Pays a page for a clean break."
        ),
        weights={"variety": 120, "close": 40, "page": 30},
        policy=Policy(page=30, share_sheets=False),
    ),
    Designer(
        name="news-desk",
        label="News desk",
        stance=(
            "Packs the sheet: more stories per page, a harder refusal of a page that "
            "ends short, and only the last sheet allowed to close."
        ),
        weights={"extra_item": 40, "crowd": 8, "page": 120, "leftovers": 40},
        policy=Policy(page=120, min_tail=6),
    ),
)

BY_NAME = {designer.name: designer for designer in DESIGNERS}


def of(name: str) -> Designer:
    return BY_NAME[name]


__all__ = ["BY_NAME", "DESIGNERS", "Designer", "Policy", "of"]
