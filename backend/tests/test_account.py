"""Account route guards and safe local avatar storage, without a database."""

import struct
import threading
import uuid
import zlib
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

from app.api.deps import current_user, get_session, get_settings
from app.api.v1.account import router
from app.core.auth.service import AuthenticatedUser
from app.platform.errors import install_error_handlers
from app.services import account, avatars
from tests.support import app_settings


def png(*, width=1, height=1, raster=b"\x00\xff\x00\x00", metadata=False):
    header = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + avatars._chunk(b"IHDR", header)
        + (avatars._chunk(b"tEXt", b"private metadata") if metadata else b"")
        + avatars._chunk(b"IDAT", zlib.compress(raster))
        + avatars._chunk(b"IEND", b"")
    )


def test_avatar_strips_metadata_and_replaces_atomically(tmp_path: Path):
    user, other = uuid.uuid4(), uuid.uuid4()
    avatars.store_avatar(tmp_path, user, png(metadata=True))
    assert b"private metadata" not in avatars.read_avatar(tmp_path, user)
    avatars.store_avatar(tmp_path, other, png())
    replacement = png(raster=b"\x00\x00\xff\x00")
    avatars.store_avatar(tmp_path, user, replacement)
    assert avatars.read_avatar(tmp_path, user) == avatars.sanitize_png(replacement)
    with pytest.raises(avatars.InvalidAvatarError):
        avatars.store_avatar(tmp_path, user, b"not an image")
    assert avatars.read_avatar(tmp_path, user) == avatars.sanitize_png(replacement)
    avatars.remove_avatar(tmp_path, user)
    avatars.remove_avatar(tmp_path, user)
    assert avatars.read_avatar(tmp_path, other)
    assert len(list(tmp_path.iterdir())) == 1


@pytest.mark.parametrize(
    "data",
    [
        b"<svg onload='alert(1)'/>",
        png() + b"trailing",
        png()[:-1],
        png(width=1025),
        png(raster=b"\x05\xff\x00\x00"),
        png(raster=b"\x00" * 100000),
        png(raster=b""),
        png()[:20] + b"corrupt" + png()[27:],
    ],
)
def test_invalid_png_rejected(data):
    with pytest.raises(avatars.InvalidAvatarError):
        avatars.sanitize_png(data)


@pytest.fixture  # Local, not `api`: one router on a bare FastAPI with a mocked session.
async def client(tmp_path):
    app = FastAPI()
    settings = app_settings().model_copy(update={"avatars_dir": tmp_path, "max_avatar_bytes": 1024})
    app.state.settings = settings
    install_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = lambda: AsyncMock()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield app, c


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/v1/me"),
        ("PATCH", "/v1/me"),
        ("GET", "/v1/me/avatar"),
        ("PUT", "/v1/me/avatar"),
        ("DELETE", "/v1/me/avatar"),
        ("POST", "/v1/me/password"),
    ],
)
async def test_every_account_endpoint_requires_auth(client, method, path):
    _, c = client
    response = await c.request(method, path)
    assert response.status_code == 401


async def test_avatar_http_contract_and_scope(client):
    app, c = client
    user = AuthenticatedUser(id=uuid.uuid4(), username="alice", role="user")
    app.dependency_overrides[current_user] = lambda: user
    assert (await c.get("/v1/me/avatar")).status_code == 404
    assert (
        await c.put("/v1/me/avatar", content=png(), headers={"Content-Type": "image/png"})
    ).status_code == 204
    result = await c.get("/v1/me/avatar")
    assert result.status_code == 200
    assert result.headers["content-type"] == "image/png"
    assert result.headers["cache-control"] == "private, no-store"
    assert result.headers["x-content-type-options"] == "nosniff"
    assert (
        await c.put("/v1/me/avatar", content=b"bad", headers={"Content-Type": "image/png"})
    ).status_code == 422
    assert (
        await c.put("/v1/me/avatar", content=png(), headers={"Content-Type": "image/svg+xml"})
    ).status_code == 422
    assert (
        await c.put("/v1/me/avatar", content=b"x" * 1025, headers={"Content-Type": "image/png"})
    ).status_code == 413
    assert (await c.get("/v1/me/avatar")).content == result.content
    user = AuthenticatedUser(id=uuid.uuid4(), username="bob", role="user")
    assert (await c.get("/v1/me/avatar")).status_code == 404
    assert (await c.delete("/v1/me/avatar")).status_code == 204


async def test_mutations_check_origin_and_reject_unknown_and_null_fields(client):
    app, c = client
    app.dependency_overrides[current_user] = lambda: AuthenticatedUser(
        uuid.uuid4(), "alice", "user"
    )
    assert (await c.patch("/v1/me", json={"role": "admin"})).status_code == 422
    assert (await c.patch("/v1/me", json={"timezone": None})).status_code == 422
    assert (
        await c.delete("/v1/me/avatar", headers={"Origin": "https://evil.test"})
    ).status_code == 403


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
