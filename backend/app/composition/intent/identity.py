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
  one asset, and a resize parameter (`?w=800`) is dropped for the same reason — but only when its
  **value** asks for another rendering, because `?w=cat` is a name, not a width;
- every other query parameter is identity-bearing, so `?id=1` and `?id=2` are two pictures.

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

#: A path segment that only encodes a size: `w_1456`, `h_600`, `c_fill`, `1100x100`.
RESIZE_TOKEN = re.compile(r"(?:^|[-_/])(?:w_\d+|h_\d+|c_[a-z]+|\d{2,5}x\d{2,5})(?=[-_/.]|$)")

#: A value that measures something: `800`, `1200`, `0.5`. A CDN takes a bare number; a unit
#: (`800px`), a sign or an empty value is not a size it would render.
NUMBER = re.compile(r"\d+(?:\.\d+)?")


@dataclass(frozen=True)
class ResizeValues:
    """The values one query parameter accepts, and therefore what its value can prove.

    Two kinds of resize parameter, and the difference is load-bearing. `numbers` says the parameter
    takes a measurement: any number is a size, and the number itself is not part of the name, so
    `?w=800` and `?w=1200` are one photograph. `modes` is the closed set of names *that parameter*
    defines, because a name is only a rendering when the parameter takes modes: `fit=cover` renders
    one picture twice, `fit=cat` names something this parameter does not define. A mode parameter
    may take a comma-separated list of its names (`auto=format,compress`), so a value is a resize
    value when every token is one — one unknown token is enough to make the value a name.

    A value outside the domain is not evidence of another size, and the rule then prefers
    identity-bearing: a duplicate prints rather than a picture being suppressed (Q34's last clause).
    """

    numbers: bool = False
    modes: frozenset[str] = frozenset()

    def accepts(self, value: str) -> bool:
        if self.numbers and NUMBER.fullmatch(value):
            return True
        return all(token.strip().lower() in self.modes for token in value.split(","))


#: What each resize parameter accepts. The domains are written per parameter rather than shared,
#: because a shared guess is what collapsed `?w=cat` and `?w=dog` (answers Q47 item 2).
RESIZE_VALUES: Mapping[str, ResizeValues] = {
    # Measurements.
    "w": ResizeValues(numbers=True),
    "h": ResizeValues(numbers=True),
    # Density: a number, or Cloudinary's `auto` for the requesting device's own ratio.
    "dpr": ResizeValues(numbers=True, modes=frozenset({"auto"})),
    # Quality: a number, or Cloudinary's `auto` with an optional strategy.
    "q": ResizeValues(
        numbers=True, modes=frozenset({"auto", "auto:best", "auto:good", "auto:eco", "auto:low"})
    ),
    # Rendering modes: how to fit the asset into the requested box.
    "fit": ResizeValues(
        modes=frozenset(
            {
                "clip",
                "contain",
                "cover",
                "crop",
                "facearea",
                "fill",
                "fillmax",
                "fit",
                "limit",
                "lfill",
                "lpad",
                "max",
                "min",
                "pad",
                "scale",
                "thumb",
            }
        )
    ),
    # Which part of the asset to keep when the box is a different shape.
    "crop": ResizeValues(
        modes=frozenset(
            {
                "auto",
                "bottom",
                "center",
                "closest",
                "default",
                "east",
                "edges",
                "entropy",
                "face",
                "faces",
                "fill",
                "fit",
                "focalpoint",
                "left",
                "limit",
                "north",
                "northeast",
                "northwest",
                "scale",
                "south",
                "southeast",
                "southwest",
                "thumb",
                "top",
                "west",
            }
        )
    ),
    # A flag list: which automatic decisions to take.
    "auto": ResizeValues(
        modes=frozenset({"breakpoints", "compress", "format", "quality", "red-eye", "redeye"})
    ),
    # The output format.
    "fm": ResizeValues(
        modes=frozenset(
            {
                "avif",
                "bmp",
                "auto",
                "gif",
                "jpeg",
                "jpg",
                "json",
                "mp4",
                "pdf",
                "png",
                "svg",
                "tiff",
                "webm",
                "webp",
            }
        )
    ),
}

#: The names above: a query parameter outside this set is identity-bearing whatever its value.
RESIZE_PARAMS = frozenset(RESIZE_VALUES)

#: A percent-encoded separator. Decoding it merges two path segments, so the identity stops being
#: a statement about one asset: sameness is uncertain, and an uncertain sameness prints.
ENCODED_SEPARATOR = re.compile(r"%2f|%5c", re.IGNORECASE)


def _normalise_path(path: str) -> str:
    stripped = RESIZE_TOKEN.sub("-", path)
    return re.sub(r"-{2,}", "-", stripped).strip("-/")


def _identity_query(query: str) -> tuple[str, str | None]:
    """The parameters that name the asset, sorted, and the first value that refused reading.

    The **value** decides, not the parameter name. `?w=800` and `?w=1200` are one photograph at two
    sizes, so the parameter is dropped; `?w=cat` and `?w=dog` are two names, so it stays. The doubt
    is a fact worth recording (`non-numeric-resize:<parameter>`), not a reason to delete: a repeat
    on an unread value prints rather than risk suppressing a different picture.
    """
    named: list[str] = []
    doubt: str | None = None
    for part in query.split("&"):
        if not part:
            continue
        name, _, value = part.partition("=")
        if name not in RESIZE_PARAMS:
            named.append(part)
        elif RESIZE_VALUES[name].accepts(value):
            continue
        else:
            doubt = doubt or f"non-numeric-resize:{name}"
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
    query, unreadable = _identity_query(parts.query)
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
