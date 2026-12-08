"""A followed topic with no section of its own gets one (ADR-0139).

The style names a template section (`labels["topic.template"]`). For each topic word the pool
states that no style section claims, the paper adds a copy of the template under the same
parent, claiming that word. The copy is data, so every consumer of `style.desks` sees it.
"""

from __future__ import annotations

from collections.abc import Iterable

from app.curated.contracts.style import Style

TEMPLATE_LABEL = "topic.template"


def _claimed(style: Style) -> set[object]:
    return {one.value for row in style.desks for one in row.claim if one.path == "facts.topics"}


def with_topic_desks(style: Style, pool_topics: Iterable[Iterable[str]]) -> Style:
    """The style plus one section per unclaimed topic word, in the order words first appear."""
    template = style.desk_row(style.labels.get(TEMPLATE_LABEL, ""))
    if template is None:
        return style
    known = _claimed(style)
    rows = list(style.desks)
    for words in pool_topics:
        for word in words:
            if word in known:
                continue
            known.add(word)
            # The new section sits after its siblings, and everything below moves down one.
            anchor = max(r.position for r in rows if r.parent == template.parent)
            rows = [
                r.model_copy(update={"position": r.position + 1}) if r.position > anchor else r
                for r in rows
            ]
            rows.append(
                template.model_copy(
                    update={
                        "id": f"topic-{word}",
                        "name": word.replace("-", " ").title(),
                        "position": anchor + 1,
                        "claim": (template.claim[0].model_copy(update={"value": word}),),
                    }
                )
            )
    if len(rows) == len(style.desks):
        return style
    return style.model_copy(update={"desks": tuple(sorted(rows, key=lambda r: r.position))})


def style_for_followed_topics(style: Style, words: Iterable[str]) -> Style:
    """Only followed topics appear as News sub-sections; the style supplies their forms."""
    template = style.desk_row(style.labels.get(TEMPLATE_LABEL, ""))
    if template is None:
        return style
    followed = set(words)
    grown = with_topic_desks(style, (tuple(sorted(followed)),))
    rows = tuple(
        row
        for row in grown.desks
        if not (
            row.parent == template.parent
            and any(predicate.path == "facts.topics" for predicate in row.claim)
            and not any(
                predicate.path == "facts.topics" and predicate.value in followed
                for predicate in row.claim
            )
        )
    )
    return grown.model_copy(update={"desks": rows})
