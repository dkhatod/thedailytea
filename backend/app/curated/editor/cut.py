"""The editor's cut authority (ADR-0088 amendment 13, amendment 26).

A short article prints whole. A longer article has an ORDERED list of good endings,
latest first; the composer's measured fit takes the first that fits its real page.
The editor's word estimate only pre-filters. This module states no paragraph count as
a format: the floor, the cap and the page-fit depth come from the house style.
"""

from __future__ import annotations

from typing import Literal

from app.curated.contracts.body_cut import BodyCut, CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import WordAtom, printed_atom_words
from app.curated.facts.body_text import legal_start
from app.curated.facts.breaks import state_breaks
from app.curated.facts.words import reading_minutes

#: A break is a good ending when it closes a thought, opens the next section or was
#: put there by the author. A break that trails off or hangs a list open is not one.
GOOD_ENDING_CODES = frozenset({"author_divider", "ends_thought", "before_subhead", "topic_shift"})
BAD_ENDING_CODES = frozenset({"ends_ellipsis", "open_quote"})


def body_atom(item: ItemFacts, index: int) -> WordAtom:
    """The one body atom for a source block, with its role, kind and group."""
    block = item.body[index]
    return WordAtom(
        words=block.words or 0,
        role="body",
        block_kind=block.kind,
        group_id=f"body:{index}",
    )


def body_words(item: ItemFacts, upto: int | None = None) -> int:
    """Facts body words through `upto`, from the one counter's body view.

    From the story's first real paragraph: the chrome a page leaves at the head of a body
    (a username list, a `TL;DR:` summary) is not the article, so no cut prices it and no
    byline states its minutes (M2, ruling 30 Nov 2026).
    """
    end = len(item.body) if upto is None else min(upto + 1, len(item.body))
    start = legal_start(item.body)
    return printed_atom_words(
        [body_atom(item, index) for index in range(start, end)], body_only=True
    )


def paragraphs(item: ItemFacts, upto: int | None = None) -> int:
    """Word-bearing paragraphs in the prefix a cut would print, past the head chrome."""
    end = len(item.body) if upto is None else min(upto + 1, len(item.body))
    start = legal_start(item.body)
    return sum(
        block.kind == "paragraph" and (block.words or 0) > 0 for block in item.body[start:end]
    )


def cut_candidates(
    item: ItemFacts,
    rule: CutRule,
    words_per_minute: int,
    *,
    role: Literal["featured", "lead"] = "featured",
) -> tuple[BodyCut, ...]:
    """Every good ending this editor offers, latest first, above the style's floor.

    The word estimate is a pre-filter only. The composer measures the real page and takes
    the first ending that fits; an ending never wins because it matches a minute window.
    """
    if item.length_issue is not None or item.text_extent != "full":
        return ()
    if item.unrecoverable is not None or not item.body:
        return ()
    total = body_words(item)
    start = legal_start(item.body)
    out: list[BodyCut] = []
    for break_ in state_breaks(
        item.body,
        words_per_minute=words_per_minute,
        topic_shift_min=rule.topic_shift_min,
    ):
        end = break_.after_block
        if end < start:
            continue
        words = body_words(item, end)
        codes = {one.code for one in break_.reasons}
        if words < rule.min_printed_words or paragraphs(item, end) < rule.min_printed_paragraphs:
            continue
        limit = rule.lead_page_fit_words if role == "lead" else rule.page_fit_words
        if words > limit:
            continue
        if not codes & GOOD_ENDING_CODES or codes & BAD_ENDING_CODES:
            continue
        out.append(
            BodyCut(
                kind="at_break",
                end_block=end,
                start_block=start,
                block_indices=tuple(range(start, end + 1)),
                blocks=tuple(item.body[start : end + 1]),
                body_words=words,
                total_words=total,
                break_at=break_,
                reason=Reason(
                    kind="editor",
                    code="editor.cut_candidate",
                    params={"item": item.item_id, "after_block": end, "role": role},
                ),
            )
        )
    # Latest first: length is a virtue when two endings fit (owner, 29 November).
    ordered = sorted(out, key=lambda cut_: cut_.end_block or 0, reverse=True)[: rule.candidate_cap]
    return tuple(ordered)


def choose_cut(
    item: ItemFacts,
    rule: CutRule,
    words_per_minute: int,
    *,
    role: Literal["featured", "lead"] = "featured",
) -> BodyCut | None:
    """This editor's one decision: full when it fits a page, else an ordered cut."""
    if item.length_issue is not None:
        return None
    if item.text_extent != "full" or item.unrecoverable is not None or not item.body:
        return None
    length = item.length.value if item.length is not None else 0
    total = body_words(item)
    if length <= rule.full_print_max_minutes or total <= rule.min_printed_words:
        start = legal_start(item.body)
        return BodyCut(
            kind="full",
            start_block=start,
            block_indices=tuple(range(start, len(item.body))),
            blocks=tuple(item.body[start:]),
            body_words=total,
            total_words=total,
            reason=Reason(kind="editor", code="cut.full", params={"minutes": length}),
        )
    candidates = cut_candidates(item, rule, words_per_minute, role=role)
    if not candidates:
        return None
    chosen = candidates[0]
    endings = tuple(candidate.end_block for candidate in candidates)
    remainder = total - chosen.body_words
    label = "" if remainder < words_per_minute else "labels.body_cut.tail"
    return chosen.model_copy(
        update={
            "endings": endings,
            "label_key": label,
            "reason": Reason(
                kind="editor",
                code="cut.at_break",
                params={
                    "after_block": int(chosen.end_block or 0),
                    "endings": len(endings),
                    "body_words": chosen.body_words,
                    "total_words": total,
                },
            ),
        }
    )


def refusal(item: ItemFacts, rule: CutRule, words_per_minute: int) -> Reason:
    """Why an article with no cut stays a row, never a teaser."""
    if item.length_issue is not None:
        code = "limit.cut.length_untrusted"
    elif item.text_extent != "full" or item.unrecoverable is not None or not item.body:
        code = "limit.cut.no_full_text"
    else:
        code = "limit.cut.no_break"
    return Reason(
        kind="limit",
        code=code,
        params={
            "item_id": item.item_id,
            "minutes": item.length.value if item.length else 0,
            "full_print_max": rule.full_print_max_minutes,
            "words_per_minute": words_per_minute,
        },
    )


def reading_minutes_of(cut: BodyCut, words_per_minute: int) -> int:
    """The source's honest whole-minute total, from the shared cost rule."""
    return reading_minutes(cut.total_words) or 0
