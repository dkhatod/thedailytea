"""Declarative recipe parsing for the first-party web adapter (ADR-0069).

A recipe is data. It names a page, an item selector and one selector per field.
The host resolves the selectors through `ctx.scrape`; this module only turns the
source config into the typed contract and refuses a recipe the adapter cannot
honour.
"""

from __future__ import annotations

from typing import Literal

from thedailytea_sdk.sdk import ScrapeField, ScrapeRecipe, TypedFailure

RECIPE_FIELDS = frozenset(
    {"title", "url", "external_id", "body", "summary", "published_at", "author", "image"}
) | frozenset({"steps", "ingredients", "tools", "yield", "total_time", "source_name"})
_REQUIRED_FIELDS = frozenset({"title", "url"})
_MODES = frozenset({"http", "render"})
_DEFAULT_LIMIT = 50
_MAX_LIMIT = 200


def page_url(value: object) -> str | TypedFailure:
    """The one rule for what a recipe's page address may be."""
    if not isinstance(value, str) or not value.strip().startswith(("http://", "https://")):
        return TypedFailure("schema_violation", "config.url must be an http(s) URL")
    return value.strip()


def page_mode(value: object) -> str | TypedFailure:
    """The one rule for how a page is fetched."""
    if value is None:
        return "http"
    if not isinstance(value, str) or value not in _MODES:
        return TypedFailure("schema_violation", "config.mode must be http or render")
    return value


def recipe_from_config(config: dict[str, object]) -> ScrapeRecipe | TypedFailure:
    """The typed recipe in `config`, or the typed reason it is not usable."""
    url = page_url(config.get("url"))
    if isinstance(url, TypedFailure):
        return url
    items = config.get("items")
    if not isinstance(items, str) or not items.strip():
        return TypedFailure("schema_violation", "config.items must be a non-empty selector")
    raw_fields = config.get("fields")
    if not isinstance(raw_fields, dict) or not raw_fields:
        return TypedFailure("schema_violation", "config.fields must be a non-empty object")
    fields: dict[str, ScrapeField] = {}
    for name, raw in raw_fields.items():
        if not isinstance(name, str) or name not in RECIPE_FIELDS:
            return TypedFailure("schema_violation", f"unknown recipe field {name!r}")
        if not isinstance(raw, dict):
            return TypedFailure("schema_violation", f"field {name!r} must be an object")
        selector = raw.get("selector")
        if not isinstance(selector, str) or not selector.strip():
            return TypedFailure("schema_violation", f"field {name!r} needs a selector")
        attr = raw.get("attr")
        if attr is not None and (not isinstance(attr, str) or not attr.strip()):
            return TypedFailure("schema_violation", f"field {name!r} has a bad attr")
        html = raw.get("html", False)
        if not isinstance(html, bool):
            return TypedFailure("schema_violation", f"field {name!r} html must be a boolean")
        required = raw.get("required", True)
        if not isinstance(required, bool):
            return TypedFailure("schema_violation", f"field {name!r} required must be a boolean")
        fields[name] = ScrapeField(
            selector=selector.strip(), attr=attr, html=html, required=required
        )
    missing = _REQUIRED_FIELDS - fields.keys()
    if missing:
        return TypedFailure(
            "schema_violation", f"recipe is missing required fields: {', '.join(sorted(missing))}"
        )
    raw_mode = page_mode(config.get("mode"))
    if isinstance(raw_mode, TypedFailure):
        return raw_mode
    mode: Literal["http", "render"] = "render" if raw_mode == "render" else "http"
    limit = config.get("limit", _DEFAULT_LIMIT)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= _MAX_LIMIT:
        return TypedFailure("schema_violation", "config.limit is out of range")
    return ScrapeRecipe(url=url, items=items.strip(), fields=fields, mode=mode, limit=limit)


def field_value(fields: dict[str, str], name: str) -> str | None:
    """A trimmed field value, or None when it is empty."""
    value = fields.get(name)
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None


__all__ = ["RECIPE_FIELDS", "field_value", "page_mode", "page_url", "recipe_from_config"]
