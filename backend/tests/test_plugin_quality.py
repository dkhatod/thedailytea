"""Mechanical source-quality tiers, observed plugin facts and the capability card."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from app.curated.facts.adapters import ADAPTERS as FACT_ADAPTERS
from app.plugins.host import LoadedPlugin, PluginHost
from app.plugins.quality import (
    RULES,
    SHARED_WORKER_TRUST_BOUNDARY,
    PluginFacts,
    capability_card,
    evaluate,
    observe_plugin,
)
from app.services.plugin_quality import source_quality
from thedailytea_sdk.errors import ManifestError
from thedailytea_sdk.manifest import load_manifest

REPO_ROOT = Path(__file__).resolve().parents[2]
QUALITY_PLUGINS = Path(__file__).resolve().parent / "fixtures" / "quality_plugins"
ADAPTERS = frozenset(FACT_ADAPTERS)


@pytest.fixture(scope="module")
def plugins() -> dict[str, LoadedPlugin]:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins", QUALITY_PLUGINS).discover()
    assert skipped == []
    return {plugin.manifest.id: plugin for plugin in loaded}


def facts_for(plugin: LoadedPlugin, adapter_ids=frozenset()) -> PluginFacts:
    return observe_plugin(plugin, adapter_ids=adapter_ids, repo_root=REPO_ROOT)


def test_the_rule_set_is_small_and_ordered() -> None:
    assert [rule.code for rule in RULES] == [
        "config_schema",
        "typed_failure",
        "state_roundtrip",
        "adapter_declared",
        "fixture_test",
    ]
    assert all(rule.statement for rule in RULES)


def test_rss_earns_gold_from_its_observed_facts(plugins) -> None:
    facts = facts_for(plugins["rss"], ADAPTERS)
    assert facts == PluginFacts(
        config_schema=True,
        typed_failure=True,
        state_roundtrip=True,
        adapter_declared=True,
        fixture_test=True,
    )
    report = evaluate(facts)
    assert (report.tier, report.unmet) == ("gold", ())


def test_substack_is_bronze_and_names_the_unmet_state_rule(plugins) -> None:
    facts = facts_for(plugins["substack"], ADAPTERS)
    assert facts == PluginFacts(
        config_schema=True,
        typed_failure=True,
        state_roundtrip=False,
        adapter_declared=True,
        fixture_test=True,
    )
    report = evaluate(facts)
    assert (report.tier, report.unmet) == ("bronze", ("state_roundtrip",))


def test_a_second_stateful_source_earns_gold(plugins) -> None:
    report = evaluate(facts_for(plugins["youtube"], ADAPTERS))
    assert (report.tier, report.unmet) == ("gold", ())


def test_a_stateful_fixture_reaches_silver(plugins) -> None:
    facts = facts_for(plugins["quality_stateful"])
    assert facts == PluginFacts(
        config_schema=True,
        typed_failure=True,
        state_roundtrip=True,
        adapter_declared=False,
        fixture_test=True,
    )
    report = evaluate(facts)
    assert (report.tier, report.unmet) == ("silver", ("adapter_declared",))


def test_dropping_state_drops_a_tier(plugins) -> None:
    good = evaluate(facts_for(plugins["quality_stateful"]))
    bad = evaluate(facts_for(plugins["quality_no_state"]))
    assert (good.tier, bad.tier) == ("silver", "bronze")
    assert bad.unmet == ("state_roundtrip", "adapter_declared")


def test_conflating_failure_with_no_new_items_drops_below_bronze(plugins) -> None:
    facts = facts_for(plugins["quality_failure_empty"])
    assert facts.typed_failure is False
    assert facts.state_roundtrip is True
    report = evaluate(facts)
    assert report.tier == "none"
    assert "typed_failure" in report.unmet


def test_a_self_declared_tier_is_refused_by_the_manifest_loader(tmp_path: Path) -> None:
    manifest = tmp_path / "plugin.toml"
    manifest.write_text(
        'id = "declared"\n'
        'name = "Declared tier"\n'
        'version = "1.0.0"\n'
        'sdk = ">=1.0,<2.0"\n'
        'produces = ["article@1"]\n'
        'quality_tier = "gold"\n',
        encoding="utf-8",
    )
    with pytest.raises(ManifestError) as caught:
        load_manifest(manifest)
    assert caught.value.kind == "unknown_field"


def test_observed_facts_cannot_be_declared_in_a_manifest(tmp_path: Path) -> None:
    manifest = tmp_path / "plugin.toml"
    manifest.write_text(
        'id = "declared"\n'
        'name = "Declared facts"\n'
        'version = "1.0.0"\n'
        'sdk = ">=1.0,<2.0"\n'
        'produces = ["article@1"]\n'
        "observed = { typed_failure = true }\n",
        encoding="utf-8",
    )
    with pytest.raises(ManifestError) as caught:
        load_manifest(manifest)
    assert caught.value.kind == "unknown_field"


def test_no_facts_earns_no_tier_and_every_rule_is_named() -> None:
    report = evaluate(PluginFacts())
    assert report.tier == "none"
    assert report.unmet == tuple(rule.code for rule in RULES)


def test_capability_card_states_the_shared_worker_boundary(plugins) -> None:
    card = capability_card(plugins["rss"].manifest)
    assert SHARED_WORKER_TRUST_BOUNDARY in card
    for phrase in (
        "host worker's code",
        "SDK-only imports",
        "no DB",
        "operator-installed",
        "ctx.http is the supported network seam",
        "third party",
        "does not sandbox",
    ):
        assert phrase in card
    assert "editorially reliable" not in card.lower()
    assert "public" in card


def test_a_new_plugin_earns_tiers_from_its_own_files(tmp_path: Path) -> None:
    folder = tmp_path / "local_source"
    package = folder / "local_source"
    package.mkdir(parents=True)
    (folder / "plugin.toml").write_text(
        'id = "local_source"\n'
        'name = "Local source"\n'
        'version = "1.0.0"\n'
        'sdk = ">=1.0,<2.0"\n'
        'produces = ["article@1"]\n'
        "[config]\n"
        'schema = "config.schema.json"\n',
        encoding="utf-8",
    )
    (folder / "config.schema.json").write_text(
        '{"type": "object", "required": ["url"], '
        '"properties": {"url": {"type": "string", "readOnly": true}}}',
        encoding="utf-8",
    )
    (package / "__init__.py").write_text(
        "from thedailytea_sdk.feedparse import http_failure\n"
        "from thedailytea_sdk.sdk import FetchResult\n"
        "async def fetch(ctx, config: dict[str, object]) -> FetchResult:\n"
        "    ctx.state['cursor'] = 'next'\n"
        "    response = await ctx.http.get(str(config['url']))\n"
        "    failure = http_failure(response.status_code)\n"
        "    if failure is not None:\n"
        "        return failure\n"
        "    return []\n",
        encoding="utf-8",
    )
    (folder / "offline_test.py").write_text(
        "def test_offline() -> None:\n    assert True\n", encoding="utf-8"
    )
    loaded, skipped = PluginHost(tmp_path).discover()
    assert skipped == []
    plugin = loaded[0]
    data_only = facts_for(plugin)
    assert data_only == PluginFacts(
        config_schema=True,
        typed_failure=True,
        state_roundtrip=True,
        adapter_declared=False,
        fixture_test=True,
    )
    assert evaluate(data_only).tier == "silver"
    declared = observe_plugin(plugin, adapter_ids=frozenset({"local_source"}), repo_root=REPO_ROOT)
    assert evaluate(declared).tier == "gold"


def test_source_quality_reads_recorded_facts_and_keeps_tier_out_of_the_manifest(plugins) -> None:
    manifest = dataclasses.asdict(plugins["substack"].manifest)
    observed = dataclasses.asdict(facts_for(plugins["substack"], ADAPTERS))
    recorded = {**manifest, "observed": observed}
    quality = source_quality(recorded)
    assert quality.tier == "bronze"
    assert [rule.code for rule in quality.unmet] == ["state_roundtrip"]
    assert quality.unmet[0].statement
    assert SHARED_WORKER_TRUST_BOUNDARY in quality.capability
    assert "tier" not in manifest
    missing = source_quality(manifest)
    assert missing.tier == "none"
