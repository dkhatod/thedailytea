"""ReplayRecipe v1 contract witnesses: strict digest, closed reasons, no floats."""

from __future__ import annotations

import pytest

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.curated.contracts.canonical import CanonicalizationError
from app.curated.contracts.composition_identity import (
    CHECK_NAMES,
    REASON_CODES,
    ReplayReason,
    ReplayReceipt,
    build_section_identity,
)
from app.curated.contracts.edition_replay import (
    ReplayRecipe,
    recipe_digest,
    recipe_digest_of,
)
from app.curated.style_packs import PACKS, pack_style, read_section_pack


def test_recipe_digest_rejects_floats_and_is_canonical() -> None:
    first = {"b": 1, "a": ["x", 2]}
    second = {"a": ["x", 2], "b": 1}
    assert recipe_digest(first) == recipe_digest(second)
    assert recipe_digest(first).startswith("sha256:")
    with pytest.raises(CanonicalizationError):
        recipe_digest({"nested": {"ratio": 0.5}})


def test_recipe_wraps_composition_identity_with_one_digest() -> None:
    _manifest, contract, preview = read_section_pack(PACKS / "release_room")
    style = pack_style(PACKS / "release_room")
    identity = build_section_identity(style, contract, preview.input)
    body = {
        "recipe_version": 1,
        "identity": identity.model_dump(mode="json"),
        "lineage": {"kind": "original"},
        "edition_identity": None,
        "editorial": None,
        "frozen_layout_digest": None,
        "frozen_sources_digest": None,
        "strategy": None,
        "strategy_input_digest": None,
        "proposal": None,
    }
    recipe = ReplayRecipe.model_validate({**body, "recipe_digest": recipe_digest(body)})
    assert recipe.recipe_version == 1
    assert recipe.recipe_digest == recipe_digest_of(recipe)
    assert recipe.identity.identity_digest == identity.identity_digest
    dumped = recipe.model_dump_json()
    assert "owned-fixtures.thedailytea.invalid" not in dumped
    assert "Harbour Bell" not in dumped


def test_replay_receipt_vocabulary_stays_closed_and_scalar() -> None:
    assert "recipe_invalid" in str(REASON_CODES)
    assert "recipe_digest_mismatch" in str(REASON_CODES)
    with pytest.raises(ValueError):
        ReplayReason.model_validate({"code": "not_a_code"})
    with pytest.raises(ValueError):
        ReplayReason.model_validate(
            {"code": "plan_differs", "params": {"nested": {"not": "scalar"}}}
        )
    assert "recipe" in CHECK_NAMES and "shipped" in CHECK_NAMES
    assert ReplayReceipt.model_fields["receipt_version"].default == 1


def test_engine_revision_setting_defaults_null_and_accepts_fixed_revision() -> None:
    base = {
        "database_url": "postgresql://user:pw@localhost:5432/dailytea",
        "secrets_key": "k" * MIN_SECRETS_KEY_BYTES,
    }
    assert Settings(**base).engine_revision is None
    assert Settings(**base, engine_revision="rev-123").engine_revision == "rev-123"
