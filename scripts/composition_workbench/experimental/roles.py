"""What a page is *for*: the six roles an edition can give one.

A device answers "how does this page fit". A role answers "what does this page do
for the edition that its neighbours do not". Without a role a paper is fitted
rather than directed: every page can be full, correct and interchangeable.

Every role here is **earned from material**, and the composer records the reason it
chose one, in the same `{kind, code, params}` shape as every other decision:

- `arrival` — the first page, and it must open the edition.
- `immersion` — the page prints a substantial part of one story, or leaves that
  story with a substantial part still to print. It gives a story room to breathe.
- `contrast` — the page changes texture from the page before it: a different kind
  of material, or a different device family.
- `quiet` — a page of copy at the measure with no panel, band or picture. It
  carries reading without performing for attention.
- `second-moment` — the first page after the opening to give pictures or a panel a
  whole gesture. It rewards turning further into the paper.
- `close` — the last page of the edition. It may be short, and it must end
  deliberately.

A role that cannot be earned is not claimed: a corpus of two-block notices has no
`immersion` and no `second-moment`, and saying so is the honest answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .devices import Draft, PageState
from .plan import PagePlan

ROLES = ("whole", "arrival", "immersion", "contrast", "quiet", "second-moment", "close")
"""The vocabulary. Order is precedence: the first role that is earned wins.

`whole` exists because a one-page edition must welcome, hold and conclude on one
sheet. A role vocabulary that assumes those are three pages forces a two-block
notice into two pages, the second of them nearly empty."""

IMMERSION_BLOCKS = 8
"""Blocks of one story printed, or left to print, before a page counts as immersion."""

VISUAL_DEVICES = frozenset(
    {
        "picture-panel",
        "chart-panel",
        "media-panel",
        "photo-band",
        "picture-column",
        "opening-pair",
        "stacked-bands",
    }
)
"""Devices that give pictures or a figure a gesture of their own."""

MEASURE_DEVICES = frozenset(
    {"text-led", "quiet-close", "catch-up", "any-page", "remainder"}
)
"""Devices that print one run of copy at the measure."""

RAIL_DEVICES = frozenset({"primary-rail", "stacked-bands", "picture-column"})
"""Devices that divide the page: a measure beside a rail, two stories stacked."""

COPY_DEVICES = MEASURE_DEVICES | RAIL_DEVICES
"""Devices that print copy without giving pictures a gesture of their own."""


@dataclass(frozen=True, slots=True)
class Chosen:
    """A role, and the reason it was earned."""

    role: str
    reason: dict[str, Any]

    def as_json(self) -> dict[str, Any]:
        return {"role": self.role, "reason": self.reason}


def _blank_before(roles: tuple[str, ...]) -> bool:
    return bool(roles) and "second-moment" not in roles


def choose(
    m: Any,
    state: PageState,
    draft: Draft,
    *,
    roles: tuple[str, ...],
    material_after: int,
    kinds_after: frozenset[str],
    previous_devices: tuple[str, ...] = (),
) -> Chosen:
    """The rôle this page earns, and why.

    `roles` is the sequence so far, `material_after` the blocks still queued, and
    `kinds_after` the kinds of that material — a *contrast* page needs something
    different to contrast with, not just a different device.
    """
    number = state.number
    here = _kinds_here(m, draft)
    if number == 1 and material_after == 0:
        return Chosen(
            "whole",
            {
                "kind": "role",
                "code": "role-whole",
                "params": {"page": 1, "device": draft.device, "blocks_after": 0},
            },
        )
    if material_after == 0:
        return Chosen(
            "close",
            {
                "kind": "role",
                "code": "role-close",
                "params": {"page": number, "blocks_after": 0},
            },
        )
    if number == 1:
        return Chosen(
            "arrival",
            {
                "kind": "role",
                "code": "role-arrival",
                "params": {"page": 1, "device": draft.device},
            },
        )
    if draft.device in VISUAL_DEVICES and _blank_before(roles):
        return Chosen(
            "second-moment",
            {
                "kind": "role",
                "code": "role-second-moment",
                "params": {"page": number, "device": draft.device, "after": "arrival"},
            },
        )
    if _changes_texture(m, state, draft, roles, here, previous_devices):
        return Chosen(
            "contrast",
            {
                "kind": "role",
                "code": "role-contrast",
                "params": {
                    "page": number,
                    "from": roles[-1],
                    "device": draft.device,
                    "kinds": sorted(here),
                },
            },
        )
    printed = max((region.part.end - region.part.start + 1 for region in draft.regions), default=0)
    if printed >= IMMERSION_BLOCKS or (material_after >= IMMERSION_BLOCKS and _one_story(m, draft)):
        return Chosen(
            "immersion",
            {
                "kind": "role",
                "code": "role-immersion",
                "params": {
                    "page": number,
                    "blocks_printed": printed,
                    "blocks_after": material_after,
                },
            },
        )
    return Chosen(
        "quiet",
        {
            "kind": "role",
            "code": "role-quiet",
            "params": {"page": number, "device": draft.device, "kinds": sorted(here)},
        },
    )


def _kinds_here(m: Any, draft: Draft) -> frozenset[str]:
    from . import kinds

    return frozenset(
        kinds.of(m.scenario.item(region.part.item_id)).name for region in draft.regions
    )


def _one_story(m: Any, draft: Draft) -> bool:
    """Whether the page is mostly one story's copy, rather than a mix of items."""
    stories = [
        region for region in draft.regions if region.role in {"story", "continuation", "lead"}
    ]
    return len({region.part.item_id for region in stories}) == 1 and bool(stories)


def family(device: str) -> str:
    """The shape of page a device makes, so a change of shape is visible."""
    if device in VISUAL_DEVICES:
        return "visual"
    if device in RAIL_DEVICES:
        return "rail"
    return "measure"


def _changes_texture(
    m: Any,
    state: PageState,
    draft: Draft,
    roles: tuple[str, ...],
    here: frozenset[str],
    previous_devices: tuple[str, ...],
) -> bool:
    """A break in a run of one page family, which the reader can see.

    A contrast page exists to break a run: two or more pages of one family, then a
    page of another. A page that merely alternates measure and rail is not a
    contrast, it is oscillation, and calling it one made `contrast` the default
    role and `quiet` vanish. So the run has to be there first.
    """
    if len(previous_devices) < 2:
        return False
    last, before = previous_devices[-1], previous_devices[-2]
    if family(last) != family(before):
        return False
    return family(draft.device) != family(last)


def sequence_problems(pages: tuple[PagePlan, ...], *, visual_kind: bool = False) -> list[str]:
    """What an edition's rhythm gets wrong, in the words of the rule.

    Only what a page-level composer can actually fix is a failure. A run of four
    pages that do the same job is monotony the search should have broken. A run of
    three is noted, not failed, and whether the material offered anything to break it
    with is recorded, so a thin corpus cannot be blamed on the composer.
    """
    problems: list[str] = []
    if not pages:
        return problems
    roles_here = [page.role for page in pages]
    if len(pages) == 1:
        if roles_here[0] != "whole":
            problems.append(f"a one-page edition is {roles_here[0] or 'unroled'}, not a whole page")
        return problems
    if roles_here[0] not in {"arrival", "whole"}:
        problems.append(f"page 1 is {roles_here[0] or 'unroled'}, not the arrival")
    if roles_here[-1] not in {"close", "whole"}:
        problems.append(f"the last page is {roles_here[-1] or 'unroled'}, not the close")

    # A picture buried in a story is not a gesture the page could have made. The
    # rule applies when the edition printed material of a visual kind: a picture
    # story, a video, an episode. Twelve short articles with two pictures are not
    # evidence that a picture page was available.
    if visual_kind and "second-moment" not in roles_here and len(pages) > 4:
        problems.append("pictures were available and no page gave them a gesture")
    return problems


def sequence_notes(pages: tuple[PagePlan, ...]) -> list[str]:
    """Monotony worth seeing on the wall, but not worth failing an edition over."""
    notes: list[str] = []
    roles_here = [page.role for page in pages]
    for index, run, role in _runs(roles_here):
        if run >= 3:
            notes.append(f"{run} {role} pages in a row, ending page {pages[index].number}")
    # Say what is known, not what is inferred. "No page gave a picture a gesture"
    # is a fact about the plan; "the material offered no picture" is a claim about
    # the corpus that this function cannot see.
    if not any(page.device in VISUAL_DEVICES for page in pages):
        notes.append("no page gave a picture or a figure a gesture of its own")
    return notes


def _runs(roles_here: list[str]) -> list[tuple[int, int, str]]:
    """(index, length, role) for the end of every run of two or more."""
    out: list[tuple[int, int, str]] = []
    run = 1
    for index in range(1, len(roles_here)):
        if roles_here[index] == roles_here[index - 1]:
            run += 1
        else:
            if run >= 2:
                out.append((index - 1, run, roles_here[index - 1]))
            run = 1
    if run >= 2:
        out.append((len(roles_here) - 1, run, roles_here[-1]))
    return out


__all__ = [
    "COPY_DEVICES",
    "IMMERSION_BLOCKS",
    "ROLES",
    "VISUAL_DEVICES",
    "Chosen",
    "choose",
    "sequence_notes",
    "sequence_problems",
]
