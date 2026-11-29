"""The editor's one body-cut authority (ADR-0088 amendment 13 §3).

A short or medium article prints whole. A long article ends at the highest-scored
legal break in the style's minute window. With no such break the item stays a row;
no path here writes a paragraph count, a "continue" sentence or a printed minute.
"""

from __future__ import annotations

from typing import Literal

from app.curated.contracts.body_cut import BodyCut, CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import WordAtom, printed_atom_words
from app.curated.facts.breaks import state_breaks
from app.curated.facts.words import reading_minutes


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
    """Facts body words through `upto`, from the one counter's body view."""
    end = len(item.body) if upto is None else min(upto + 1, len(item.body))
    return printed_atom_words([body_atom(item, index) for index in range(end)], body_only=True)


def rule_for_role(rule: CutRule, role: Literal["featured", "lead"]) -> CutRule:
    """This style's window for one role, in the shape `choose_cut` already reads."""
    if role == "featured":
        return rule
    return rule.model_copy(
        update={
            "min_printed_minutes": rule.lead_min_printed_minutes,
            "max_printed_minutes": rule.lead_max_printed_minutes,
        }
    )


def choose_cut(item: ItemFacts, rule: CutRule, words_per_minute: int) -> BodyCut | None:
    """The cut this editor owns, or None when the article cannot be seated honestly."""
    if item.length_issue is not None:
        return None
    if item.text_extent != "full" or item.unrecoverable is not None or not item.body:
        return None
    length = item.length.value if item.length is not None else 0
    total = body_words(item)
    if length <= rule.medium_max_minutes:
        return BodyCut(
            kind="full",
            block_indices=tuple(range(len(item.body))),
            blocks=tuple(item.body),
            body_words=total,
            total_words=total,
            reason=Reason(kind="editor", code="cut.full", params={"minutes": length}),
        )
    breaks = [
        break_
        for break_ in state_breaks(item.body, words_per_minute=words_per_minute)
        if rule.min_printed_minutes * words_per_minute
        <= break_.words_before
        <= rule.max_printed_minutes * words_per_minute
    ]
    if not breaks:
        return None
    chosen = max(breaks, key=lambda break_: (break_.score, break_.after_block))
    end = chosen.after_block
    printed = body_words(item, end)
    remainder = total - printed
    label = "" if remainder < words_per_minute else "labels.body_cut.tail"
    return BodyCut(
        kind="at_break",
        end_block=end,
        block_indices=tuple(range(end + 1)),
        blocks=tuple(item.body[: end + 1]),
        body_words=printed,
        total_words=total,
        break_at=chosen,
        reason=Reason(
            kind="editor",
            code="cut.at_break",
            params={
                "after_block": end,
                "score": chosen.score,
                "body_words": printed,
                "total_words": total,
            },
        ),
        label_key=label,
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
            "medium_max": rule.medium_max_minutes,
            "words_per_minute": words_per_minute,
        },
    )


def reading_minutes_of(cut: BodyCut, words_per_minute: int) -> int:
    """The source's honest whole-minute total, from the shared cost rule."""
    return reading_minutes(cut.total_words) or 0
