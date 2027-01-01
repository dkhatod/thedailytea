"""Google News related-coverage parsing and outlet naming."""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urlsplit

SITE = "https://news.google.com"


@dataclass(frozen=True)
class Related:
    headline: str
    outlet: str
    url: str


def outlet_name(raw: str) -> str:
    """An outlet's name; a few outlets give their address instead
    (`https://unpublished.ca/`), which prints as its site, `unpublished.ca`."""
    if raw.startswith(("http://", "https://")):
        host = urlsplit(raw).hostname or ""
        return host.removeprefix("www.")
    return raw


class _Coverage(HTMLParser):
    """`<li><a href>headline</a> <font>outlet</font></li>` entries, in order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.entries: list[Related] = []
        self._href = ""
        self._parts: dict[str, list[str]] = {}
        self._field: str | None = None
        self._in_li = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "li":
            self._in_li, self._href, self._parts = True, "", {"a": [], "font": []}
        elif self._in_li and tag in ("a", "font"):
            self._field = tag
            if tag == "a":
                self._href = dict(attrs).get("href") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag in ("a", "font"):
            self._field = None
        elif tag == "li" and self._in_li:
            self._in_li = False
            headline = " ".join("".join(self._parts["a"]).split())
            outlet = outlet_name(" ".join("".join(self._parts["font"]).split()))
            if headline and self._href.startswith(f"{SITE}/"):
                self.entries.append(Related(headline=headline, outlet=outlet, url=self._href))

    def handle_data(self, data: str) -> None:
        if self._in_li and self._field is not None:
            self._parts[self._field].append(data)


def related_coverage(description: str) -> list[Related]:
    """The cluster a description lists; empty for a single story."""
    parser = _Coverage()
    parser.feed(description)
    parser.close()
    return parser.entries
