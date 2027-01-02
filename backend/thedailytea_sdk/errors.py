"""Typed reasons a plugin manifest is skipped (docs/plugins.md §7).

Shared by the manifest parser and the small validators it delegates to; the
host records `kind` verbatim, so nothing here leaks an untyped exception.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ManifestError(Exception):
    """Why a manifest failed validation.

    `kind` is a closed set of machine-readable reasons:
    missing_field, unknown_field, bad_id, bad_produces, bad_data_class,
    sdk_incompatible, bad_sdk_range, unreadable, bad_config_schema, bad_auth,
    missing_identity. `detail` names the offending field. Together they form the
    "skipped" record the host writes.
    Subclasses Exception so the host can `except ManifestError` at the call
    site and nothing else leaks out of `load_manifest`.
    """

    kind: str
    detail: str
