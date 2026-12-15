"""What a composed edition says about its sections (split out of `compose.py`).

Three answers, all about sections rather than about the run:

- `probe_pages` — the draft a preview is asked to draw, with the asked-about
  section given one page when it has no length of its own.

- `section_fill` — per section: the pages it may spend, the pages it spent, what
  it placed and what its sources held (docs/paper-flow-design.md §5). The
  preview reads it to tell a quiet section from a broken source; a stored
  edition ignores it.
- `quiet_notes` — one line per quiet section, where the composer charged it
  (ADR-0047). The stored edition prints them, so a reader of a past paper also
  learns that Books had nothing, instead of wondering where it went.

They are here, not in `compose.py`, because that file orchestrates the run and
this one only reads the result: moving them changed no behaviour, and the
existing compose tests are the oracle that says so.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence

from app.composition.layout import LayoutPlan, pages_of
from app.composition.paywall import HeldBack
from app.services.editions import DEFAULT_QUIET


def section_fill(
    layout: Mapping[str, object],
    plan: LayoutPlan,
    available: Mapping[str, int],
    held_back: Mapping[str, tuple[HeldBack, ...]],
    *,
    schema: int,
) -> tuple[Mapping[str, object], ...]:
    """What each section may spend, spent and had to choose from.

    The preview turns this into the sentence under the sheet ("2 of 4 pages —
    your sources hold 9 items since 12 October"), which is what separates a quiet
    section from a broken source (TASK-DK0123). `pages_used` counts the pages a
    section *starts* a unit on, the same rule its allowance is measured by
    (`_over_budget`), so the two numbers are comparable: a page it merely shares
    with the section above, or a page a story continues onto, is not its spend.

    `starts_on` is the letter the section begins at, which is the only thing a
    reader can navigate by. It is derived after the page is solved, never
    authored, and it is `None` for a quiet section: the paper charges it no page
    (ADR-0047), so claiming one would be a map to nowhere.
    """
    started: dict[str, set[str]] = {}
    placed: dict[str, set[uuid.UUID]] = {}
    first_page: dict[str, str] = {}
    for placement in plan.placements:
        if placement.block_start in (0, None):
            started.setdefault(placement.section_key, set()).add(placement.page)
        placed.setdefault(placement.section_key, set()).add(placement.item_version_id)
        # The solve emits placements in reading order, so a section's first
        # placement names the page it starts on.
        first_page.setdefault(placement.section_key, placement.page)

    sections = layout.get("sections")
    out: list[Mapping[str, object]] = []
    for section in sections if isinstance(sections, list) else []:
        if not isinstance(section, Mapping):
            continue
        key = section.get("key")
        if not isinstance(key, str):
            continue
        title = section.get("title")
        used = started.get(key, set())
        out.append(
            {
                "section_key": key,
                "title": title if isinstance(title, str) else key,
                "pages_allowance": pages_of(section, schema),
                "pages_used": len(used),
                "starts_on": first_page.get(key),
                "items_placed": len(placed.get(key, set())),
                "items_available": available.get(key, 0),
                "held_back": [
                    {
                        "source": one.source,
                        "name": one.name,
                        "paid": one.paid,
                        "unverified": one.unverified,
                    }
                    for one in held_back.get(key, ())
                ],
                "quiet": not placed.get(key),
            }
        )
    return tuple(out)


def quiet_notes(layout: Mapping[str, object], plan: LayoutPlan) -> tuple[Mapping[str, object], ...]:
    """The quiet sections' lines, with the copy the layout already owns.

    The composer knows *where* a note goes; the layout knows *what it says*. A
    note repeats neither: its title and its sentence are read from the section,
    so the paper and the settings surface never disagree.
    """
    by_key: dict[str, Mapping[str, object]] = {}
    sections = layout.get("sections")
    for section in sections if isinstance(sections, list) else []:
        if isinstance(section, Mapping) and isinstance(section.get("key"), str):
            by_key[section["key"]] = section
    out: list[Mapping[str, object]] = []
    for note in plan.notes:
        section = by_key.get(note.section_key, {})
        title = section.get("title")
        empty = section.get("empty")
        out.append(
            {
                "section_key": note.section_key,
                "title": title if isinstance(title, str) else note.section_key,
                "text": empty if isinstance(empty, str) else DEFAULT_QUIET,
                "page": note.page,
                "row": note.row,
            }
        )
    return tuple(out)


PROBE_PAGES = 1
"""The pages a preview draws for a section that has no length.

One page is the smallest unit that still shows a shape: a rule, a headline and
the columns under it. Four would show more, but four pages of invented type is a
paper nobody asked to read, so the preview states the number it used and invites
a length instead of guessing big.
"""


def probe_pages(layout: Mapping[str, object], *, subject: str | None) -> Mapping[str, object]:
    """The draft, with the asked-about section given a page if it has no length.

    Only the subject is probed: a section the reader cannot see the question for
    keeps the length it authored, because a proof must not quietly re-shape the
    paper around it.
    """
    if subject is None:
        return layout
    sections = layout.get("sections")
    if not isinstance(sections, Sequence):
        return layout
    schema = layout.get("schema", 1)
    schema = schema if isinstance(schema, int) else 1
    probed: list[object] = []
    changed = False
    for section in sections:
        if (
            isinstance(section, Mapping)
            and section.get("key") == subject
            and pages_of(section, schema) is None
        ):
            section = {**section, "pages": PROBE_PAGES}
            changed = True
        probed.append(section)
    if not changed:
        return layout
    return {**layout, "sections": probed}
