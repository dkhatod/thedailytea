"""What a URL says about which picture it names, and how far that reading can be trusted.

This is one rule with one job, split out of `intent.terms` when identity became the evidence for
**suppression** (ADR-0075 amendment 03, item 4; `harness-local/answers.md` Q34): once an equal
identity deletes a picture, a collision deletes a different one, so the normalisation must preserve
the asset and must say when it cannot.

Identity is host + path + query. Only what provably preserves the asset is normalised:

- the host is lower-cased, because DNS is case-insensitive;
- the path keeps its case, because `Art.png` and `art.png` may be two uploads;
- **nothing else is dropped by the shape of a name.** A size token in the path (`w_1456`) and a size
  parameter in the query (`?w=800`) are how *some* providers resize one asset — but the corpus shows
  the tokens (`31` `w_1456`, `23` distinct `_WxH`), and no host where a token or parameter is
  *proved* to be a size rather than part of the name (Q52, Q53). So a token or parameter is dropped
  only on a host with an entry in `RESIZE_EVIDENCE`, and the entry needs evidence.

A bare filename is **not** an identity: `a.example/cover.jpg` and `b.example/cover.jpg` are two
pictures that happen to share a name, and collapsing them by name deleted real content. When the
reading is doubtful the identity says so, and the repeat rule then prints rather than deletes.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

#: The one trusted transformation: an explicit wrapper whose URL carries the real asset. The
#: Substack CDN fetch path embeds the source URL after its resize tokens, so the wrapper *is* a
#: statement about which asset it serves and collapses to the asset it wraps.
SUBSTACK_FETCH = re.compile(r"substackcdn\.com/image/fetch/(.+)$", re.IGNORECASE)

#: The *shape* of a path segment some providers use for a size: `w_1456`, `h_600`, `c_fill`,
#: `1100x100`. The corpus shows the shape on three providers and shows nothing about whether the
#: token is a size or part of a filename (`Plaid-Mock--1100x100---21-.png` is a name as easily as a
#: width), so this pattern is only a pattern: `RESIZE_EVIDENCE` decides, and it is empty.
RESIZE_TOKEN = re.compile(r"(?:^|[-_/])(?:w_\d+|h_\d+|c_[a-z]+|\d{2,5}x\d{2,5})(?=[-_/.]|$)")

#: The names a CDN gives a size (Imgix's vocabulary, which Substack's own URLs follow). They drop
#: nothing on their own: they only say that a retained parameter *may* be a size, which is what
#: makes a repeat a doubt worth counting (Q52).
SIZE_PARAMETER_NAMES = frozenset({"w", "h", "q", "fit", "crop", "auto", "fm", "dpr"})

#: A percent-encoded separator. Decoding it merges two path segments, so the identity stops being
#: a statement about one asset: sameness is uncertain, and an uncertain sameness prints.
ENCODED_SEPARATOR = re.compile(r"%2f|%5c", re.IGNORECASE)


@dataclass(frozen=True)
class ResizeEvidence:
    """What one host is known to do about sizes, and therefore what its URLs may be normalised by.

    `path_tokens` says the host writes a size into the path and the token is not part of the name
    (`…/w_1456/photo.png` and `…/w_800/photo.png` serve one picture). `query_parameters` names the
    parameters it reads as sizes (`?w=800` and `?w=1200` serve one picture).

    An entry is a claim, so it needs evidence: either the provider's own statement that the token
    or the parameter selects a size, or an observed pair recorded in this repo — two URLs, the same
    asset bytes, one token or parameter differing. "It looks like a CDN", and the shape of the
    token itself, are not evidence.
    """

    path_tokens: bool = False
    query_parameters: frozenset[str] = frozenset()


#: What an unknown host is known to do: nothing. Its path and its whole query name the asset.
UNKNOWN_HOST = ResizeEvidence()

#: Hosts known to resize an asset, and how. **Empty, and the emptiness is a measurement**: zero of
#: the frozen picture URLs carry a query at all, and no two of them serve one asset at two path
#: tokens (`harness-local/answers.md` Q52, Q53). Until an entry carries evidence, every path token
#: and every query parameter is identity-bearing, on every host. That direction costs a duplicate
#: picture, never a deleted one, and the counts are how a host worth promoting is noticed.
RESIZE_EVIDENCE: Mapping[str, ResizeEvidence] = {}


def _evidence_for(host: str) -> ResizeEvidence:
    """What this host is known to do about sizes; nothing at all when it is unknown."""
    return RESIZE_EVIDENCE.get(host, UNKNOWN_HOST)


def _normalise_path(path: str, evidence: ResizeEvidence) -> str:
    """The path, with a size token removed only where the host is known to write one."""
    if not evidence.path_tokens:
        return path.strip("/")
    stripped = RESIZE_TOKEN.sub("-", path)
    return re.sub(r"-{2,}", "-", stripped).strip("-/")


def _identity_query(query: str, host: str, evidence: ResizeEvidence) -> tuple[str, str | None]:
    """The parameters that name the asset, sorted, and the first one that may be a size.

    A parameter is dropped only when this host is known to read it as a size. No host is known
    (Q52), so `?w=800` and `?w=1200` are two pictures, not one picture at two widths. A retained
    parameter a CDN would give a size is also a doubt, so the record names the host: that count is
    the evidence a host would need to be promoted later. A parameter that is not size-shaped
    (`?id=1`) is a plain name, so its repeat is still deleted.
    """
    named: list[str] = []
    doubt: str | None = None
    for part in query.split("&"):
        if not part:
            continue
        name = part.partition("=")[0]
        if name in evidence.query_parameters:
            continue
        if name in SIZE_PARAMETER_NAMES:
            doubt = doubt or f"unknown-size-host:{host}"
        named.append(part)
    return "&".join(sorted(named)), doubt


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
        evidence = _evidence_for(parts.netloc.lower())
        return AssetIdentity(
            f"{parts.netloc.lower()}/{_normalise_path(parts.path, evidence)}", "unreadable-wrapper"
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
    evidence = _evidence_for(host)
    asset = f"{host}/{_normalise_path(unquote(parts.path), evidence)}"
    query, unreadable = _identity_query(parts.query, host, evidence)
    if query:
        asset = f"{asset}?{query}"
    why = unreadable
    if ENCODED_SEPARATOR.search(parts.path):
        why = "encoded-separator"
    return AssetIdentity(asset, why)


def asset_identity(url: str) -> str:
    """The identity string alone: the picture, not its filename.

    Callers that only compare two occurrences (the ledger, the shape evidence) need the string; a
    caller that decides to suppress one of them needs `identity_of`, whose doubt rides along.
    """
    return identity_of(url).asset
