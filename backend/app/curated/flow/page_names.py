"""What a page calls itself: its section, and the length it states in the running head.

A page's name is a reading of the page: the section mast it prints, then the desk its rows
belong to, then the rundown's own title. The folio and the running head read one answer, so
a News page cannot carry "LONG READS" under it. Split out of `flow.book` so the composer and
the page-naming rule change without growing each other.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .furniture.head import folio
from .item_lengths import length_label
from .page_accent import folio_note


def section_name(style: Style, plan: EditorialPlan, page: Page) -> str:
    """The reading section a page's first feature belongs to, or `The rundown` for its rows.

    `flow.js` takes the section from the first item the page prints: a feature's section is
    the rundown group that names it (`sectionOf`), and every rundown row is tagged
    `The rundown`. A page whose first content is a row therefore names the rundown.

    A paper that prints desks names the desk instead (plan §8.0): a page prints rows of the
    desk it belongs to, and its running head says the section's own name, never "The rundown".
    """
    if page.section == "more":
        return "More"
    # The page's own section mast is its name: a lead belongs to the desk that prints it,
    # so `_desk_of` alone put "LONG READS" under a News page (F1/M6, ruling 30 Nov).
    mast = next(
        (
            " ".join(line.text for line in primitive.lines).strip()
            for primitive in page.primitives
            if (primitive.group_id or "") == "head:page" and primitive.role == "label"
        ),
        "",
    )
    if mast:
        return mast
    desk = desk_of(plan, page)
    if desk is not None:
        return desk
    if not page.feats:
        return style.labels.get("rundown.title", "The rundown") if page.rids else ""
    feature = page.feats[0]
    for group in plan.rundown:
        if feature in group.features or feature in group.item_ids:
            return style.labels.get(f"sections.{group.group_id}", group.group_id)
    # A page that names no group still carries a section: a lead whose item prints on no
    # rundown group wore no name at all and its head drew nothing (F4, day-28 p3).
    return section_word(style, page.section)


def section_word(style: Style, section_id: str) -> str:
    """The paper's own word for a section id, from its style, with a readable fallback."""
    if not section_id:
        return ""
    return style.labels.get(f"sections.{section_id}", section_id.replace("_", " ").title())


def desk_of(plan: EditorialPlan, page: Page) -> str | None:
    """The name of the desk a page prints for, or None on the legacy path (plan §8.0).

    A desk's rows carry the desk's id in their group (`rundown:desk:<id>:<item>`) and its
    front carries it in its own (`desk:<id>`), so the running head reads the page and names
    the section a reader is in.
    """
    for primitive in page.primitives:
        group = primitive.group_id or ""
        desk_id = ""
        if group.startswith("rundown:desk:"):
            desk_id = group.split(":", 3)[2]
        elif group.startswith("desk:"):
            desk_id = group.split(":", 1)[1]
        if desk_id:
            for desk in plan.desks:
                if desk.desk_id == desk_id:
                    return desk.name
    return None


def section_label(
    style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts], page: Page
) -> str:
    """The length of the feature the page's head names, in the paper's words (§5)."""
    if not page.feats:
        return ""
    item = facts.get(page.feats[0])
    return str(length_label(style, item, plan.ledger)) if item is not None else ""


def align_folios(
    style: Style, plan: EditorialPlan, frame: Frame, cuts: Mapping[str, Cut], composed: PagePlan
) -> PagePlan:
    """Draw every folio from the name its page's running head actually printed.

    The head and the folio were computed from one variable, yet a page could end up saying
    "News" at the top and "LONG READS" at the foot: the head is stamped before the desk's own
    line lands on the page, and `section_name` reads the first desk group it finds. This pass
    is the last word on the folio and copies the printed name, so the foot repeats the head
    (W4, ruling 30 Nov 2026). A page with no running head (the phone frame prints none) keeps
    the label its folio already states, re-read from the folio itself, and still takes the
    page's one clause about its accent (ADR-0113 §2).
    """
    pages: list[Page] = []
    for page in composed.pages:
        printed = next(
            (
                " ".join(line.text for line in primitive.lines).strip()
                for primitive in page.primitives
                if (primitive.group_id or "") == "head:page" and primitive.role == "label"
            ),
            "",
        )
        note = _accent_note(page)
        label = printed or _printed_folio_label(page)
        if not label:
            pages.append(page)
            continue
        if not printed and not note:
            pages.append(page)
            continue
        kept = [primitive for primitive in page.primitives if primitive.role != "folio"]
        below = folio(
            style,
            plan,
            frame,
            page.n,
            cuts=cuts,
            section=label,
            cover=page.role == "cover",
            note=note,
        )
        pages.append(page.model_copy(update={"primitives": [*kept, *below]}))
    return composed.model_copy(update={"pages": pages})


def _printed_folio_label(page: Page) -> str:
    """The words a page's own folio already prints at its right, so a re-draw keeps them.

    The folio's three slots are the paper's name, the page's number and the page's label; the
    label is whichever slot still states words that are neither of the first two (a
    continuation page prints none, and a re-draw must not turn its own page number into one).

    A bare number is never a label. A page furnished before a later pass moved it prints the
    number it had then, and reading that number back as the label made a re-draw print two
    numbers: "page 4 prints the folio 4" was really page 4 stating 4 and its old 3 (anime
    look, 1 Dec 2026). The label slot holds words; only `refolio` owns the number.
    """
    words = [
        " ".join(line.text for line in primitive.lines).strip()
        for primitive in page.primitives
        if primitive.role == "folio" and primitive.type == "text"
    ][1:]
    return next(
        (
            word
            for word in reversed(words)
            if word and word != str(page.n) and not word.isdigit()
        ),
        "",
    )


def _accent_note(page: Page) -> str:
    """The folio's one clause for the page's accent, or empty when it prints the house ink."""
    for reason in page.reasons:
        if reason.kind == "accent":
            return folio_note(reason)
    return ""
