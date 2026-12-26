"""The optional `[credit]` table of a source manifest (docs/plugins.md).

Opt-in and default-off: an absent table states no credit metadata and changes nothing for
the existing plugins. When present, `text` is required and `url` is optional; a URL is
an absolute http(s) address with no credentials, validated at load time so an operator's
typo fails fast (the reader also validates before drawing a link).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from app.plugins.errors import ManifestError
from app.plugins.sdk import PluginCredit

_MAX_TEXT = 200
_MAX_URL = 500


def read_credit(raw: Mapping[str, Any]) -> PluginCredit | None:
    """The manifest's declared credit, or None when the plugin states none."""
    if "credit" not in raw:
        return None
    credit = raw["credit"]
    if not isinstance(credit, dict) or set(credit) - {"text", "url"}:
        raise ManifestError("bad_credit", "credit must be a table with 'text' and optional 'url'")
    text = credit.get("text")
    if not isinstance(text, str):
        raise ManifestError("bad_credit", "credit.text must be a non-empty single-line string")
    text = text.strip()
    if (
        not text
        or len(text) > _MAX_TEXT
        or any(ord(char) < 32 or ord(char) == 127 for char in text)
    ):
        raise ManifestError("bad_credit", "credit.text must be a non-empty single-line string")
    url_value = credit.get("url")
    if url_value is None:
        return PluginCredit(text=text)
    if not isinstance(url_value, str):
        raise ManifestError("bad_credit", "credit.url must be an absolute http(s) address")
    url = url_value.strip()
    if (
        not url
        or len(url) > _MAX_URL
        or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in url)
    ):
        raise ManifestError("bad_credit", "credit.url must be an absolute http(s) address")
    try:
        parsed = urlsplit(url)
    except ValueError as error:
        raise ManifestError(
            "bad_credit", "credit.url must be an absolute http(s) address"
        ) from error
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ManifestError("bad_credit", "credit.url must be an absolute http(s) address")
    return PluginCredit(text=text, url=url)
