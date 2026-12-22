"""Metadata-only starter suggestions: data, not code.

One bounded, operator-configurable catalog file (`TDT_SUGGESTED_SOURCES_FILE`)
or the bundled file lists suggestions as presentation metadata plus a
secret-free follow recipe. The API exposes only the metadata; the follow recipe
is resolved server-side and validated through the same source-add path as any
other source. Loading never fetches and never echoes file content.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

DEFAULT_CATALOG_PATH = Path(__file__).with_name("suggested_sources.toml")
MAX_FILE_BYTES = 256 * 1024
MAX_ENTRIES = 200
_ID = re.compile(r"^[a-z0-9-]{1,64}$")
_PLUGIN = re.compile(r"^[a-z0-9][a-z0-9_]{0,63}$")
_ALLOWED = frozenset({"id", "name", "description", "topic", "url", "plugin_id", "config"})
_SECRET_WORDS = ("secret", "password", "token", "cookie", "credential")


class SuggestedSourcesError(ValueError):
    """A catalog file is unreadable or structurally invalid; safe to log."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class CatalogEntry:
    """One suggestion: reader-safe metadata and the server-side follow recipe."""

    id: str
    name: str
    description: str
    topic: str | None
    url: str
    plugin_id: str
    config: dict[str, Any]


def _text(entry: dict[str, Any], key: str, index: int, *, low: int, high: int) -> str:
    value = entry.get(key)
    if not isinstance(value, str):
        raise SuggestedSourcesError(f"suggestion {index}: {key} must be text")
    clean = value.strip()
    if not low <= len(clean) <= high or "\x00" in clean:
        raise SuggestedSourcesError(f"suggestion {index}: {key} is out of bounds")
    return clean


def _optional_topic(entry: dict[str, Any], index: int) -> str | None:
    if "topic" not in entry:
        return None
    return _text(entry, "topic", index, low=1, high=60)


def _url(value: str, index: int) -> str:
    if "\x00" in value or len(value) > 2048:
        raise SuggestedSourcesError(f"suggestion {index}: url is out of bounds")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise SuggestedSourcesError(f"suggestion {index}: url is not a valid address") from exc
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise SuggestedSourcesError(f"suggestion {index}: url must be an http(s) address")
    if parsed.username is not None or parsed.password is not None or port is not None:
        raise SuggestedSourcesError(f"suggestion {index}: url must be a plain public address")
    return value


def _reject_secrets(value: Any, index: int) -> None:
    if isinstance(value, dict):
        for key, nested in value.items():
            name = str(key).lower()
            if name.endswith("key") or any(word in name for word in _SECRET_WORDS):
                raise SuggestedSourcesError(f"suggestion {index}: config may not carry secrets")
            _reject_secrets(nested, index)
    elif isinstance(value, list):
        for nested in value:
            _reject_secrets(nested, index)
    elif isinstance(value, str) and "\x00" in value:
        raise SuggestedSourcesError(f"suggestion {index}: config text is invalid")


def _entry(raw: Any, index: int) -> CatalogEntry:
    if not isinstance(raw, dict):
        raise SuggestedSourcesError(f"suggestion {index}: must be a table")
    unknown = sorted(set(raw) - _ALLOWED)
    if unknown:
        raise SuggestedSourcesError(f"suggestion {index}: unknown field {unknown[0]}")
    entry_id = _text(raw, "id", index, low=1, high=64)
    if not _ID.match(entry_id):
        raise SuggestedSourcesError(f"suggestion {index}: id is not a slug")
    plugin_id = _text(raw, "plugin_id", index, low=1, high=64)
    if not _PLUGIN.match(plugin_id):
        raise SuggestedSourcesError(f"suggestion {index}: plugin_id is not valid")
    config = raw.get("config")
    if not isinstance(config, dict) or not config:
        raise SuggestedSourcesError(f"suggestion {index}: config must be a table")
    _reject_secrets(config, index)
    url = _url(_text(raw, "url", index, low=1, high=2048), index)
    return CatalogEntry(
        id=entry_id,
        name=_text(raw, "name", index, low=1, high=100),
        description=_text(raw, "description", index, low=1, high=280),
        topic=_optional_topic(raw, index),
        url=url,
        plugin_id=plugin_id,
        config=dict(config),
    )


def load_suggestions_file(path: Path) -> tuple[CatalogEntry, ...]:
    """Load and structurally validate one catalog file; never echo its content."""
    try:
        size = path.stat().st_size
        if not path.is_file() or size > MAX_FILE_BYTES:
            raise SuggestedSourcesError("suggested sources file is missing or too large")
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except SuggestedSourcesError:
        raise
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise SuggestedSourcesError("suggested sources file cannot be read") from exc
    if not isinstance(raw, dict) or not set(raw) <= {"suggestions"}:
        raise SuggestedSourcesError("suggested sources file has an unknown top-level key")
    items = raw.get("suggestions", [])
    if not isinstance(items, list) or len(items) > MAX_ENTRIES:
        raise SuggestedSourcesError("suggested sources list is missing or too long")
    entries = tuple(_entry(item, index) for index, item in enumerate(items))
    seen: set[str] = set()
    for entry in entries:
        if entry.id in seen:
            raise SuggestedSourcesError(f"duplicate suggestion id: {entry.id}")
        seen.add(entry.id)
    return entries


def load_suggested_sources(path: Path | None = None) -> tuple[CatalogEntry, ...]:
    """The active catalog: the operator file when set, else the bundled file."""
    return load_suggestions_file(path if path is not None else DEFAULT_CATALOG_PATH)
