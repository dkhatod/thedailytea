"""The printed-id policy: what the plan printed, as the once rule and the facts count it.

One home for the print classes (PrintedIds.of_pages in the flow is the page-side
authority): a feature's stream, its rows, a pairing line, an ALSO line, a preview cell, a
From More band, and the plan's committed item set. The reading module re-exports these.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.editorial import ALSO_PRINT_LIMIT, EditorialPlan
from app.curated.contracts.page_plan import PagePlan, Primitive

#: The groups that print an item as a row: a rundown row and a Coming up row alike.
ROW_GROUPS = frozenset({"rundown", "end", "more"})

#: The group that prints an item as one line beside its feature (page kit §5, pairing).
PAIRING_GROUP = "pairing"

#: The group that prints a story member under its principal (ADR a10 §4).
ALSO_GROUP = "also"

#: The pages that are whole pages rather than sections, and print a list, not a print.
LIST_GROUPS = frozenset({"cover", "contents"})


#: The three counted facts of page kit §5's "the numbers", by their group key.
NUMBER_KEYS = ("longest", "shortest", "in_all")


@dataclass(frozen=True)
class Printed:
    """Where one item prints: the groups that print it, and the first page that does."""

    groups: set[str]
    page: int


def group_of(primitive: Primitive) -> str:
    """A primitive's group, without its key: `rundown:read` is a rundown row."""
    return (primitive.group_id or "").split(":", 1)[0]


def words_of(primitive: Primitive) -> str:
    """Every word a primitive prints: its lines, and a picture's own label."""
    parts = [line.text for line in primitive.lines]
    if primitive.alt:
        parts.append(primitive.alt)
    return " ".join(parts)


def _print_class(primitive: Primitive) -> str | None:
    """The print class of a primitive that names an item, or None for an index or note.

    The paper's own printed-id authority (`flow/printed.py::PrintedIds.of_pages`) decides
    what counts as a print: a list (cover, contents), a note and the counted facts are not
    prints. Where the material is set decides the class: a teaser cell is `preview`, a From
    More band is `band`, a row keeps its row group, a pairing and an ALSO line keep theirs,
    and every other page form (a feature's stream, notice, wall, exhibit) is one `features`
    print, which is also what the page's own feature list states.
    """
    group = group_of(primitive)
    if group in LIST_GROUPS or group in ("note", "numbers", "air"):
        return None
    if group == "preview":
        return "band" if (primitive.group_id or "").startswith("preview:band") else "preview"
    if group == "band":
        return "band"
    if group in ROW_GROUPS:
        return "rundown"
    if group in (PAIRING_GROUP, ALSO_GROUP):
        return group
    return "features"


def printed(plan: PagePlan) -> dict[str, Printed]:
    """Each item the plan prints, by the groups and the first page that print it.

    A note and a body primitive name their item too, so only the print classes count: the
    page's feature list and a page form's own item (`features`), its row ids (`rundown`),
    a row primitive, a pairing line, an ALSO line, a preview cell and a From More band. A row
    the page states as a cut story's continuation is the story's own end, not a second print
    (ADR-0117; `flow/more_cuts.py` states `article.cut` with the item).
    """
    found: dict[str, Printed] = {}
    for page in plan.pages:
        for item in page.feats:
            _remember(found, item, "features", page.n)
        # A More row the page states as a cut story's continuation is the story's own end,
        # not a second print (ADR-0117; `flow/more_cuts.py` states `article.cut` with the item).
        continued = {
            str(one.params.get("item")) for one in page.reasons if one.code == "article.cut"
        }
        for item in page.rids:
            if item not in continued:
                _remember(found, item, "rundown", page.n)
        for primitive in page.primitives:
            if primitive.item_id is None:
                continue
            if primitive.item_id in continued and group_of(primitive) == "more":
                continue
            kind = _print_class(primitive)
            if kind is not None:
                _remember(found, primitive.item_id, kind, page.n)
    return found


def _remember(found: dict[str, Printed], item: str, group: str, page: int) -> None:
    """Add one print of an item: its groups, and the first page it appeared on."""
    seen = found.get(item)
    if seen is None:
        found[item] = Printed({group}, page)
    else:
        seen.groups.add(group)


def edition_items(editorial: EditorialPlan) -> set[str]:
    """Every item the editorial plan says the edition prints."""
    return set(edition_pool(editorial))


def edition_pool(editorial: EditorialPlan) -> list[str]:
    """Every item the edition prints, once, in the order the edition states (page kit §5).

    The order is the flow's, and it is not decoration: the counted facts name the edition's
    longest and shortest item, and two items of the same length are a tie the order breaks.
    A set would break that tie by hash, so the critic would name a different item than the
    page prints and report a true fact as wrong.
    """
    order = [
        *editorial.order,
        *(
            line.item_id
            for feature in editorial.features
            for line in feature.also[:ALSO_PRINT_LIMIT]
        ),
        *(item for pairing in editorial.pairings for item in pairing.item_ids),
        *(item for group in editorial.rundown for item in group.item_ids),
        *editorial.coming_up,
    ]
    return list(dict.fromkeys(order))


def edition_candidates(editorial: EditorialPlan) -> set[str]:
    """Every item the paper may offer in More, though the edition commits to fewer.

    `edition_pool` is what the plan places on pages. The rundown's remainder
    (`rundown_more`), the desk plan's own items and the ledger's More lines are the pool
    More may name; a row More prints from that pool is not a foreign body. Nothing the
    paper prints outside both sets is in the edition at all.
    """
    offered: set[str] = set()
    for more in editorial.rundown_more:
        offered.update(more.item_ids)
    for desk in editorial.desks:
        offered.update(desk.item_ids)
    for number in editorial.ledger.numbers.values():
        if number.destination == "More":
            offered.update(number.item_ids)
    return offered
