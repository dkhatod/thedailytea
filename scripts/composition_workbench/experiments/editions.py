"""The ``edition-*`` experiments: three editions of one corpus, scored.

An edition is not a template. It is a **score**: a voice, one device that carries
the page, a rhythm of loud and quiet sheets, and a cover that states the day. The
chooser reads the editions before it — a portfolio — so the paper cannot imitate
itself, which is the difference between a style and a gimmick.

What this experiment can draw today, and what it cannot, is the point:

- a device that is a **page shape** draws: a plate band, a gallery margin, a split
  field, a ribbon. Their regions are placed and measured, and the reader draws
  them (TASK-DK0189, TASK-DK0191).
- a device that is an **ornament** does not draw yet: the issue number and the
  cover have no item to place and the frozen page has no slot for one.
- **voice** — ground, accent, art crop, folio — does not draw yet either: the
  reader has no field to read it from. The score records it and says so.

So the three editions differ in the way the workbench can currently prove: which
device carries them, which sheet it lands on, and the rhythm of their pages.
Every choice carries a structured reason; none of them is prose.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from ..model import Item, Scenario
from ..results import COMPOSED, ExperimentResult, Omission, Page, Rect, Segment
from .shapes import (
    MASTHEAD_ROWS,
    SECTION_SPAN,
    SHAPES,
    SOFT_BOTTOM,
    WIDE,
    _fill_region,
    _Pages,
    _placed,
    _role_of,
    _split,
    best_shape,
)

FAMILY = "editions"
"""The dashboard groups these: one corpus, three scores, one contact sheet."""

DEVICES = ("plate-band", "gallery-margin", "split-field", "ribbon")
"""The devices a page shape can carry today, in the order the chooser prefers."""


@dataclass(frozen=True, slots=True)
class Score:
    """How one edition looks, and why. Frozen with the edition it made."""

    key: str
    device: str
    on_page: int
    """Which sheet the device lands on. A device in a fixed slot is the one trick."""

    rhythm: tuple[str, ...]
    ground: str
    lead: str
    """The story the edition opens with. It is a choice, so it carries a reason."""

    reasons: tuple[dict[str, Any], ...]


@dataclass(frozen=True, slots=True)
class Material:
    """What the corpus gives a chooser to work with. Evidence, never opinion."""

    lead: str
    lead_has_image: bool
    stories: int
    briefs: int
    sections: int
    pictures: dict[str, float]
    """Item id to aspect, for the stories that carry a usable picture."""

    lengths: dict[str, int]
    """Item id to body blocks, so a long story can open the paper."""

    authored_lead: str


def material_of(scenario: Scenario) -> Material:
    lead = next(
        (
            item_id
            for section in scenario.sections
            for block in section.blocks
            if block.style == "lead"
            for item_id in block.item_ids
        ),
        next(iter(scenario.items)),
    )
    stories = sum(
        1
        for section in scenario.sections
        for block in section.blocks
        if block.style not in {"brief", "rail", "compact"}
        for _ in block.item_ids
    )
    briefs = sum(
        1
        for section in scenario.sections
        for block in section.blocks
        if block.style in {"brief", "rail", "compact"}
        for _ in block.item_ids
    )
    pictures = {
        item.id: item.aspect
        for item in scenario.items.values()
        if item.image is not None and item.aspect is not None and 0.55 <= item.aspect <= 2.4
    }
    return Material(
        lead=lead,
        lead_has_image=lead in pictures,
        stories=stories,
        briefs=briefs,
        sections=len(scenario.sections),
        pictures=pictures,
        lengths={item.id: len(item.body) for item in scenario.items.values()},
        authored_lead=lead,
    )


def supported(device: str, material: Material) -> bool:
    """Whether the material can carry this device at all."""
    if device in {"plate-band", "gallery-margin"}:
        return bool(material.pictures)
    if device == "split-field":
        return material.stories >= 2
    return material.briefs >= 1


def choose(history: list[Score], material: Material) -> Score:
    """The next edition's score, from the material and the editions before it.

    The portfolio is the whole point: a device that carried either of the last two
    editions is not offered again, and the opening rhythm may not repeat. When the
    material supports nothing fresh, the chooser says so in the reason instead of
    quietly repeating itself.
    """
    candidates = [device for device in DEVICES if supported(device, material)]
    recent = {score.device for score in history[-2:]}
    fresh = [device for device in candidates if device not in recent]
    reasons: list[dict[str, Any]] = []

    if fresh:
        device = fresh[0]
        reasons.append(
            {
                "kind": "portfolio",
                "code": "device_absent_from_last_two",
                "params": {"device": device, "recent": sorted(recent)},
            }
        )
    elif candidates:
        device = candidates[0]
        reasons.append(
            {
                "kind": "portfolio",
                "code": "every_supported_device_recent",
                "params": {"device": device, "recent": sorted(recent)},
            }
        )
    else:
        device = "split-field"
        reasons.append(
            {
                "kind": "material",
                "code": "nothing_supported",
                "params": {"stories": material.stories, "briefs": material.briefs},
            }
        )

    lead, lead_reason = _lead_for(device, material)
    reasons.append(lead_reason)
    if device in {"plate-band", "gallery-margin"}:
        reasons.append(
            {
                "kind": "material",
                "code": "lead_has_image",
                "params": {"lead": lead},
            }
        )
    if device == "split-field":
        reasons.append(
            {
                "kind": "material",
                "code": "stories_can_pair",
                "params": {"stories": material.stories},
            }
        )
    if device == "ribbon":
        reasons.append(
            {
                "kind": "material",
                "code": "briefs_can_banner",
                "params": {"briefs": material.briefs},
            }
        )

    last_open = history[-1].rhythm[0] if history and history[-1].rhythm else ""
    rhythm = _rhythm_for(device, last_open)
    reasons.append(
        {
            "kind": "portfolio",
            "code": "opening_rhythm_differs",
            "params": {"opening": rhythm[0], "previous": last_open},
        }
    )

    ground = "harbour" if material.lead_has_image else "graphite"
    reasons.append(
        {
            "kind": "material",
            "code": "ground_from_image",
            "params": {"ground": ground, "has_image": material.lead_has_image},
        }
    )
    return Score(
        key=f"edition-{len(history) + 1}",
        device=device,
        on_page=1 if device in {"plate-band", "gallery-margin"} else 2,
        rhythm=tuple(rhythm),
        ground=ground,
        lead=lead,
        reasons=tuple(reasons),
    )


def _lead_for(device: str, material: Material) -> tuple[str, dict[str, Any]]:
    """Which story opens the edition, and what in the material earned it.

    An image-led device opens on the strongest picture, a typographic device on the
    longest story, and a banner on the story the sections already open with. The
    choice is the difference between an edition made for today's material and one
    made by a template.
    """
    if device in {"plate-band", "gallery-margin"} and material.pictures:
        lead = max(material.pictures, key=lambda item: material.pictures[item])
        return lead, {
            "kind": "material",
            "code": "strongest_picture",
            "params": {"lead": lead, "aspect": round(material.pictures[lead], 3)},
        }
    if device == "split-field":
        lead = max(material.lengths, key=lambda item: material.lengths[item])
        return lead, {
            "kind": "material",
            "code": "longest_story_opens",
            "params": {"lead": lead, "blocks": material.lengths[lead]},
        }
    return material.authored_lead, {
        "kind": "material",
        "code": "authored_lead_opens",
        "params": {"lead": material.authored_lead},
    }


def _rhythm_for(device: str, last_open: str) -> list[str]:
    """The sequence of sheets. The opening differs from the previous edition's."""
    opening = {
        "plate-band": "plate",
        "gallery-margin": "margin",
        "split-field": "split",
        "ribbon": "band",
    }[device]
    if opening == last_open:
        opening = "split" if opening != "split" else "band"
    return [opening, "wide", "split", "wide", "split"]


def _opening(
    pages: _Pages,
    score: Score,
    lead: Item,
    stories: list[list[Any]],
    briefs: list[Item],
    role_of: dict[str, str],
    section_of: dict[str, str],
) -> tuple[list[Segment], int]:
    """The edition's first sheet, as its device asks for it.

    A device is a *measure*, not a picture trick: the reader prints a lead's plate
    with the lead's own run, so a device chooses the width the text sets at and what
    shares the band with it. That is the difference this experiment can prove; a
    cover or an issue number needs an ornament slot the frozen page does not have.
    """
    row = MASTHEAD_ROWS
    segments: list[Segment] = []
    main_span = 12 if score.device in {"plate-band", "ribbon"} else 8
    margin_span = SECTION_SPAN - main_span

    if score.device == "ribbon" and briefs:
        item = briefs[0]
        height = pages.height(item, SECTION_SPAN, "brief", 0, len(item.body) - 1)
        segments.append(
            _placed(
                item,
                0,
                len(item.body) - 1,
                "brief",
                SECTION_SPAN,
                Rect(row, 0, SECTION_SPAN, height),
            )
        )
        briefs.pop(0)
        row += height

    if margin_span:
        page_section: list[str | None] = [section_of.get(lead.id)]
        if score.device == "split-field" and len(stories) > 1:
            # A paired opening: the second story takes the narrow column, and the
            # cursor it reaches is put back in the queue so it never prints twice.
            second = [stories[1]]
            page_section[0] = section_of.get(second[0][0].id)
            margin = _fill_region(
                pages,
                margin_span,
                main_span,
                row,
                pages.capacity,
                second,
                [],
                role_of,
                section_of,
                page_section,
            )
            if second and second[0][1] > 0:
                stories[1] = second[0]
            elif not second:
                stories.pop(1)
        else:
            margin = _fill_region(
                pages,
                margin_span,
                main_span,
                row,
                pages.capacity,
                [],
                briefs,
                role_of,
                section_of,
                page_section,
                brief_limit=2,
                only_section=page_section[0],
            )
        segments.extend(margin)

    page_section = [section_of.get(lead.id)]
    main = _fill_region(
        pages,
        main_span,
        0,
        row,
        pages.capacity,
        stories,
        briefs,
        role_of,
        section_of,
        page_section,
    )
    segments.extend(main)
    used = max((segment.rect.row + segment.rect.rows for segment in segments), default=row)
    return segments, used


def compose_one(scenario: Scenario, score: Score) -> ExperimentResult:
    from .shapes import _paginate

    pages_of = _Pages(scenario)
    pages: list[Page] = []
    omissions: list[Omission] = []
    decisions: list[str] = []

    role_of = {
        item_id: _role_of(section, scenario.item(item_id))
        for section in scenario.sections
        for block in section.blocks
        for item_id in block.item_ids
    }
    section_of = {
        item_id: section.key
        for section in scenario.sections
        for block in section.blocks
        for item_id in block.item_ids
    }
    lead_items: list[Item] = []
    briefs: list[Item] = []
    for section in scenario.sections:
        lead, section_briefs, stories = _split(section, scenario)
        lead_items.extend(lead)
        briefs.extend(section_briefs)
        for story in stories:
            lead_items.append(story)

    lead = scenario.item(score.lead)
    stories: list[list[Any]] = [
        [lead, 0],
        *[[item, 0] for item in lead_items if item.id != lead.id],
    ]
    opening, used = _opening(pages_of, score, lead, stories, briefs, role_of, section_of)
    pages.append(Page(number=1, segments=tuple(opening), shape=score.rhythm[0]))
    decisions.append(f"{score.key}: {score.device} opens the paper as a {score.rhythm[0]} sheet")

    # The measure below the device: the lead continues, then the rest of the paper.

    number = 1
    while stories or briefs:
        number += 1
        shape = best_shape(
            pages_of,
            WIDE if number % 2 else SHAPES["eight-four"],
            stories,
            briefs,
            role_of,
            section_of,
        )
        if number > 1 and used < pages_of.capacity - SOFT_BOTTOM:
            decisions.append(f"{score.key}: page {number - 1} ends at row {used}")
        page, used = _paginate(
            pages_of,
            shape,
            stories,
            briefs,
            role_of,
            section_of,
            first=False,
            # The section title prints inside the placement that opens it, so the
            # sheet reserves nothing above its first unit.
            top_rows=0,
        )
        if not page.segments:
            item = stories.pop(0)[0] if stories else briefs.pop(0)
            role = role_of.get(item.id, "story")
            height = pages_of.capacity
            page = Page(
                number=number,
                segments=(
                    _placed(
                        item,
                        0,
                        len(item.body) - 1,
                        role,
                        SECTION_SPAN,
                        Rect(0, 0, SECTION_SPAN, height),
                    ),
                ),
                shape="oversize",
            )
            omissions.append(
                Omission(
                    item_id=item.id,
                    code="taller-than-a-page",
                    detail="one block does not fit a page; printed alone",
                )
            )
            used = height
        pages.append(replace(page, number=number, shape=shape.name))

    # Parts, so a continuation prints as one.
    by_item: dict[str, list[Segment]] = {}
    for page in pages:
        for segment in page.segments:
            by_item.setdefault(segment.item_id, []).append(segment)
    fixed: list[Page] = []
    for page in pages:
        segments = []
        for segment in page.segments:
            parts = len(by_item[segment.item_id])
            index = by_item[segment.item_id].index(segment) + 1
            segments.append(replace(segment, part=index, parts=parts))
        fixed.append(replace(page, segments=tuple(segments)))

    decisions.extend(
        f"{score.key}: {reason['kind']}/{reason['code']} {reason['params']}"
        for reason in score.reasons
    )
    return ExperimentResult(
        name=score.key,
        label=f"{score.key}: {score.device}, {score.ground} ground",
        caveat=(
            "One edition of a scored family, drawn by the production reader. It shows "
            "which device carries the paper and how its sheets are filled; it cannot show "
            "the ground, the cover or an issue number, because the frozen page has no "
            "field for them (the ADR in TASK-DK0192's definition)."
        ),
        pages=tuple(fixed),
        omissions=tuple(omissions),
        decisions=tuple(decisions),
        status=COMPOSED,
    )


def compose_sequence(scenario: Scenario) -> list[ExperimentResult]:
    """Three editions in order, each chosen with the ones before it in memory."""
    history: list[Score] = []
    results: list[ExperimentResult] = []
    material = material_of(scenario)
    for _ in range(3):
        score = choose(history, material)
        results.append(compose_one(scenario, score))
        history.append(score)
    return results


_NAMES = ("one", "two", "three")


class _Edition:
    """One member of the family, as the workbench registry wants it."""

    ordinal = 0

    @property
    def NAME(self) -> str:
        """The registry reads NAME/LABEL/CAVEAT as attributes, not as a method."""
        return f"edition-{_NAMES[self.ordinal]}"

    @property
    def LABEL(self) -> str:
        return (
            "Editions: one corpus, three scores, one contact sheet"
            if self.ordinal == 0
            else f"Editions, edition {_NAMES[self.ordinal]}"
        )

    @property
    def CAVEAT(self) -> str:
        return (
            "A scored edition, drawn by the production reader. Device and rhythm are "
            "proved; voice, cover and issue number are recorded in the score but not "
            "yet drawable."
        )

    def compose(self, scenario: Scenario) -> ExperimentResult:
        return compose_sequence(scenario)[self.ordinal]


def _make(ordinal: int) -> _Edition:
    edition = _Edition()
    edition.ordinal = ordinal
    return edition


EXPERIMENTS = {
    f"edition-{name}": _make(ordinal) for ordinal, name in enumerate(("one", "two", "three"))
}


__all__ = [
    "EXPERIMENTS",
    "FAMILY",
    "Score",
    "choose",
    "compose_one",
    "compose_sequence",
    "material_of",
]
