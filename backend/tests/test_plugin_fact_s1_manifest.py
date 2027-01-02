"""S1a manifest declarations: closed [facts] and [behaviours] tables (SDK 1.8.0)."""

from __future__ import annotations

from pathlib import Path

import pytest

from thedailytea_sdk.manifest import SDK_VERSION, ManifestError, load_manifest

BASE = """
id = "rss"
name = "RSS / Atom feed"
version = "1.0.0"
sdk = ">=1.0,<2.0"
produces = ["article@1"]
"""

FACTS = """
[facts]
contract = "facts@1"
capabilities = ["ordered_rows", "start_times"]
"""

BEHAVIOURS = """
[behaviours]
capabilities = ["own_channel", "group_rows"]
"""


def write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "plugin.toml"
    path.write_text(body, encoding="utf-8")
    return path


def test_sdk_version_is_1_8_0() -> None:
    assert SDK_VERSION == "1.8.0"


def test_a_manifest_declares_closed_facts_and_behaviours(tmp_path: Path) -> None:
    manifest = load_manifest(write(tmp_path, BASE + FACTS + BEHAVIOURS))
    assert manifest.facts_contract == "facts@1"
    assert manifest.facts_capabilities == ("ordered_rows", "start_times")
    assert manifest.behaviours == ("own_channel", "group_rows")


def test_a_manifest_without_the_tables_declares_nothing(tmp_path: Path) -> None:
    manifest = load_manifest(write(tmp_path, BASE))
    assert manifest.facts_contract is None
    assert manifest.facts_capabilities == ()
    assert manifest.behaviours == ()


def test_an_incompatible_facts_contract_is_refused(tmp_path: Path) -> None:
    body = BASE + FACTS.replace('contract = "facts@1"', 'contract = "facts@2"')
    with pytest.raises(ManifestError) as error:
        load_manifest(write(tmp_path, body))
    assert error.value.kind == "facts_contract_incompatible"


def test_an_unknown_fact_capability_is_refused(tmp_path: Path) -> None:
    body = BASE + FACTS.replace('"start_times"]', '"metrics"]')
    with pytest.raises(ManifestError) as error:
        load_manifest(write(tmp_path, body))
    assert error.value.kind == "unknown_fact_capability"


@pytest.mark.parametrize(
    "facts",
    [
        '[facts]\ncontract = "facts@1"\ncapabilities = []\n',
        '[facts]\ncontract = "facts@1"\ncapabilities = ["prose", "prose"]\n',
        '[facts]\ncontract = "facts@1"\ncapabilities = "prose"\n',
        '[facts]\ncontract = "facts@1"\ncapabilities = ["prose"]\nextra = 1\n',
        '[facts]\ncapabilities = ["prose"]\n',
        'facts = "nope"\n',
    ],
)
def test_bad_facts_declaration_is_refused(tmp_path: Path, facts: str) -> None:
    with pytest.raises(ManifestError) as error:
        load_manifest(write(tmp_path, BASE + facts))
    assert error.value.kind == "bad_facts"


def test_an_unknown_behaviour_is_refused(tmp_path: Path) -> None:
    body = BASE + BEHAVIOURS.replace('"group_rows"]', '"hydrate_channel"]')
    with pytest.raises(ManifestError) as error:
        load_manifest(write(tmp_path, body))
    assert error.value.kind == "unknown_behaviour"


@pytest.mark.parametrize(
    "behaviours",
    [
        '[behaviours]\ncapabilities = "own_channel"\n',
        '[behaviours]\ncapabilities = ["own_channel", "own_channel"]\n',
        '[behaviours]\ncapabilities = ["own_channel"]\nextra = 1\n',
        "behaviours = []\n",
    ],
)
def test_bad_behaviours_declaration_is_refused(tmp_path: Path, behaviours: str) -> None:
    with pytest.raises(ManifestError) as error:
        load_manifest(write(tmp_path, BASE + behaviours))
    assert error.value.kind == "bad_behaviours"


def test_first_party_manifests_declare_their_facts_behaviour() -> None:
    root = Path(__file__).resolve().parents[2]
    youtube = load_manifest(root / "plugins" / "youtube" / "plugin.toml")
    anilist = load_manifest(root / "plugins" / "anilist" / "plugin.toml")
    assert youtube.behaviours == ("own_channel",)
    assert anilist.behaviours == ("group_rows",)
