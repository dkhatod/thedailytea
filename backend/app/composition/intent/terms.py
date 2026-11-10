"""The two small structures everything else speaks: a reason, and a finding.

They live in their own module because both the contract and the paginator need them,
and a cycle between those two would be a design smell rather than a convenience.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote, urlsplit


@dataclass(frozen=True)
class Reason:
    """Why a decision was made. Structured, never prose: `{kind, code, params}`."""

    kind: str
    code: str
    params: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "code": self.code, "params": dict(self.params)}


@dataclass(frozen=True)
class Finding:
    """One way the rendered contract broke its own constraints."""

    code: str
    params: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "params": dict(self.params)}


# One normalisation rule for image identity, shared by the ledger and the segmenter.
#
# Identity is host + path, normalised: lower-case, percent-decoded, query and fragment dropped,
# resize tokens stripped from the tail of the path. A bare filename is **not** an identity:
# `a.example/images/cover.jpg` and `b.example/other/cover.jpg` are two different pictures that
# happen to share a name, and collapsing them by name deleted real content.
#
# The one trusted transformation is an explicit wrapper whose URL carries the real asset: the
# Substack CDN fetch path embeds the source URL after its resize tokens. That wrapper collapses
# to the asset it wraps, because the wrapper *is* a statement about which asset it serves.
SUBSTACK_FETCH = re.compile(r"substackcdn\.com/image/fetch/(.+)$", re.IGNORECASE)

RESIZE_TOKEN = re.compile(r"(?:^|[-_/])(?:w_\d+|h_\d+|c_[a-z]+|\d{2,5}x\d{2,5})(?=[-_/.]|$)")


def _normalise_path(path: str) -> str:
    lowered = path.lower()
    stripped = RESIZE_TOKEN.sub("-", lowered)
    return re.sub(r"-{2,}", "-", stripped).strip("-/")


def page_number(value: Any) -> int:
    """A page's number, from either artifact that names one.

    The plan writes `number: 3`; the probe writes `id: "page-3"`, because the drawn page needs a
    DOM id and the plan's number cannot be one. One function reads both spellings, so a check
    cannot silently bind nothing by looking for the one it expected - `manifest.page_balance`
    read `row.get("number")` on the drawn document and left `measured_h` null on all 84 rows.
    """
    if isinstance(value, int):
        return value
    tail = str(value).rsplit("-", 1)[-1]
    if not tail.isdigit():
        raise ValueError(f"page {value!r} carries no number: its blocks cannot be placed")
    return int(tail)


def asset_identity(url: str) -> str:
    """Host + normalised path: the picture, not its filename.

    Structure is parsed on the **raw** URL and only the path is percent-decoded. Decoding the whole
    string first makes an encoded `#` in a path segment (`.../a%23b/one.png`) look like a fragment
    marker, truncating two distinct pictures to one identity - and an identity that is not unique
    cannot be evidence for a repeat (stock-taking §4.2).
    """
    raw = url.split("#", 1)[0].split("?", 1)[0]
    wrapped = SUBSTACK_FETCH.search(raw)
    if wrapped:
        embedded = unquote(wrapped.group(1))
        inner = re.search(r"https?://.+$", embedded)
        if inner:
            return asset_identity(inner.group(0))
    parts = urlsplit(raw)
    host = parts.netloc.lower()
    path = _normalise_path(unquote(parts.path))
    return f"{host}/{path}" if host else path
