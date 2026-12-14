"""First-paper selection affects only the requested user's paper."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.repositories.errors import NotFoundError
from app.services import onboarding_setup


async def test_selection_unlinks_only_unselected_sources_from_this_paper(monkeypatch) -> None:
    user_id, profile_id, keep, drop = uuid4(), uuid4(), uuid4(), uuid4()
    listed = [SimpleNamespace(source=SimpleNamespace(id=i)) for i in (keep, drop)]
    monkeypatch.setattr(onboarding_setup, "list_paper_sources", AsyncMock(return_value=listed))
    session = AsyncMock()
    await onboarding_setup.apply_initial_source_selection(
        session, user_id=user_id, profile_id=profile_id, shown={keep, drop}, selected={keep}
    )
    # One unlink writer (LibraryRepository.remove_links): lock the paper,
    # close the episode, delete the link — in that order, same transaction.
    calls = session.execute.await_args_list
    assert len(calls) == 3
    assert "DELETE FROM profile_sources" in str(calls[-1].args[0])
    assert calls[-1].args[1] == {
        "user_id": user_id,
        "profile_id": profile_id,
        "ids": [drop],
    }


async def test_selection_rejects_unknown_id_before_changing_anything(monkeypatch) -> None:
    user_id, profile_id = uuid4(), uuid4()
    monkeypatch.setattr(onboarding_setup, "list_paper_sources", AsyncMock(return_value=[]))
    session = AsyncMock()
    with pytest.raises(NotFoundError):
        await onboarding_setup.apply_initial_source_selection(
            session, user_id=user_id, profile_id=profile_id, shown={uuid4()}, selected=set()
        )
    session.execute.assert_not_awaited()


async def test_newly_added_sources_not_shown_are_left_alone(monkeypatch) -> None:
    user_id, profile_id, shown, newly_added = uuid4(), uuid4(), uuid4(), uuid4()
    listed = [SimpleNamespace(source=SimpleNamespace(id=i)) for i in (shown, newly_added)]
    monkeypatch.setattr(onboarding_setup, "list_paper_sources", AsyncMock(return_value=listed))
    session = AsyncMock()
    await onboarding_setup.apply_initial_source_selection(
        session, user_id=user_id, profile_id=profile_id, shown={shown}, selected=set()
    )
    calls = session.execute.await_args_list
    assert len(calls) == 3
    assert calls[-1].args[1]["ids"] == [shown]


@pytest.mark.parametrize("already_onboarded", [False, True])
async def test_creation_applies_selection_only_before_first_build(
    monkeypatch, already_onboarded
) -> None:
    from unittest.mock import MagicMock

    from app.services import onboarding

    user_id, profile_id, source_id = uuid4(), uuid4(), uuid4()
    session = AsyncMock()
    session.scalar.return_value = object() if already_onboarded else None
    session.execute.return_value = MagicMock()
    session.execute.return_value.mappings.return_value.first.return_value = None
    monkeypatch.setattr(
        onboarding, "prepare_first_paper", AsyncMock(return_value=SimpleNamespace(id=profile_id))
    )
    apply = AsyncMock()
    monkeypatch.setattr(onboarding, "apply_initial_source_selection", apply)
    monkeypatch.setattr(onboarding, "enqueue_compose", AsyncMock(return_value=123))

    result = await onboarding.create_first_paper(
        session, user_id=user_id, selection=({source_id}, set())
    )
    assert result.job_id == 123
    if already_onboarded:
        apply.assert_not_awaited()
    else:
        apply.assert_awaited_once_with(
            session, user_id=user_id, profile_id=profile_id, shown={source_id}, selected=set()
        )
