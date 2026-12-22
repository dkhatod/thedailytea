"""Password change verifies off-loop before writing and keeps the current token."""

import threading
import uuid
from unittest.mock import AsyncMock

import pytest

from app.services import account


async def test_password_verifies_before_writing_and_preserves_current_token(monkeypatch):
    event_loop_thread = threading.get_ident()
    original_verify = account.verify_password
    original_hash = account.hash_password

    def offloaded_verify(*args):
        assert threading.get_ident() != event_loop_thread
        return original_verify(*args)

    def offloaded_hash(*args):
        assert threading.get_ident() != event_loop_thread
        return original_hash(*args)

    repository = AsyncMock()
    repository.get.return_value = {"password_hash": account.hash_password("old password value")}
    sessions = AsyncMock()
    monkeypatch.setattr(account, "verify_password", offloaded_verify)
    monkeypatch.setattr(account, "hash_password", offloaded_hash)
    monkeypatch.setattr(account, "AccountRepository", lambda *a, **kw: repository)
    monkeypatch.setattr(account, "SessionRepository", lambda *a, **kw: sessions)
    kwargs = {
        "user_id": uuid.uuid4(),
        "new_password": "new password value",
        "keep_token": "current",
    }
    with pytest.raises(account.InvalidCredentialsError):
        await account.change_account_password(AsyncMock(), current_password="wrong", **kwargs)
    repository.update.assert_not_awaited()
    sessions.revoke_others.assert_not_awaited()
    await account.change_account_password(
        AsyncMock(), current_password="old password value", **kwargs
    )
    assert original_verify(
        repository.update.call_args.kwargs["password_hash"], "new password value"
    )
    repository.get.assert_awaited_with(lock=True)
    sessions.revoke_others.assert_awaited_once_with(keep_token="current")
