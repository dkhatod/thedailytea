"""S1a generated stdlib-only SDK facts projection and drift witness."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from app.curated.contracts import plugin_facts as canonical
from app.curated.contracts import plugin_facts_projection as projection
from app.curated.contracts.ordered_rows import OrderedRow
from app.curated.contracts.procedural_section import SectionEvent
from thedailytea_sdk import sdk, sdk_facts

ROOT = Path(__file__).resolve().parents[2]
GENERATED = ROOT / "backend" / "thedailytea_sdk" / "sdk_facts.py"


def test_generated_projection_matches_the_canonical_contract() -> None:
    committed = GENERATED.read_text(encoding="utf-8")
    assert committed == projection.render_sdk_facts(), (
        "run uv run python -m app.curated.contracts.plugin_facts_projection --write"
    )


def test_generated_projection_is_stdlib_only() -> None:
    tree = ast.parse(GENERATED.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert not node.level, "sdk_facts imports no relative module"
            imported.add((node.module or "").split(".")[0])
    assert imported <= {"__future__", "typing"}


def test_constants_and_fields_come_from_one_owner() -> None:
    assert sdk_facts.FACTS_CONTRACT_VERSION == canonical.FACTS_CONTRACT_VERSION
    assert sdk_facts.FACT_CAPABILITIES == canonical.FACT_CAPABILITIES
    assert sdk_facts.FACT_CAPABILITY_ORDER == canonical.FACT_CAPABILITY_ORDER
    assert sdk_facts.BEHAVIOURS == canonical.BEHAVIOURS
    assert sdk.FACTS_CONTRACT_VERSION == canonical.FACTS_CONTRACT_VERSION
    assert sdk.FACT_CAPABILITIES == canonical.FACT_CAPABILITIES
    assert sdk.BEHAVIOURS == canonical.BEHAVIOURS
    for name, model in (
        ("OrderedRowFact", OrderedRow),
        ("ProseBlockFact", canonical.ProseBlock),
        ("PictureBlockFact", canonical.PictureBlock),
        ("SectionEventFact", SectionEvent),
        ("DeclaredFactsFact", canonical.DeclaredFacts),
    ):
        generated = getattr(sdk_facts, name)
        assert list(generated.__annotations__) == list(model.model_fields)


def test_sdk_reexports_the_fact_types() -> None:
    assert sdk.OrderedRowFact is sdk_facts.OrderedRowFact
    assert sdk.DeclaredFactsFact is sdk_facts.DeclaredFactsFact


def test_an_unhandled_annotation_fails_the_generator() -> None:
    class Unknown:
        pass

    with pytest.raises(projection.SdkProjectionError):
        projection.annotation_text(Unknown)


def test_a_stale_projection_is_detected(tmp_path: Path) -> None:
    stale = GENERATED.read_text(encoding="utf-8") + "\n# stale\n"
    target = tmp_path / "sdk_facts.py"
    target.write_text(stale, encoding="utf-8")
    assert projection.check_file(target) == 1
    assert projection.check_file(GENERATED) == 0
