"""ReplayRecipe v1 contract witnesses: strict digest, closed reasons, no floats."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.core.item_ref import ItemRef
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
from app.repositories.edition_pool import PoolCandidate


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


def test_pool_candidate_requires_a_valid_32_byte_content_hash() -> None:
    now = datetime(2026, 11, 16, tzinfo=UTC)
    ref = ItemRef(uuid4(), uuid4(), None, now, now, "source", "article")
    with pytest.raises(ValueError):
        PoolCandidate(ref, uuid4(), "title", None, {}, content_hash=b"")
    with pytest.raises(ValueError):
        PoolCandidate(ref, uuid4(), "title", None, {}, content_hash=b"\x01" * 31)
    candidate = PoolCandidate(ref, uuid4(), "title", None, {}, content_hash=b"\x01" * 32)
    assert candidate.content_hash == b"\x01" * 32


@pytest.mark.asyncio
async def test_render_receipt_reports_unsupported_renderer_as_diverged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from typing import cast

    from sqlalchemy.ext.asyncio import AsyncSession

    from app.services import replay_receipt
    from app.services.artifact_verify import check_contracts

    failures = [
        failure.as_dict()
        for failure in check_contracts(
            {"contracts": {"renderer_version": "page-plan/0", "plan_schema_version": 0}},
            renderer_version="page-plan/0",
            plan_schema_version=0,
        )
    ]
    assert failures == [{"kind": "renderer", "code": "renderer_unavailable"}]
    edition_id, user_id = uuid4(), uuid4()

    async def fake_row(*args: object, **kwargs: object) -> dict[str, object]:
        return {"id": edition_id, "replay_recipe": None}

    async def fake_report(*args: object, **kwargs: object) -> dict[str, object]:
        return {"status": "failed", "verified": False, "failures": failures}

    monkeypatch.setattr(replay_receipt, "read_edition_row", fake_row)
    monkeypatch.setattr(replay_receipt, "verify_edition_artifacts", fake_report)
    receipt = await replay_receipt.render_receipt(
        cast(AsyncSession, object()), user_id=user_id, edition_id=edition_id
    )
    assert receipt is not None
    assert receipt.status == "diverged"
    assert {check.name: check.state for check in receipt.checks}["engine"] == "fail"
    stages = {stage.name: stage.state for stage in receipt.stages}
    assert stages["artifacts"] == "fail"
    assert stages["verify"] == "fail"
    assert "engine_differs" in {str(reason.code) for reason in receipt.reasons}
