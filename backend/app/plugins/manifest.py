"""`plugin.toml` parsing and validation (docs/plugins.md §1, §7).

The manifest is the trust document: what a plugin claims to be and what it
promises. A plugin that fails validation is recorded as skipped by the host,
never fatal (§7). This module only reports; it never raises anything other
than `ManifestError`, so the host can record "skipped, reason X" verbatim.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from app.plugins.config_schema import load_config_schema
from app.plugins.errors import ManifestError
from app.plugins.manifest_auth import read_auth_provider
from app.plugins.sdk import SDK_VERSION, PluginManifest

# Closed set of manifest fields. Anything else is a typo, and a typo must not
# silently pass: fail fast, be explicit (§10).
_KNOWN_FIELDS = frozenset(
    {
        "id",
        "name",
        "version",
        "sdk",
        "produces",
        "data_class",
        "timeout_s",
        "config",
        "auth",
        "consume_follows",
        "capabilities",
    }
)
_VALID_CAPABILITIES = frozenset({"render"})
_REQUIRED_FIELDS = ("id", "name", "version", "sdk", "produces")
_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")  # max 32 chars
_PRODUCES_RE = re.compile(r"^[a-z][a-z0-9]*@\d+$")
_VALID_DATA_CLASSES = ("public", "personal")


def _parse_version(text: str) -> tuple[int, ...]:
    parts = text.strip().split(".")
    try:
        return tuple(int(p) for p in parts)
    except ValueError as e:
        raise ManifestError("bad_sdk_range", f"not a version: {text!r}") from e


def _compare(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    a = a + (0,) * (len(b) - len(a))
    b = b + (0,) * (len(a) - len(b))
    return (a > b) - (a < b)


def check_sdk_range(spec: str, version: str = SDK_VERSION) -> None:
    """Raise ManifestError if `version` is outside `spec` (e.g. ">=1.0,<2.0")."""
    v = _parse_version(version)
    for clause in spec.split(","):
        clause = clause.strip()
        if not clause:
            raise ManifestError("bad_sdk_range", f"empty clause in {spec!r}")
        for op in (">=", "<=", "==", ">", "<"):
            if not clause.startswith(op):
                continue
            bound = _parse_version(clause[len(op) :])
            c = _compare(v, bound)
            ok = {
                ">=": c >= 0,
                "<=": c <= 0,
                "==": c == 0,
                ">": c > 0,
                "<": c < 0,
            }[op]
            if not ok:
                raise ManifestError(
                    "sdk_incompatible",
                    f"SDK {version} does not satisfy {op}{clause[len(op) :]} in {spec!r}",
                )
            break
        else:
            raise ManifestError("bad_sdk_range", f"unparseable clause {clause!r}")


def load_manifest(path: Path) -> PluginManifest:
    """Parse and validate `plugin.toml`. Raises ManifestError on any failure."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ManifestError("unreadable", f"{path}: {e}") from e

    for field in _REQUIRED_FIELDS:
        if field not in raw:
            raise ManifestError("missing_field", f"missing required field {field!r}")
    for field in raw:
        if field not in _KNOWN_FIELDS:
            raise ManifestError("unknown_field", f"unknown field {field!r}")

    plugin_id = raw["id"]
    if not isinstance(plugin_id, str) or not _ID_RE.match(plugin_id):
        raise ManifestError("bad_id", f"id {plugin_id!r} must match {_ID_RE.pattern}")

    produces = raw["produces"]
    if not isinstance(produces, list) or not produces:
        raise ManifestError("bad_produces", "must be a non-empty list of 'type@version'")
    for p in produces:
        if not isinstance(p, str) or not _PRODUCES_RE.match(p):
            raise ManifestError("bad_produces", f"{p!r} is not 'type@version'")

    data_class = raw.get("data_class", "public")
    if data_class not in _VALID_DATA_CLASSES:
        raise ManifestError("bad_data_class", f"{data_class!r} is not one of {_VALID_DATA_CLASSES}")

    timeout_s = raw.get("timeout_s", 30)
    if not isinstance(timeout_s, int) or isinstance(timeout_s, bool) or timeout_s <= 0:
        raise ManifestError("bad_sdk_range", f"timeout_s {timeout_s!r} must be a positive integer")

    config_schema = None
    if "config" in raw:
        config = raw["config"]
        if not isinstance(config, dict) or not isinstance(config.get("schema"), str):
            raise ManifestError("unknown_field", "config must be a table with a 'schema' string")
        config_schema = load_config_schema(path.parent / config["schema"])

    auth_provider = read_auth_provider(raw)

    consume_follows = raw.get("consume_follows", False)
    if not isinstance(consume_follows, bool):
        raise ManifestError(
            "bad_consume_follows", f"consume_follows {consume_follows!r} must be true or false"
        )

    raw_capabilities = raw.get("capabilities", [])
    if not isinstance(raw_capabilities, list) or not all(
        isinstance(item, str) for item in raw_capabilities
    ):
        raise ManifestError("bad_capabilities", "capabilities must be a list of strings")
    unknown = sorted(set(raw_capabilities) - _VALID_CAPABILITIES)
    if unknown:
        raise ManifestError("bad_capabilities", f"unknown capabilities: {', '.join(unknown)}")
    capabilities = tuple(dict.fromkeys(raw_capabilities))

    check_sdk_range(raw["sdk"])

    return PluginManifest(
        id=plugin_id,
        name=raw["name"],
        version=raw["version"],
        sdk=raw["sdk"],
        produces=tuple(produces),
        data_class=data_class,
        timeout_s=timeout_s,
        config_schema=config_schema,
        auth_provider=auth_provider,
        consume_follows=consume_follows,
        capabilities=capabilities,
    )
