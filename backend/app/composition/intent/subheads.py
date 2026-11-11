"""A numbered subhead inside a story is a subhead, not new material (TASK-DK0321).

`segments` already knows a section mark when it sees one: `_section_title` raises
`boundary.section` for the row that names a section of the *same* story (`4 —
Sacred margins` in `long-read`). The plan printed that row as a section opener, and
the surface drew it as one — 30px, sans, uppercase, tracked, in the accent — so the
paper said a second piece began where none does, in display type. The owner's words:
"so spread apart and hard to read, and it doesn't feel like a subheading with how
large it is."

One decision, one home. A section mark's row is a `heading` — the block kind the
paper already has for a subhead (`capability._TEXT_KINDS`, printed in the headline
face) — and it prints no opener. A piece of genuinely new material (`lede`,
`sponsor`, `closing`, `other`) keeps its opener; that is the distinction the reader
needs, and it is made here rather than by a renderer looking at the words.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from typing import Any, Final

from app.composition.intent.credits import credit_of as credit_of
from app.composition.intent.credits import credit_shaped
from app.composition.intent.segments import KIND_SECTION, MARK_NUMERAL, own_title

__all__ = [
    "SHAPE_ONLY",
    "SUBHEAD_KIND",
    "carries_opener",
    "credit_of",
    "is_subhead",
    "opener_block",
    "separated_credit",
]

#: The block kind a subhead prints as: a heading, never a paragraph.
SUBHEAD_KIND: Final[str] = "heading"

#: The source kinds a section mark may arrive as: a bare paragraph, or a real heading.
_MARKABLE: Final[frozenset[str]] = frozenset({"paragraph", "heading"})


def is_subhead(row: MutableMapping[str, Any], owner: Any) -> bool:
    """Is this row the section mark that opens a section of the story it sits in?

    True exactly when the row is the first block of a `section` piece. The row keeps
    its place in the reading flow and its block index for the ledger; it stops being
    handed to a renderer as the name of new material, and it states the kind the
    surface knows how to set as a subhead.
    """
    # A section numeral alone — `I.`, `II.` — is a subhead, not body copy. Two facts: the block
    # **is** the numeral (`segments.MARK_NUMERAL`, the engine's own spelling for it) and it is
    # alone — the whole block, with no sentence round it. `"I. was not there."` fails the first
    # and stays a paragraph; a numeral mid-page is still a numeral, so its aloneness, not a
    # boundary the engine does not record, is the second fact (ADR-0085 amendment 01).
    if str(row.get("kind") or "") == "paragraph" and MARK_NUMERAL.fullmatch(
        str(row.get("text") or "").strip()
    ):
        row["kind"] = "heading"
        return True
    if getattr(owner, "kind", None) != KIND_SECTION:
        return False
    if row.get("block") != getattr(owner, "start", None):
        return False
    if str(row.get("kind") or "") not in _MARKABLE:
        return False
    row["kind"] = SUBHEAD_KIND
    return True


SHAPE_ONLY: Final[dict[str, str]] = {"kind": "unverified", "code": "credit.shape-only"}

def page_of(pages: Sequence[Any], block: int) -> int | None:
    """The page number that prints this block, from the plan's own ranges."""
    for page in pages:
        for span in getattr(page, "ranges", ()):
            if span.start <= block < span.end:
                return int(page.number)
    return None


def separated_credit(
    row: Mapping[str, Any],
    body: Sequence[Mapping[str, Any]] | None,
    pages: Sequence[Any],
    here: int,
) -> dict[str, Any] | None:
    """A credit whose picture is not on its page: the plate is on an earlier one.

    A page break can land between a picture and the line that names it. The credit is still
    short, still caption-shaped, and there is a picture above it in the source — on the page
    before. That is a record too, not a move: `credit.separated` names both pages, so the plan
    says the association is broken instead of passing the line off as body text (TASK-DK0321).
    """
    block = row.get("block")
    if not isinstance(block, int) or not body or not pages:
        return None
    if str(row.get("kind") or "") not in _MARKABLE:
        return None
    if not credit_shaped(str(row.get("text") or "").strip()):
        return None
    picture = next(
        (index for index in range(block - 1, -1, -1) if str(body[index].get("kind")) == "image"),
        None,
    )
    if picture is None:
        return None
    there = page_of(pages, picture)
    if there is None or there >= here:
        return None
    return {"block": block, "picture": picture, "page": here, "picture_page": there}


def _body_of(contract: Any, page: Any) -> Sequence[Mapping[str, Any]]:
    """The source body of the page's item. `plan._source_body` is the same lookup and cannot be
    imported here (the plan imports this module); the wanted id falls back to the lead's."""
    wanted = getattr(page, "item", None) or getattr(getattr(contract, "lead", None), "item", None)
    items = getattr(getattr(contract, "source", None), "get", lambda *_: [])("items") or []
    return next((item["body"] for item in items if str(item["id"]) == wanted), [])


def opener_block(rows: Sequence[MutableMapping[str, Any]], owner: Any) -> Any:
    """The block that carries the opener naming the run `owner`.

    The run's first row carries it — unless that row is the credit of the picture above,
    because a credit belongs to its plate and an opener printed between them splits the
    association: the reader meets photograph, run label, then the photograph's own words.
    The opener lands on the first row of the run a reader reads *as* the run. A run that
    opens with its own credit keeps the credit as its first row and the opener with it.

    Every shape-only credit in the run is stamped `unverified: credit.shape-only` on the way
    past, wherever it sits: the plan says what the shape suggests and that the source did not
    say it, rather than asserting a caption the payload never carried. Idempotent — the plan
    asks this for every row of a page, and the same record is written each time.
    """
    start, end = getattr(owner, "start", 0), getattr(owner, "end", 0)
    opens = None
    for at, row in enumerate(rows):
        block = row.get("block")
        if not isinstance(block, int) or not start <= block < end:
            continue
        credit = credit_of(row, rows[at - 1] if at else None)
        if credit is not None and not credit["stated"]:
            row["unverified"] = {**SHAPE_ONLY, "params": credit["params"]}
        if credit is None and opens is None:
            opens = block
    return start if opens is None else opens


def carries_opener(
    rows: Sequence[MutableMapping[str, Any]],
    at: int,
    owner: Any,
    head: str | None = None,
    contract: Any = None,
    page: Any = None,
) -> bool:
    """Does the row at `at` carry the opener for the run `owner`? One answer for the plan.

    A page that already states a head does not print the same words again: an opener whose
    name is the page's own head prints the headline twice on the page the reader starts from
    (`long-read` A4 page 1 drew "On having zero motion" as the head, under the deck, and again
    as an opener at 46/18px). The plan knows the head; the surface does not, which is why the
    rule lives here and not in `openerView` (TASK-DK0321).
    """
    pages = getattr(contract, "pages", ())
    here = int(getattr(page, "number", 0))
    separated = separated_credit(rows[at], _body_of(contract, page), pages, here)
    if separated is not None:
        rows[at]["unverified"] = {
            "kind": "unverified",
            "code": "credit.separated",
            "params": separated,
        }
    if rows[at].get("block") != opener_block(rows, owner):
        return False
    if not (head or "").strip():
        return True
    stated = (head or "").strip()
    named = own_title(owner).strip() or str(rows[at].get("text") or "").strip()
    return stated not in (named, str(rows[at].get("text") or "").strip())
