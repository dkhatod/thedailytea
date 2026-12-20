"""The crowned cast: a department page the judge names as a field of equals opens on its lead.

The owner's rule (19 November): a spread gives the reader one first step, and a page whose
pieces all stand at one size gives none. The judge states that page as a cast of equals
(`critic.rhythm`'s `rhythm.equal_cast`) and the arrangement search pays for it. This module is
the composer's answer to that charge: when the judge names a cast, the department's lead cell is
crowned at ``DOMINANCE`` times the field and the rest step down.

The crown is **the page's own lead**, not a re-ranking: `arrange` hands the filler the item the
equal-form page printed first (`layout.desk_crowned`'s `item`). The crowned band is the
`templates.CROWN` spine: the lead as an asymmetric module at one column's measure (its own
display headline, deck and byline, the still at its native aspect) beside a column of briefs
filled to the module's foot. That fixes the old `crown-cell` band's decapitation - a 646 px
still half-cropped is a horizontal slit through a portrait (the r9 p9 read) - and it keeps the
equal form's item count, because the brief column prints the items the equal form's spine
printed beside the lead. Every other band, and every page the judge did not name, comes from the
page template the department already chose, so only the named spreads reshape.

`pour` hands the filler the page it is composing (`page_number`), because a composed page is
written by the pour and only the pour knows which page of the plan it is.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, fields

from .compose_page import PageFiller
from .makeup_row import MAX_BRIEF_LINES
from .page_templates import CROWN, Frame
from .spine import Measured


@dataclass
class CrownedFiller(PageFiller):
    """A department's pages with the judged cast's lead crowned, the rest unchanged."""

    page_number: Callable[[], int] | None = None
    """The page the pour is composing, asked at composition time: only the pour numbers pages."""

    crowns: Mapping[int, str] = field(default_factory=dict)
    """The page each crown stands on, and the item it crowns: the equal form's own lead."""

    crowned: list[tuple[str, int, str]] = field(default_factory=list)
    """What the crown printed: `(desk_id, page_n, item_id)`, so the edition can state it."""

    companions: list[tuple[str, int, str, int]] = field(default_factory=list)
    """What the crown's brief column printed: `(desk_id, page_n, item_id, lines)` for every
    companion, and the lines its own brief took. A companion that prints fewer than
    `MAX_BRIEF_LINES` lines printed fewer than the equal form's row would have, so the pour
    states that cut beside the crown (`layout.desk_crowned`), because the reader sees it."""

    @classmethod
    def from_filler(
        cls, filler: PageFiller, *, crowns: Mapping[int, str] | None = None
    ) -> CrownedFiller:
        """The same department state, with the crown on top of the page template it chooses."""
        state = {one.name: getattr(filler, one.name) for one in fields(PageFiller)}
        return cls(**state, crowns=dict(crowns or {}))

    def _band_at(self, index: int) -> Frame | None:
        """The crown stands in the page's own first band; every other band is the template's.

        The crown is one band: the equal form's opening spine is replaced, not added to, so the
        crowned page keeps the shape it had and the department's later pages cannot reflow from
        a band count. The lead is moved to the head of the page's material so the crown's left
        column takes it, exactly as the equal form did.
        """
        if index == 0 and self._crowns():
            item_id = self.remaining[0]
            if self.page_number is not None:
                self.crowned.append((self.desk_id, self.page_number(), item_id))
            return CROWN
        return super()._band_at(index)

    def _measure(
        self, frame: Frame, seen: Sequence[str], *, falls_back: bool = True
    ) -> Measured | None:
        """The crown spine, with its brief column recorded as the band prints it.

        The spine itself needs no crown-specific geometry: its left column is the lead's
        module, its right column fills with briefs to the module's foot (`compose_page`), so
        the band holds the equal form's items and its cells stand on one datum without a
        cropped still. This only records which companions printed and how many lines each took,
        which is what the edition states about the words the reader sees.
        """
        measured = super()._measure(frame, seen, falls_back=falls_back)
        if frame is not CROWN or measured is None or self.light:
            return measured
        if self.page_number is None:
            return measured
        page = self.page_number()
        for item_id in measured.taken[1:]:
            lines = self.fill_lines.get(item_id, MAX_BRIEF_LINES)
            self.companions.append((self.desk_id, page, item_id, lines))
        return measured

    def stated(self) -> list[dict[str, str | int]]:
        """The params of every crown this filler printed, and the record is spent.

        Each names the lead it crowned and how many companions its brief column printed. When
        a companion printed fewer lines than a brief row may take, the record also names that
        item and the line count: the reader sees a shorter brief than the equal form printed,
        so the plan says whose words were shortened and by how many lines.
        """
        stated: list[dict[str, str | int]] = []
        for desk_id, page_n, item_id in self.crowned:
            companions = [one for one in self.companions if one[0] == desk_id and one[1] == page_n]
            params: dict[str, str | int] = {"desk": desk_id, "item": item_id, "page": page_n}
            if companions:
                params["companions"] = len(companions)
                cut = next((one for one in companions if one[3] < MAX_BRIEF_LINES), None)
                if cut is not None:
                    params["companion"] = cut[2]
                    params["brief_lines"] = cut[3]
            stated.append(params)
        self.crowned = []
        self.companions = []
        return stated

    def _crowns(self) -> bool:
        """Whether this page is a judged cast and its lead can crown it.

        The page is only crowned when the search named it (`crowns`), the equal form printed
        that item first, and the item is still to print: a crown never re-ranks material and
        never invents a lead. The pinned item moves to the head of the page's material so the
        crown's left column takes it, exactly as the equal form did.
        """
        if self.page_number is None:
            return False
        item_id = self.crowns.get(self.page_number())
        if item_id is None or item_id not in self.remaining:
            return False
        if not self._fits(CROWN.left[0], self.facts[item_id]):
            return False
        self.remaining.remove(item_id)
        self.remaining.insert(0, item_id)
        return True
