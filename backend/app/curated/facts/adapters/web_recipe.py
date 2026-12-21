"""A declarative recipe page: its method and panel, kept as typed facts.

The plugin states values in its payload (`steps`, `ingredients`, `tools`, `yield`,
`total_time`); this adapter types them and keeps the article facts the feed shape
already has. Until the Procedure form lands, the steps also print as one ordered
list block (owner decision 22: nothing new prints except the recipe steps the
generic adapter dropped). A method with fewer than two steps is not a procedure
and stays a Story; its values are not promoted into a form it cannot fill.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.facts import BodyBlock

from ..adapter_types import Draft, StoredVersion
from ..shape_facts import declared, procedure
from ..words import count_words
from .feed import feed_draft

PLUGIN = "web_recipe"


def draft(version: StoredVersion) -> Draft:
    """A recipe: the feed-shaped article plus its stated method and panel."""
    article = feed_draft(version, whole=None)
    steps, ingredients, tools, makes, total = procedure(version.payload)
    if declared(version.payload) != "procedure" or len(steps) < 2:
        return article
    body = list(article.body)
    stated = [step.text for step in steps]
    if not any(block.kind == "list" and block.items == stated for block in body):
        body.append(BodyBlock(kind="list", items=stated, words=count_words("", stated)))
    return replace(
        article,
        shape="procedure",
        text_extent="full" if article.text_extent == "none" else article.text_extent,
        steps=steps,
        ingredients=ingredients,
        tools=tools,
        makes=makes,
        duration_s=total,
        body=body,
    )
