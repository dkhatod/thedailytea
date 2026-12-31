"""The identity of one picture's address across the sizes a host publishes.

A host rewrites one file's width into the address (`?w=640`, `,w_1456,`), and a CDN writes a
size into the file name (`-640x427`). One reader owns both predicates so the composer, the
facts builder and the judge agree on whether two addresses are the same picture.
"""

from __future__ import annotations

import re
from urllib.parse import unquote, urlsplit

WIDTH_DIRECTIVE = re.compile(r"(?<![0-9])[?&,/](?:w|width)[_=](?P<width>\d{1,5})(?![0-9])")

_SIZE_TOKEN = re.compile(r"[-_]\d{2,4}x\d{2,4}$|[-_](?:w|h)\d{2,4}$")

_RULE_FOR = None


def _canonical_path(raw: str, path: str, host: str) -> str:
    """One picture across the host's published form ladder and resampled widths."""
    global _RULE_FOR
    if _RULE_FOR is None:
        from .renditions import rule_for

        _RULE_FOR = rule_for
    rule = _RULE_FOR(raw)
    if rule is None:
        return f"{host}/{path.strip('/')}"
    match = re.search(rule.pattern, path)
    if match is None:
        return f"{host}/{path.strip('/')}"
    groups = match.groupdict()
    spans: list[tuple[int, int]] = []
    if (
        rule.kind == "forms"
        and "size" in groups
        and groups["size"] in {one.size for one in rule.forms}
    ):
        spans.append(match.span("size"))
    elif rule.kind == "width":
        if "width" in groups and groups["width"] is not None:
            spans.append(match.span("width"))
        if "height" in groups and groups["height"] is not None:
            spans.append(match.span("height"))
    if not spans:
        return f"{host}/{path.strip('/')}"
    canonical = path
    for start, end in sorted(spans, reverse=True):
        canonical = canonical[:start] + "*" + canonical[end:]
    return f"{host}/{canonical.strip('/')}"


def identity(url: str | None) -> str:
    """One photograph across its widths: the address with every width directive blanked."""
    return WIDTH_DIRECTIVE.sub("w_", url or "")


def src_key(src: str | None) -> str:
    """One picture across its host width forms: its case-folded host and unquoted path."""
    url = identity((src or "").partition("?")[0].partition("#")[0])
    parts = urlsplit(url)
    host = parts.netloc.casefold()
    if not host:
        return url.partition("?")[0].partition("#")[0]
    path = unquote(parts.path)
    match = re.match(r"^/vi/([^/]+)/", path)
    if match and ("ytimg.com" in host or host.endswith("youtube.com")):
        return f"youtube.com/vi/{match.group(1)}"
    stem, dot, suffix = path.rpartition(".")
    if dot:
        path = f"{_SIZE_TOKEN.sub('', stem)}.{suffix}"
    return _canonical_path((src or "").strip(), path, host)


__all__ = ["WIDTH_DIRECTIVE", "identity", "src_key"]
