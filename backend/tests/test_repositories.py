"""Repository scoping invariants (docs/ARCHITECTURE.md §5, docs/data-model.md §8).

The invariant: "Every repository query takes a `user_id` scope. There are no
unscoped reads, and tests assert this." Another user's row must not be readable
or writable, and the failure must be a 404, not a 403 (docs/auth-and-api.md §3).

This file is the harness the plan calls for: it seeds two users and asserts
every read path on `SessionRepository` returns not-found for the other user's
rows. `SessionRepository` is the only user-scoped repository so far; when
another lands, it adds a section here.

Marked `slow`: the invariants only hold against real Postgres, so this file is
excluded from `verify-fast` (§13).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.provider import PasswordAuthProvider
from app.repositories.errors import NotFoundError
from app.repositories.sessions import SessionRepository
from tests.support import TEST_PASSWORD, make_user

pytestmark = pytest.mark.slow


class TwoUsers:
    """Two signed-in users, each with a session. The scoping harness."""

    def __init__(self, alice_id: uuid.UUID, alice_token: str, bob_id: uuid.UUID, bob_token: str):
        self.alice_id = alice_id
        self.alice_token = alice_token
        self.bob_id = bob_id
        self.bob_token = bob_token


@pytest.fixture()
async def two_users(session: AsyncSession, cleanup: list[uuid.UUID]) -> AsyncIterator[TwoUsers]:
    """Seed Alice and Bob, each with one live session."""
    alice_id = await make_user(session, username="alice")
    bob_id = await make_user(session, username="bob")
    cleanup.extend([alice_id, bob_id])

    provider = PasswordAuthProvider()
    alice_token, _ = await provider.sign_in(session, "alice", TEST_PASSWORD)
    bob_token, _ = await provider.sign_in(session, "bob", TEST_PASSWORD)
    yield TwoUsers(alice_id, alice_token, bob_id, bob_token)


def test_a_repository_cannot_be_built_without_a_user_id() -> None:
    """The construction signature is the enforcement (§8).

    This is the one fast test in the file: it needs no database. If `user_id`
    ever gains a default, or becomes positional-optional, unscoped repositories
    become constructible and this fails.
    """
    with pytest.raises(TypeError):
        SessionRepository(None)  # type: ignore[call-arg]


async def test_list_returns_only_the_callers_sessions(
    session: AsyncSession, two_users: TwoUsers
) -> None:
    """The scope is in the WHERE clause: Alice never sees Bob's row."""
    alice = SessionRepository(session, user_id=two_users.alice_id)
    bob = SessionRepository(session, user_id=two_users.bob_id)

    alice_rows = await alice.list(current_token=two_users.alice_token)
    bob_rows = await bob.list(current_token=two_users.bob_token)

    assert len(alice_rows) == 1
    assert len(bob_rows) == 1
    assert {r.id for r in alice_rows}.isdisjoint({r.id for r in bob_rows})


async def test_get_another_users_row_is_not_found(
    session: AsyncSession, two_users: TwoUsers
) -> None:
    """404, not 403 (§3): the caller cannot tell "not yours" from "no such row"."""
    alice = SessionRepository(session, user_id=two_users.alice_id)
    bob_row = (
        await SessionRepository(session, user_id=two_users.bob_id).list(
            current_token=two_users.bob_token
        )
    )[0]

    with pytest.raises(NotFoundError) as caught:
        await alice.get(bob_row.id)

    assert caught.value.http_status == 404


async def test_revoke_another_users_row_fails_and_leaves_it_intact(
    session: AsyncSession, two_users: TwoUsers
) -> None:
    """A scoped write cannot touch another user's row, and the row survives."""
    alice = SessionRepository(session, user_id=two_users.alice_id)
    bob = SessionRepository(session, user_id=two_users.bob_id)
    bob_row = (await bob.list(current_token=two_users.bob_token))[0]

    with pytest.raises(NotFoundError):
        await alice.revoke(bob_row.id)

    # Bob's session is untouched: his token still resolves to a row.
    assert (await bob.get(bob_row.id)).id == bob_row.id


async def test_revoke_own_row_removes_it(session: AsyncSession, two_users: TwoUsers) -> None:
    alice = SessionRepository(session, user_id=two_users.alice_id)
    alice_row = (await alice.list(current_token=two_users.alice_token))[0]

    await alice.revoke(alice_row.id)

    with pytest.raises(NotFoundError):
        await alice.get(alice_row.id)


async def test_revoke_others_does_not_touch_another_user(
    session: AsyncSession, two_users: TwoUsers
) -> None:
    """The bulk revoke is scoped too: Bob's sessions are not collateral."""
    provider = PasswordAuthProvider()
    await provider.sign_in(session, "alice", TEST_PASSWORD)  # Alice's second session

    alice = SessionRepository(session, user_id=two_users.alice_id)
    bob = SessionRepository(session, user_id=two_users.bob_id)

    removed = await alice.revoke_others(keep_token=two_users.alice_token)

    assert removed == 1
    assert len(await alice.list(current_token=two_users.alice_token)) == 1
    assert len(await bob.list(current_token=two_users.bob_token)) == 1
