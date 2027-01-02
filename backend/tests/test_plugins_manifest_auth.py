"""Manifest `[auth]` tests: a plugin names the outside account it needs (ADR-0118).

Shares the manifest fixture and writer with `test_plugins_manifest`; only the
new auth rules are here.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_plugins_manifest import (
    VALID,
    write,
)
from tests.test_plugins_manifest import (
    p as p,  # the shared manifest fixture, re-exported for pytest
)
from thedailytea_sdk.manifest import ManifestError, load_manifest


def test_a_plugin_without_auth_has_no_provider(p: Path) -> None:
    assert load_manifest(write(p, VALID)).auth_provider is None


def test_auth_names_the_account_the_host_signs_the_plugin_in_with(p: Path) -> None:
    manifest = load_manifest(write(p, VALID + '[auth]\nprovider = "spotify"\n'))
    assert manifest.auth_provider == "spotify"


@pytest.mark.parametrize(
    ("body", "kind"),
    [
        ('[auth]\nprovider = "myspace"\n', "bad_auth"),
        ("[auth]\nprovider = 5\n", "bad_auth"),
        ("[auth]\n", "unknown_field"),
        ('[auth]\nprovider = "spotify"\nscope = "write"\n', "unknown_field"),
        ('auth = "spotify"\n', "unknown_field"),
    ],
)
def test_a_malformed_auth_table_is_rejected(p: Path, body: str, kind: str) -> None:
    with pytest.raises(ManifestError) as e:
        load_manifest(write(p, VALID + body))
    assert e.value.kind == kind
