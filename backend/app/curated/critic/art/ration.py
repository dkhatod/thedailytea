"""The signature's ration: one numeral a spread, one native title a page, one dominant a page.

`docs/art-direction.md` §3: "It is rationed: at most one per spread, and never where the
number is only a count. A signature used everywhere is a pattern; used once a spread it is a
voice." The same paragraph asks each numeral to state the fact it counts, so a numeral with no
number and no item is a decoration.

§8, "What the poster study proved": "One native title per page. The vertical Japanese title is
a signature, like the numeral."

§6: "One dominant per spread, and everything else in two smaller sizes." The spread's own
dominance is `rhythm.dominance`'s; this rule states the page's, which is the reading the
art director takes one page at a time: a page whose two largest pieces stand at one size has
no entry point, however the spread as a whole measures.
"""

from __future__ import annotations

from app.curated.contracts.faces import face_cut

from ..geometry import page_content
from ..piece import TITLE_ROLES, blocks_of
from ..rules.rule_finding import Context, RuleRow
from .art_finding import row, spread_pages, words_of

#: The kinds of piece that claim the reader's eye (art-direction §6): an article's or an
#: opener's block, and a tile that prints a still. A row of previews claims nothing.
CLAIM_KINDS: tuple[str, ...] = ("article", "opener", "tile")

#: The numeral's identity: the primitive role the plane stamps (`PrimitiveRole`).
NUMERAL_ROLE = "numeral"

#: What a title is cut with when the paper has to stop it: an ellipsis, ASCII or typographic.
ELLIPSES: tuple[str, ...] = ("…", "...")


def native_cuts(ctx: Context) -> frozenset[str]:
    """The cuts any scope states for the `native` face role: a title in its own script."""
    cuts = {
        cut
        for scope in ctx.style.faces.roles
        if (cut := face_cut(ctx.style.faces, "native", scope)) is not None
    }
    return frozenset(cuts)


def numeral(ctx: Context) -> list[RuleRow]:
    """Every spread that prints more numerals than the ration, and every numeral with no fact."""
    rows: list[RuleRow] = []
    for spread in spread_pages(ctx.plan.pages):
        stated = [
            (page.n, primitive)
            for page in spread
            for primitive in page.primitives
            if primitive.role == NUMERAL_ROLE
        ]
        if len(stated) > ctx.art.numeral_per_spread:
            rows.append(
                row(
                    ctx,
                    "numeral.over_ration",
                    spread[0].n,
                    count=len(stated),
                    allowed=ctx.art.numeral_per_spread,
                    pages=",".join(str(page_n) for page_n, _one in stated),
                )
            )
        for page_n, primitive in stated:
            if primitive.numbers or primitive.item_id:
                continue
            rows.append(
                row(
                    ctx,
                    "numeral.unstated",
                    page_n,
                    item=primitive.item_id or "",
                    text=words_of(primitive),
                )
            )
    return rows


def native(ctx: Context) -> list[RuleRow]:
    """Every page that prints more native titles for one subject than the ration.

    The ration counts SUBJECTS, not primitives (D35, ruling 3): a two-show diptych prints
    two spines on one page, each under its own show, and that is the ration honoured, not
    broken. One subject printed twice on a page is still reported. A native title that
    names no item is its own subject, because the page states no other evidence.
    """
    cuts = native_cuts(ctx)
    if not cuts:
        return []
    rows: list[RuleRow] = []
    allowed = ctx.art.native_titles_per_page
    for page in ctx.plan.pages:
        stated = [
            primitive
            for primitive in page.primitives
            if primitive.cut in cuts and primitive.type in ("text", "rows")
        ]
        per_subject: dict[str, int] = {}
        for primitive in stated:
            subject = primitive.item_id or ""
            per_subject[subject] = per_subject.get(subject, 0) + 1
        over = {subject: count for subject, count in per_subject.items() if count > allowed}
        if not over:
            continue
        subject, count = max(over.items(), key=lambda one: (one[1], one[0]))
        rows.append(
            row(
                ctx,
                "native.over_ration",
                page.n,
                count=count,
                allowed=allowed,
                subjects=len(per_subject),
                item=subject,
            )
        )
    return rows


def dominant(ctx: Context) -> list[RuleRow]:
    """Every page whose two competing pieces stand at one size: the eye has no entry point.

    The law's dominant is a spread's (§6, and `rhythm.dominance` measures it there). A page's
    own reading is narrower, because a catalogue of rows and a list of previews are *meant* to
    stand at one size: the entry point there is the page's, not a block's. So the rule fires
    on the pages that make a claim on the eye — two or more stills or openers of one kind —
    and stays silent on a list, which no art director would call a lost hierarchy.
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        pieces = [
            one
            for one in blocks_of(page)
            if one.kind in CLAIM_KINDS and (one.picture_px > 0 or one.kind == "opener")
        ]
        ranked = sorted(pieces, key=lambda one: one.area_px, reverse=True)
        if len(ranked) < 2 or ranked[0].area_px <= 0:
            continue
        content = page_content(ctx.frame, page)
        if ranked[0].area_px >= ctx.art.dominance_fill * max(1, content.w * content.h):
            continue
        if ranked[0].area_px >= ctx.art.dominance * ranked[1].area_px:
            continue
        rows.append(
            row(
                ctx,
                "dominant.split",
                page.n,
                largest=ranked[0].area_px,
                next_largest=ranked[1].area_px,
                wanted=ctx.art.dominance,
                kind=ranked[0].kind,
            )
        )
    return rows


__all__ = [
    "CLAIM_KINDS",
    "ELLIPSES",
    "NUMERAL_ROLE",
    "TITLE_ROLES",
    "dominant",
    "native",
    "native_cuts",
    "numeral",
]
