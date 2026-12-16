"""What each host can give of one picture, as a data table (ADR-0121, D164).

A picture is published at several sizes, and each host offers them in its own shape: a ladder of
published forms at a token in the address (YouTube's `…default.jpg`, AniList's `/cover/large/`), or
a number the host resamples to (`substackcdn.com`'s `,w_1456,`, an events CDN's `rs:fill:500:250`).

The table lives in `rendition_rules.json`, beside this module: **a new host is a row**, never an
engine line (PIONEER-STANDARD §2 law 2). This module is the one reader of it, and it answers the two
questions the engine asks:

- `forms_for(url)` — the sizes a ladder host publishes for this picture, smallest first, with the
  pixels the host states and the content box a letterboxed form carries.
- `exact_for(url, width_px)` — the same picture at exactly this width, for a host that resamples.
  This is how the page asks for the pixels it prints instead of taking a pinned size.

Every answer names its rule, so the choice can state which row of the table it used.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import Field

from .common import CuratedModel, Px
from .picture_facts import Box, PictureRendition

#: The table this module reads; the parameter test points the loader at another file.
TABLE = Path(__file__).with_name("rendition_rules.json")

#: The widest copy a rewrite may ask a CDN for, before a rule's own ceiling: the paper's widest
#: column at 4x, so a request can never name a size no page prints.
ASK_WIDTH_PX = 1600


class RenditionForm(CuratedModel):
    """One size a host publishes: the token its address carries, and the pixels it is."""

    size: str = Field(min_length=1)
    w_px: Px
    h_px: Px
    content_box: Box | None = None


class RenditionRule(CuratedModel):
    """One row of the table: what one host offers, and how its address names a size.

    `forms` rows swap a published token (`pattern`'s `size` group); `width` rows rewrite a number
    the host resamples to (`pattern`'s `width` group, and a `height` group when the address states
    two). A rule matches by host suffix, so `ytimg.com` covers `i1`…`i4`.
    """

    id: str = Field(min_length=1)
    host: str = Field(min_length=1)
    kind: Literal["forms", "width"]
    pattern: str = Field(min_length=1)
    forms: tuple[RenditionForm, ...] = ()
    min_px: Px | None = None
    max_px: Px | None = None
    note: str | None = None


def rules(path: Path | None = None) -> tuple[RenditionRule, ...]:
    """The table in force, in file order (first match wins): the module's default unless named."""
    return _loaded(path or TABLE)


@cache
def _loaded(path: Path) -> tuple[RenditionRule, ...]:
    """One table read once per path: a parameter test points `TABLE` at another file and reads it."""
    document = json.loads(path.read_text())
    return tuple(RenditionRule.model_validate(one) for one in document["rules"])


def rule_for(
    url: str | None, table: tuple[RenditionRule, ...] | None = None
) -> RenditionRule | None:
    """The row whose host serves this address, when one does (a suffix, so a CDN's shards match)."""
    if not isinstance(url, str) or not url.strip():
        return None
    host = url.split("/")[2].casefold() if "//" in url else ""
    return next(
        (one for one in (table if table is not None else rules()) if host.endswith(one.host)),
        None,
    )


def forms_for(
    url: str | None, table: tuple[RenditionRule, ...] | None = None
) -> tuple[PictureRendition, ...]:
    """The sizes a rule publishes for this address, smallest first; `()` for a width host.

    The size token is swapped in place, so the host, the path and any signature stay the address's
    own: `…/hqdefault.jpg` becomes `…/maxresdefault.jpg`, and `/cover/medium/` becomes
    `/cover/large/`. An address that carries none of the rule's published tokens states nothing.
    """
    rule = rule_for(url, table)
    if rule is None or rule.kind != "forms" or not isinstance(url, str):
        return ()
    match = re.search(rule.pattern, url)
    if match is None or "size" not in match.groupdict():
        return ()
    published = tuple(one.size for one in rule.forms)
    if match.group("size") not in published:
        return ()
    return tuple(
        PictureRendition(
            url=url[: match.start("size")] + form.size + url[match.end("size") :],
            w_px=form.w_px,
            h_px=form.h_px,
            content_box=form.content_box,
        )
        for form in rule.forms
    )


def exact_for(
    url: str | None, width_px: int, table: tuple[RenditionRule, ...] | None = None
) -> str | None:
    """The same address asking the host for exactly this width, or `None` when it takes no width.

    The number the address already states is the parameter: raise or lower that one and the CDN
    resamples. A width outside the rule's own bounds is clamped to them, so a request never names
    a size no host serves.
    """
    sized = exact_sized(url, width_px, table)
    return sized[0] if sized is not None else None


#: A host's width directive, in the shapes our sources publish: `w_728`, `w=728`, `/w_728,`.
WIDTH_DIRECTIVE = re.compile(r"(?<![0-9])[?&,/](?:w|width)[_=](?P<width>\d{1,5})(?![0-9])")


def width_in(url: str | None) -> int | None:
    """The width this address asks its host for, or `None` when it names none."""
    if not url:
        return None
    found = list(WIDTH_DIRECTIVE.finditer(url))
    return int(found[-1].group("width")) if found else None


def identity(url: str | None) -> str:
    """One photograph across its widths: the address with every width directive blanked.

    A page prints the width its box needs (`exact_for`), and a run that cannot serve a file knows
    it by the address the source stated. The two are the same photograph, so the width a host was
    asked for is not part of what identifies it: `…$s_!SIEz!,w_431,…` and `…$s_!SIEz!,w_1456,…`
    are one identity. One rule, in the module that owns the width table, so a page and a run cannot
    disagree about whether they mean the same picture.
    """
    return WIDTH_DIRECTIVE.sub("w_", url or "")


def provable(
    stated: str | None, url: str | None, table: tuple[RenditionRule, ...] | None = None
) -> bool:
    """Whether `url` is one the reader's route can prove from `stated`, so the page may print it.

    The route answers "may this reader have this file for this item", and it proves an answer by
    rebuilding it from the address the item states (`services.picture_scope`). So the page must
    print only what that rebuild can reach: the stated address itself, a form its host publishes,
    or the stated address asking for a width its own rule can rewrite. Anything else is a picture
    the reader will see as a dashed box, and a page must never print one.
    """
    if not url or not stated:
        return False
    if url == stated:
        return True
    if any(one.url == url for one in forms_for(stated, table)):
        return True
    width = width_in(url)
    if width is None:
        return False
    sized = exact_sized(stated, width, table)
    return sized is not None and sized[0] == url


def exact_sized(
    url: str | None, width_px: int, table: tuple[RenditionRule, ...] | None = None
) -> tuple[str, int] | None:
    """The negotiated address and the width it really asks for (the rule's bounds applied)."""
    rule = rule_for(url, table)
    if rule is None or rule.kind != "width" or not isinstance(url, str) or width_px < 1:
        return None
    match = re.search(rule.pattern, url)
    if match is None or "width" not in match.groupdict():
        return None
    want = width_px
    if rule.min_px is not None:
        want = max(want, rule.min_px)
    if rule.max_px is not None:
        want = min(want, rule.max_px)
    asked = url[: match.start("width")] + str(want) + url[match.end("width") :]
    if "height" in match.groupdict():
        height = match.group("height")
        if height is not None:
            current = int(match.group("width"))
            scaled = max(1, round(int(height) * want / max(1, current)))
            asked = asked[: match.start("height")] + str(scaled) + asked[match.end("height") :]
    return asked, want


__all__ = [
    "ASK_WIDTH_PX",
    "TABLE",
    "WIDTH_DIRECTIVE",
    "RenditionForm",
    "RenditionRule",
    "exact_for",
    "exact_sized",
    "forms_for",
    "identity",
    "provable",
    "rule_for",
    "rules",
    "width_in",
]
