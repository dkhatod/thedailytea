"""What a URL says about which picture it names, and how far that reading can be trusted.

This is one rule with one job, split out of `intent.terms` when identity became the evidence for
**suppression** (ADR-0075 amendment 03, item 4; `harness-local/answers.md` Q34): once an equal
identity deletes a picture, a collision deletes a different one, so the normalisation must preserve
the asset and must say when it cannot.

Identity is host + path + the query parameters that name the asset. Only what provably preserves
the asset is normalised:

- the host is lower-cased, because DNS is case-insensitive;
- the path keeps its case, because `Art.png` and `art.png` may be two uploads;
- a resize token (`w_1456`, `c_fill`, `1100x100`) is stripped, because it asks for another size of
  one asset, and a resize parameter (`?w=800`) is dropped for the same reason;
- every other query parameter is identity-bearing, so `?id=1` and `?id=2` are two pictures.

A bare filename is **not** an identity: `a.example/cover.jpg` and `b.example/cover.jpg` are two
pictures that happen to share a name, and collapsing them by name deleted real content. When the
reading is doubtful the identity says so, and the repeat rule then prints rather than deletes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

#: The one trusted transformation: an explicit wrapper whose URL carries the real asset. The
#: Substack CDN fetch path embeds the source URL after its resize tokens, so the wrapper *is* a
#: statement about which asset it serves and collapses to the asset it wraps.
SUBSTACK_FETCH = re.compile(r"substackcdn\.com/image/fetch/(.+)$", re.IGNORECASE)

#: A path segment that only encodes a size: `w_1456`, `h_600`, `c_fill`, `1100x100`.
RESIZE_TOKEN = re.compile(r"(?:^|[-_/])(?:w_\d+|h_\d+|c_[a-z]+|\d{2,5}x\d{2,5})(?=[-_/.]|$)")

#: Query parameters that ask a CDN for another rendering of the same asset: size, crop, format,
#: quality, density. Two URLs that differ only in these are one picture; any other parameter is
#: identity-bearing.
RESIZE_PARAMS = frozenset({"w", "h", "q", "fit", "crop", "auto", "fm", "dpr"})

#: A percent-encoded separator. Decoding it merges two path segments, so the identity stops being
#: a statement about one asset: sameness is uncertain, and an uncertain sameness prints.
ENCODED_SEPARATOR = re.compile(r"%2f|%5c", re.IGNORECASE)


def _normalise_path(path: str) -> str:
    stripped = RESIZE_TOKEN.sub("-", path)
    return re.sub(r"-{2,}", "-", stripped).strip("-/")


def _identity_query(query: str) -> str:
    """The parameters that name the asset, sorted; a resize parameter is the same asset."""
    named = [
        part for part in query.split("&") if part and part.split("=", 1)[0] not in RESIZE_PARAMS
    ]
    return "&".join(sorted(named))


@dataclass(frozen=True)
class AssetIdentity:
    """What a URL says about which picture it names, and how far that reading can be trusted.

    `why` is None when the normalisation preserves the asset. It names the doubt otherwise, and a
    doubt is a decision: two equal identities are then not proof of one picture, so a later
    occurrence prints rather than risk deleting a different image (amendment 03, item 4).
    """

    asset: str
    why: str | None = None

    @property
    def certain(self) -> bool:
        return self.why is None


def identity_of(url: str) -> AssetIdentity:
    """The picture a URL names, with the doubt named rather than hidden.

    Structure is parsed on the **raw** URL and only the path is percent-decoded. Decoding the whole
    string first makes an encoded `#` in a path segment (`.../a%23b/one.png`) look like a fragment
    marker, truncating two distinct pictures to one identity - and an identity that is not unique
    cannot be evidence for a repeat (stock-taking §4.2, ADR-0075).
    """
    raw = url.split("#", 1)[0]
    wrapped = SUBSTACK_FETCH.search(raw)
    if wrapped:
        inner = re.search(r"https?://.+$", unquote(wrapped.group(1)))
        if inner:
            return identity_of(inner.group(0))
        parts = urlsplit(raw)
        return AssetIdentity(
            f"{parts.netloc.lower()}/{_normalise_path(parts.path)}", "unreadable-wrapper"
        )
    parts = urlsplit(raw)
    host = parts.netloc.lower()
    if not host:
        # There is no asset name to compare. An inline payload (`data:image/svg+xml,…`) **is** the
        # picture, so equal strings are one picture; a bare reference (`cover.jpg`) is a filename
        # that says nothing about which asset serves it, so sameness is a guess.
        return AssetIdentity(raw, None if parts.scheme == "data" else "no-host")
    if not parts.path.strip("/"):
        return AssetIdentity(f"{host}/", "no-path")
    path = _normalise_path(unquote(parts.path))
    asset = f"{host}/{path}"
    query = _identity_query(parts.query)
    if query:
        asset = f"{asset}?{query}"
    why = "encoded-separator" if ENCODED_SEPARATOR.search(parts.path) else None
    return AssetIdentity(asset, why)


def asset_identity(url: str) -> str:
    """The identity string alone: the picture, not its filename.

    Callers that only compare two occurrences (the ledger, the shape evidence) need the string; a
    caller that decides to suppress one of them needs `identity_of`, whose doubt rides along.
    """
    return identity_of(url).asset
