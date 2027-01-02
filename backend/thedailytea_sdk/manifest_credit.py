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

from thedailytea_sdk.errors import ManifestError
from thedailytea_sdk.sdk import PluginCredit

_MAX_TEXT = 200
_MAX_URL = 500


def valid_credit_text(value: object) -> str | None:
    """The trimmed non-empty single-line credit text, or None when invalid.

    Shared with the repository snapshot read so a stored manifest is revalidated at the
    boundary, not trusted because an earlier writer meant to validate it.
    """
    if not isinstance(value, str):
        return None
    text = value.strip()
    if (
        not text
        or len(text) > _MAX_TEXT
        or any(ord(char) < 32 or ord(char) == 127 for char in text)
    ):
        return None
    return text


def valid_credit_url(value: object) -> str | None:
    """The trimmed absolute public http(s) credit URL, or None when unsafe."""
    if not isinstance(value, str):
        return None
    url = value.strip()
    if (
        not url
        or len(url) > _MAX_URL
        or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in url)
    ):
        return None
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
    ):
        return None
    return url


def read_credit(raw: Mapping[str, Any]) -> PluginCredit | None:
    """The manifest's declared credit, or None when the plugin states none."""
    if "credit" not in raw:
        return None
    credit = raw["credit"]
    if not isinstance(credit, dict) or set(credit) - {"text", "url"}:
        raise ManifestError("bad_credit", "credit must be a table with 'text' and optional 'url'")
    text = valid_credit_text(credit.get("text"))
    if text is None:
        raise ManifestError("bad_credit", "credit.text must be a non-empty single-line string")
    url_value = credit.get("url")
    if url_value is None:
        return PluginCredit(text=text)
    url = valid_credit_url(url_value)
    if url is None:
        raise ManifestError("bad_credit", "credit.url must be an absolute http(s) address")
    return PluginCredit(text=text, url=url)
