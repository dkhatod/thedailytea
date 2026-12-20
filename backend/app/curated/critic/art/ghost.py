"""The ghost test: remove every picture and every word, and the same skeleton remains.

`docs/art-direction.md` §1: "the skeleton that remains (margins, baseline, running head,
folio) is the same on every page of the edition, in every section, on the paper stock and on
the dark stock. Tolerance: zero." The test reads type and furniture only, so this rule reads
the three things the plan states about furniture — where it stands, what it prints, and in
which face — and compares every page with the edition's own most common skeleton.

Four findings, and no more than four kinds:

- `ghost.moved`: a page whose head or foot furniture stands somewhere else.
- `ghost.face_changed`: a page whose furniture is set in another face or size.
- `ghost.absent`: a body page that prints no running head words at all.
- `ghost.hand_changed`: one edition-level finding, when the paper's furniture cut is not the
  face row the house hand names (`faces.roles.house.furniture`). One finding, because the
  cause is one data row; fifteen findings would say the same thing fifteen times.

The head is read in two pieces, because the law gives them different jobs: the **words** of
the running head, and the **rule** under them. A page that prints the rule but no words is
not "furniture that moved" — it is a page with no running head, and §4 says why that matters:
"Each movement opens on a page that states it: the section flag on the first page, a thin
running head after." So a page that states a flag (`masthead`) is a movement's opener and
needs no thin head; a body page that states neither is `ghost.absent`, and the page's other
head pieces are not judged, because the cause is already named.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from app.curated.contracts.faces import face_cut
from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_plan import Page

from ..geometry import HEAD_ROLES, Box, boxes_of, folio_band, head_band
from ..rules.rule_finding import Context, RuleRow
from .art_finding import row

#: Group stems the compositor stamps on the running head (`critic.piece.FURNITURE_GROUPS`
#: names the same convention). A head is furniture by its stamp, not by its role, because a
#: `label` also sets a desk's meta line.
HEAD_STEMS: tuple[str, ...] = ("head", "running-head")

#: The role the folio's row prints in, and the role a movement's opener names itself in.
FOOT_ROLE = "folio"
FLAG_ROLE = "masthead"

#: The head's own pieces. The words and the rule are measured apart: a missing head's rule
#: would otherwise be reported as "furniture that moved", which is the same defect twice.
HEAD_WORDS = "head"
HEAD_RULE = "head-rule"
FOOT = "foot"

#: What a piece of furniture states, and what the ghost test compares: position, size, face.
Signature = tuple[int, int, int, int, int, str]


def _stem(group_id: str | None) -> str:
    """A group id's stem: `head:page` is a head."""
    return (group_id or "").split(":", 1)[0]


def _signature(box: Box) -> Signature:
    """One furniture box as the five numbers and the one name the skeleton compares."""
    primitive = box.primitive
    if primitive is None:  # pragma: no cover - the caller only hands furniture
        raise ValueError("a furniture signature needs the primitive it came from")
    return (
        int(box.x),
        int(box.y),
        int(box.w),
        int(box.h),
        int(primitive.size_px or 0),
        primitive.cut or "",
    )


def furniture(ctx: Context, page: Page) -> dict[str, tuple[Signature, ...]]:
    """One page's furniture, by piece: the head's words, the head's rule and the foot's row."""
    head, foot = head_band(ctx.frame, page), folio_band(ctx.frame, page)
    pieces: dict[str, list[Box]] = {}
    for box in boxes_of(page):
        primitive = box.primitive
        if primitive is None:
            continue
        stamped = _stem(primitive.group_id) in HEAD_STEMS
        if stamped and primitive.type == "rule":
            pieces.setdefault(HEAD_RULE, []).append(box)
        elif stamped and head is not None and head.overlap_px(box)[1] >= box.h:
            pieces.setdefault(HEAD_WORDS, []).append(box)
        elif primitive.role == FOOT_ROLE or (
            primitive.type == "rule" and foot is not None and foot.overlap_px(box)[1] >= box.h
        ):
            pieces.setdefault(FOOT, []).append(box)
    return {
        piece: tuple(sorted(_signature(box) for box in boxes)) for piece, boxes in pieces.items()
    }


def _modal(seen: Sequence[tuple[str, tuple[Signature, ...]]]) -> dict[str, tuple[Signature, ...]]:
    """The skeleton most pages print, per piece: the edition's own hand."""
    counts: Counter[tuple[str, tuple[Signature, ...]]] = Counter(seen)
    modal: dict[str, tuple[Signature, ...]] = {}
    for (piece, signature), _count in counts.most_common():
        modal.setdefault(piece, signature)
    return modal


def _moved(one: Signature, other: Signature, tolerance: int) -> bool:
    """Whether two signatures stand in different places on the page."""
    return any(abs(a - b) > tolerance for a, b in zip(one[:4], other[:4], strict=True))


def _faced(one: Signature, other: Signature) -> bool:
    """Whether two signatures print in a different size or a different cut."""
    return one[4:] != other[4:]


def _describe(signature: Sequence[Signature]) -> str:
    """A skeleton as one readable string for a finding's params: `74,1078,98x11|…`."""
    return "|".join(f"{x},{y},{w}x{h}" for x, y, w, h, *_rest in signature)


def _face_of(signature: Sequence[Signature]) -> str:
    """The cuts a piece prints in, in one string."""
    return ",".join(sorted({cut for *_rest, cut in signature if cut}))


def ghost(ctx: Context) -> list[RuleRow]:
    """Every page whose furniture leaves the edition's own skeleton, and the hand's face."""
    seen = [
        (piece, signature)
        for page in ctx.plan.pages
        for piece, signature in furniture(ctx, page).items()
    ]
    if not seen:
        return []
    modal = _modal(seen)
    tolerance = ctx.art.ghost_tolerance_px
    rows: list[RuleRow] = []
    rows.extend(_absent(ctx, modal))
    for page in ctx.plan.pages:
        pieces = furniture(ctx, page)
        if _is_opener(page):
            continue
        words_absent = page.role in HEAD_ROLES and HEAD_WORDS not in pieces
        for piece, signature in sorted(pieces.items()):
            if words_absent and piece in (HEAD_WORDS, HEAD_RULE):
                continue
            wanted = modal.get(piece)
            if wanted is None:
                continue
            if _moved(signature[0], wanted[0], tolerance):
                rows.append(
                    row(
                        ctx,
                        "ghost.moved",
                        page.n,
                        piece=piece,
                        expected=_describe(wanted),
                        observed=_describe(signature),
                    )
                )
            if _faced(signature[0], wanted[0]):
                rows.append(
                    row(
                        ctx,
                        "ghost.face_changed",
                        page.n,
                        piece=piece,
                        expected=_face_of(wanted),
                        observed=_face_of(signature),
                    )
                )
    rows.extend(_hand(ctx, seen))
    return rows


def _absent(ctx: Context, modal: dict[str, tuple[Signature, ...]]) -> list[RuleRow]:
    """One finding per run of pages that print no running head: the reader's own reading.

    §4 asks for "a thin running head after" the opener, so a page without one is a page whose
    movement the reader has to remember. The run is one finding because the cause is one: a
    composer that stops printing the head keeps stopping, and six findings would say it six
    times.
    """
    if HEAD_WORDS not in modal:
        return []
    runs: list[list[Page]] = []
    for page in ctx.plan.pages:
        missing = (
            page.role in HEAD_ROLES
            and HEAD_WORDS not in furniture(ctx, page)
            and not _is_opener(page)
            and not _is_sheet(ctx, page)
        )
        if not missing:
            runs.append([])
            continue
        if not runs:
            runs.append([page])
        elif runs[-1]:
            runs[-1].append(page)
        else:
            runs.append([page])
    rows: list[RuleRow] = []
    for run in (one for one in runs if one):
        rows.append(
            row(
                ctx,
                "ghost.absent",
                run[0].n,
                piece=HEAD_WORDS,
                count=len(run),
                pages=",".join(str(page.n) for page in run),
                role=run[0].role,
            )
        )
    return rows


def _is_sheet(ctx: Context, page: Page) -> bool:
    """Whether the page states that it prints no thin head: it is a back room or a whole sheet.

    More and the colophon draw their own heads in their own bodies; a section the style's
    `beat.sheet_sections` names is a whole sheet (a rest, a desk's cinema or wall page) and the
    flow prints no running head on it. The page states it by its section, a style row, so the
    critic reads the statement and does not guess from the picture.
    """
    sheets = ctx.style.beat.sheet_sections if ctx.style.beat is not None else ()
    return page.section in BACK_MATTER_SECTIONS or page.section in sheets


def _is_opener(page: Page) -> bool:
    """Whether the page opens its movement: it states the section's flag, so it needs no head.

    Art-direction §4: "the section flag on the first page, a thin running head after". The
    flag prints in the `masthead` role, so a page that sets one is an opener and the ghost
    test does not ask it for a running head.
    """
    return any(primitive.role == FLAG_ROLE for primitive in page.primitives)


def _hand(ctx: Context, seen: Sequence[tuple[str, tuple[Signature, ...]]]) -> list[RuleRow]:
    """One finding when the edition's furniture cut is not the style's house furniture face.

    `faces.roles.house.furniture` is the row §1 and §8 say the house hand never changes, and a
    paper prints one face for its own marks. When the pages print another cut, the sheet and
    the page disagree, and one finding names the row to fix.
    """
    house = face_cut(ctx.style.faces, "furniture")
    if house is None:
        return []
    printed = Counter(cut for _piece, signature in seen for *_rest, cut in signature if cut)
    if not printed or printed.most_common(1)[0][0] == house:
        return []
    return [
        row(
            ctx,
            "ghost.hand_changed",
            None,
            expected=house,
            observed=printed.most_common(1)[0][0],
            cuts=len(printed),
        )
    ]


__all__ = [
    "FLAG_ROLE",
    "FOOT",
    "FOOT_ROLE",
    "HEAD_RULE",
    "HEAD_STEMS",
    "HEAD_WORDS",
    "furniture",
    "ghost",
]
