"""The addresses one item's picture may be served at: its own, and the sizes its host publishes.

The picture route's scope used to be a plain substring test — "does this address appear in the
item's stored payload". That is right for the address the plugin stored and wrong for every size
the page prints: `facts.pictures` offers the ladder a host's rule row publishes (ADR-0121 D164),
so the plan prints `…$s_!PEEO!,w_613,…` for a picture ingest stored as `…$s_!HYKn!,w_1600,…`. The
route answered 404 and the page printed a dashed `NO PICTURE` on a measured lead (a reader's
paper, 2026-12-02; reproduced by calling `pictures.served_for` directly).

The scope stays provable without a substring test, because every address the page may print is a
**function of an address the item states**, through our own data table:

- the stated address itself;
- a published form of it (`rendition_rules.json`'s ladder rows);
- the same address asking its host for a width (`exact_for`, D164's exact ask).

No URL from prose, no URL from another host, and no URL of another item's picture can pass: each
candidate is rebuilt from a stated address and compared exactly.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.curated.contracts.renditions import exact_sized, forms_for

#: A host's width directive, in either of the two shapes we see in the wild: a query parameter
#: (`?w=1200`, `,w_728`) and a path segment (`/w_728,` — substackcdn's form, which the query regex
#: alone missed, so the page asked for a size the route could not prove and printed a dashed
#: `NO PICTURE` on a picture it was serving correctly).
_WIDTH_DIRECTIVE = re.compile(r"(?<![0-9])[?&,/](?:w|width)[_=](?P<width>\d{1,5})(?![0-9])")


def width_in(url: str) -> int | None:
    """The width this address asks a resampling host for, or `None` when it names none."""
    matches = list(_WIDTH_DIRECTIVE.finditer(url))
    if not (not matches):
        return None
    return int(matches[-1].group("width"))


def stated_pictures(payloads: Iterable[Mapping[str, Any]]) -> frozenset[str]:
    """Picture-route addresses, including typed body figures, never arbitrary prose.

    Cut-outs have their own narrower scope. The picture route must also prove an
    article figure's resized address because the page prints those figures directly.
    """
    from app.services.cutouts import picture_urls

    found: set[str] = set()
    for payload in payloads:
        found.update(picture_urls((payload,)))
        body = payload.get("body")
        if not isinstance(body, list):
            continue
        for block in body:
            if not isinstance(block, Mapping) or block.get("kind") != "image":
                continue
            url = block.get("url")
            if isinstance(url, str) and url:
                found.add(url)
            best = block.get("best_form")
            if isinstance(best, Mapping):
                url = best.get("url")
                if isinstance(url, str) and url:
                    found.add(url)
    return frozenset(found)


def addresses_for(stated: Iterable[str]) -> frozenset[str]:
    """Every address the page may print for these stated pictures: the stated ones and ladders."""
    allowed: set[str] = set()
    for address in stated:
        allowed.add(address)
        allowed.update(one.url for one in forms_for(address))
    return frozenset(allowed)


def is_this_picture(stated: Iterable[str], url: str) -> bool:
    """Whether `url` is one of these pictures, at the size the page asked for.

    Reads exactly like the picture route's question: "may this reader have this file for this
    item". A width rewrite is rebuilt from the stated address and compared whole, so the answer
    never rests on a prefix or a token that happens to match.
    """
    if not isinstance(url, str) or not url.strip():
        return False
    width = None
    for address in stated:
        if url == address:
            return True
        if any(one.url == url for one in forms_for(address)):
            return True
        if width is None:
            width = width_in(url)
        if width is not None:
            sized = exact_sized(address, width)
            if sized is not None and sized[0] == url:
                return True
    return False


class ScopedPictures:
    """The route's scope as the reader reaches it: the cheap read first, then the proof.

    `PictureScopeRepo.holds` asks "is this address in the payload" with one indexed substring, which
    answers the stated address in a single round trip and answers a *rewritten* one never — the plan
    prints `…,w_659,…` for a picture the item stored at `…,w_1456,…` (and substackcdn's signed
    `$s_!…!` segment makes every rewritten address a different string). So the route asks the cheap
    question first and, when it misses, reads the payloads and judges them with `is_this_picture`:
    stated, a published form, or a width ask its own rule rebuilds.

    This is the architectural rule for pictures in one place: the page and the route read the same
    `provable` ladder (`contracts.renditions`), so an address the plan may print is an address the
    route can prove, and neither side can drift from the other without a test failing.
    """

    def __init__(self, repo: object) -> None:
        self._repo = repo

    async def holds(self, *, item_id: object, url: str) -> bool:
        if await self._repo.holds(item_id=item_id, url=url):  # type: ignore[attr-defined]
            return True
        payloads = await self._repo.payloads(item_id=item_id)  # type: ignore[attr-defined]
        return is_this_picture(stated_pictures(payloads), url)


class StatedPictureScope:
    """The route's scope: the item's own addresses, and the sizes their hosts publish for them."""

    def __init__(self, stated: Iterable[str]) -> None:
        self.stated = frozenset(stated)

    async def holds(self, *, item_id: object, url: str) -> bool:
        return is_this_picture(self.stated, url)


__all__ = [
    "ScopedPictures",
    "StatedPictureScope",
    "addresses_for",
    "is_this_picture",
    "stated_pictures",
    "width_in",
]
