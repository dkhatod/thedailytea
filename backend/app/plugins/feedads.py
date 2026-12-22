"""The feed body ad policy: marker-anchored paid blocks and orphan pictures (ADR-0010)."""

from __future__ import annotations

import re

AD_MARKER = re.compile(
    r"""(?ix)
    ^\s*(?:
        a\s+message\s+from\s+(?:our\s+)?sponsors?
      | (?:now\s+)?a\s+word\s+from\s+our\s+sponsor
      | before\s+our\s+sponsor
      | this\s+post\s+is\s+supported\s+by
      | affiliate\s+links?
      | promo\s+codes?
      | sponsored(?:\s+(?:content|post|message|by))?
      | advertisement
      | paid\s+(?:post|content|partnership)
      | partner\s+content
      | presented\s+by
      | brought\s+to\s+you\s+by
    )\b
    """
)

AD_MARKER_MAX_CHARS = 120
AD_SKIP_BUDGET = 4
AD_IMAGE_ALT = re.compile(r"(?i)\b(?:sponsors?|sponsored|advertis\w*|banner|promo\w*|paid)\b")


def is_ad_marker(block: dict[str, object]) -> bool:
    """Whether a block is a paid-content label a publisher used to announce an ad."""
    if block.get("kind") not in ("heading", "paragraph"):
        return False
    text = block.get("text")
    if not isinstance(text, str):
        return False
    if len(text) > AD_MARKER_MAX_CHARS:
        return False
    return AD_MARKER.search(text) is not None


def prune_ads(blocks: list[dict[str, object]]) -> list[dict[str, object]]:
    """Drop marker-anchored paid blocks.

    A marker announces that what follows is paid. Drop the marker and up to
    `AD_SKIP_BUDGET` following blocks (banner, sponsor copy, break) — or
    fewer, if a heading interrupts the run, since ad runs do not usually end
    with a heading and one signals the article has resumed.

    Trailing promo that has no marker — the podcast CTA, "share this post"
    appeals — reads as prose and is not caught here. That is not a bug: no
    budget size distinguishes "sponsor copy is verbose today" from "article
    prose has begun" without semantic understanding, and every plausible
    budget either leaks the marker block or eats a paragraph of the story.
    The LLM classification pass is the fix for that tier; this pass only
    handles the labelled case.
    """
    out: list[dict[str, object]] = []
    skipping = 0
    for block in blocks:
        if skipping > 0:
            if block.get("kind") == "heading":
                skipping = 0
                out.append(block)
                continue
            skipping -= 1
            continue
        if is_ad_marker(block):
            skipping = AD_SKIP_BUDGET
            continue
        out.append(block)
    return out


def _is_editorial(block: dict[str, object] | None) -> bool:
    """Whether a block is kept copy that supports an adjacent image run."""
    if block is None:
        return False
    kind = block.get("kind")
    text = block.get("text")
    if kind in ("paragraph", "quote", "heading"):
        return isinstance(text, str) and bool(text.strip())
    if kind == "list":
        return bool(block.get("items"))
    return False


def drop_orphan_images(blocks: list[dict[str, object]]) -> list[dict[str, object]]:
    """A run of images survives only with editorial support next to it.

    Support is the block before or after the run: kept prose (paragraph,
    list, quote or heading). Images inside a run do not support each other —
    two adjacent banners are not an article, so a run whose neighbours are all
    dropped has no claim to stay. A banner whose surrounding paid copy was
    pruned goes with it: an unexplained picture between stories is worse than
    a missing one.
    """
    out: list[dict[str, object]] = []
    index = 0
    while index < len(blocks):
        block = blocks[index]
        if block.get("kind") != "image":
            out.append(block)
            index += 1
            continue
        start = index
        while index < len(blocks) and blocks[index].get("kind") == "image":
            index += 1
        before = blocks[start - 1] if start > 0 else None
        after = blocks[index] if index < len(blocks) else None
        if _is_editorial(before) or _is_editorial(after):
            out.extend(blocks[start:index])
    return out
