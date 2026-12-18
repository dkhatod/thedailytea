"""The closed page facts the checks reader resolves, split from `checks.py`.

Resolving a page fact and testing a predicate are one responsibility; the axes, the judge
and its findings are another. `checks.py` re-imports these three names.
"""

from __future__ import annotations

from app.curated.contracts.common import JsonScalar
from app.curated.contracts.form_route import passes_predicate
from app.curated.contracts.judge_axis import CheckPath, CheckPredicate
from app.curated.contracts.page_plan import PagePlan

from .piece import blocks_of
from .reading import printed
from .rhythm import DOMINANCE


def _lead_id(plan: PagePlan) -> str | None:
    return next(
        (
            str(one.params["item"])
            for one in plan.findings
            if one.code == "editor.lead_eligible" and one.params.get("item")
        ),
        None,
    )


def _resolve(plan: PagePlan, path: CheckPath) -> object:
    """Resolve one closed page fact from what the reader will draw."""
    pages = plan.pages
    if path == "lead.stated":
        lead = _lead_id(plan)
        return lead is not None and any(
            one.code == "editor.lead_eligible" and one.params.get("item") == lead
            for one in plan.findings
        )
    if path == "lead.dominant":
        lead = _lead_id(plan)
        if lead is None:
            return False
        for page in pages:
            ranked = sorted(blocks_of(page), key=lambda one: one.area_px, reverse=True)
            if len(ranked) < 2:
                continue
            if ranked[0].item_id == lead and ranked[0].area_px >= DOMINANCE * ranked[1].area_px:
                return True
        return False
    if path == "lead.not_repeated":
        # The lead is not printed twice: one story, one print. The plan's own print record
        # (`critic.reading.printed`) says how an item prints — its page's features, a row, a
        # pairing line, an ALSO line — so a title, a deck or a note that merely *names* the
        # lead is not a second print. This check counted naming until 7 Dec 2026 (`TITLE_ROLES`
        # primitives naming the lead): on one real page that was the cover's title, the rail's
        # note heading and the lead's own headline, three "prints" of one story. A lead printed
        # as a feature *and* as a row still states two groups and still fails.
        lead = _lead_id(plan)
        if lead is None:
            return False
        mark = printed(plan).get(lead)
        return mark is None or len(mark.groups) <= 1
    if path == "page.owns_one_feature":
        return any(
            len({one.item_id for one in blocks_of(page) if one.item_id}) == 1 for page in pages
        )
    pictures = [one for page in pages for one in page.primitives if one.type == "picture"]
    if path == "picture.focus_known":
        return bool(pictures) and all(one.picture_item_id is not None for one in pictures)
    if path == "picture.whole_frame":
        return bool(pictures) and all(
            one.picture_scale is None or (one.picture_scale.factor or 1.0) <= 1.0
            for one in pictures
        )
    if path == "picture.native_aspect":

        def native(one):
            scale = one.picture_scale
            if scale is None or scale.native_px is None:
                return None
            return scale.native_px[0] / scale.native_px[1]

        stated = [one for one in pictures if native(one) is not None]
        return bool(stated) and all(
            abs(one.w_px / one.h_px - (native(one) or 0)) < 0.02 for one in stated
        )
    if path == "form.mark":
        return tuple(
            str(one.form.kicker or one.form.plane or "mark")
            for page in pages
            for one in page.primitives
            if one.form is not None
        )
    if path == "form.effect":
        return tuple(
            code
            for page in pages
            for one in page.primitives
            if one.form is not None
            for code in one.form.effects
        )
    raise ValueError(f"an undeclared page fact reached the checks reader: {path!r}")


def _passes(predicate: CheckPredicate, value: object) -> bool:
    """Presence on a boolean page fact means the fact is true, not merely stated."""
    if isinstance(value, bool) and predicate.op in ("present", "absent"):
        return value if predicate.op == "present" else not value
    return passes_predicate(predicate, value)


def _observed(value: object) -> JsonScalar:
    if isinstance(value, bool):
        return value
    if isinstance(value, (str, int, float)):
        return value
    return ",".join(str(one) for one in value) if isinstance(value, tuple) else str(value)
