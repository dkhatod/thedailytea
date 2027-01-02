"""Read-only source quality views from worker-observed plugin facts."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.facts.adapters import ADAPTERS
from app.plugins.host import LoadedPlugin
from app.plugins.quality import (
    RULES,
    PluginFacts,
    Rule,
    Tier,
    capability_card,
    evaluate,
    observe_plugin,
    valid_config_schema,
)
from app.repositories.plugins import upsert_loaded
from thedailytea_sdk.sdk import PluginManifest

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class SourceQuality:
    tier: Tier
    unmet: tuple[Rule, ...]
    capability: str


def observe_loaded_plugins(
    loaded: Iterable[LoadedPlugin], *, repo_root: Path | None = REPO_ROOT
) -> dict[str, dict[str, bool]]:
    adapter_ids = frozenset(ADAPTERS)
    return {
        plugin.manifest.id: dataclasses.asdict(
            observe_plugin(plugin, adapter_ids=adapter_ids, repo_root=repo_root)
        )
        for plugin in loaded
    }


async def record_loaded_plugins(
    session: AsyncSession,
    manifests: Iterable[PluginManifest],
    *,
    observed: Mapping[str, Mapping[str, bool]] | None = None,
) -> None:
    for manifest in manifests:
        row: dict[str, Any] = dataclasses.asdict(manifest)
        if observed is not None and manifest.id in observed:
            row["observed"] = dict(observed[manifest.id])
        await upsert_loaded(
            session,
            plugin_id=manifest.id,
            version=manifest.version,
            manifest=row,
        )


async def record_observed_plugins(
    session: AsyncSession,
    loaded: Iterable[LoadedPlugin],
    *,
    repo_root: Path | None = REPO_ROOT,
) -> None:
    plugins = list(loaded)
    observed = observe_loaded_plugins(plugins, repo_root=repo_root)
    await record_loaded_plugins(session, (plugin.manifest for plugin in plugins), observed=observed)


def source_quality(manifest: Mapping[str, Any]) -> SourceQuality:
    observed = manifest.get("observed")
    if isinstance(observed, Mapping):
        facts = PluginFacts(
            config_schema=bool(observed.get("config_schema")),
            typed_failure=bool(observed.get("typed_failure")),
            state_roundtrip=bool(observed.get("state_roundtrip")),
            adapter_declared=bool(observed.get("adapter_declared")),
            fixture_test=bool(observed.get("fixture_test")),
        )
    else:
        facts = PluginFacts(
            config_schema=valid_config_schema(manifest.get("config_schema")),
            adapter_declared=str(manifest.get("id") or "") in ADAPTERS,
        )
    report = evaluate(facts)
    return SourceQuality(
        tier=report.tier,
        unmet=tuple(rule for rule in RULES if rule.code in report.unmet),
        capability=capability_card(manifest),
    )
