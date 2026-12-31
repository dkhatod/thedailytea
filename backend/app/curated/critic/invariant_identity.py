"""Identity, repeat and title-policy layout invariants (inspect-only)."""

from __future__ import annotations

import re
from collections import defaultdict

from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.contracts.picture_address import src_key

from .invariant_model import (
    REPEAT_MIN_WORDS,
    REUSE_FAMILIES,
    InvariantFinding,
    _finding,
    _map_rows,
    _norm,
    _short_hash,
    _text_of,
)
from .printed_policy import group_of
from .rules import membership_once
from .rules.rule_finding import Context


def _item_once(ctx: Context, findings: list[InvariantFinding]) -> None:
    _map_rows(
        findings,
        "edition.item_once",
        ctx.plan.frame_id,
        membership_once.once(ctx),
        check="item_once",
    )


def _picture_once(ctx: Context, findings: list[InvariantFinding]) -> None:
    seen: dict[str, list[int]] = defaultdict(list)
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            if primitive.type != "picture" or not primitive.src:
                continue
            if primitive.src.startswith("data:"):
                continue
            key = src_key(primitive.src)
            if key:
                seen[key].append(page.n)
    for key, pages in sorted(seen.items()):
        if len(pages) > 1:
            findings.append(
                _finding(
                    "edition.picture_once",
                    pages[1],
                    ctx.plan.frame_id,
                    value=len(pages),
                    threshold=1,
                    check="picture_once",
                    identity=_short_hash(key),
                    pages=sorted(set(pages)),
                    count=len(pages),
                )
            )


def _text_repeat(ctx: Context, findings: list[InvariantFinding]) -> None:
    seen_sentences: dict[str, list[tuple[int, str]]] = defaultdict(list)
    seen_decks: dict[str, list[int]] = defaultdict(list)
    for page in ctx.plan.pages:
        if page.role not in ("body", "colophon") or page.section in BACK_MATTER_SECTIONS:
            continue
        for primitive in page.primitives:
            if primitive.role == "body" and primitive.kind != "quote":
                if page.role == "body":
                    if not _is_plain_body(primitive, page):
                        continue
                elif page.role == "colophon" and not (primitive.group_id or "").endswith(":note"):
                    continue
                for sentence in re.split(r"(?<=[.!?;])\s+", " ".join(_text_of(primitive).split())):
                    key = _norm(sentence)
                    if len(key.split()) >= REPEAT_MIN_WORDS:
                        seen_sentences[key].append((page.n, _short_hash(key)))
            if primitive.role == "deck":
                key = _norm(_text_of(primitive))
                if len(key.split()) >= 4:
                    seen_decks[key].append(page.n)
    for key, rows in sorted(seen_sentences.items()):
        pages = sorted({one[0] for one in rows})
        if len(rows) > 1:
            findings.append(
                _finding(
                    "edition.text_repeat",
                    pages[-1],
                    ctx.plan.frame_id,
                    value=len(rows),
                    threshold=1,
                    check="sentence_repeat",
                    words=len(key.split()),
                    count=len(rows),
                    pages=pages,
                    hash=rows[0][1],
                )
            )
    for key, pages in sorted(seen_decks.items()):
        if len(pages) > 1:
            findings.append(
                _finding(
                    "edition.text_repeat",
                    pages[-1],
                    ctx.plan.frame_id,
                    value=len(pages),
                    threshold=1,
                    check="standfirst_repeat",
                    words=len(key.split()),
                    count=len(pages),
                    pages=sorted(set(pages)),
                    hash=_short_hash(key),
                )
            )


def _is_plain_body(primitive: Primitive, page: Page) -> bool:
    if page.role != "body":
        return False
    return group_of(primitive) not in REUSE_FAMILIES
