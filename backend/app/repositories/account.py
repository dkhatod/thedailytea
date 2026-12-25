"""User-scoped account reads and writes."""

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.core.auth.errors import UsernameTakenError
from app.models import users
from app.repositories.base import BaseRepository
from app.repositories.errors import NotFoundError


class AccountRepository(BaseRepository):
    async def get(self, *, lock: bool = False):
        statement = select(
            users.c.id,
            users.c.username,
            users.c.timezone,
            users.c.role,
            users.c.password_hash,
            users.c.onboarded_at,
        ).where(users.c.id == self.user_id)
        if lock:
            statement = statement.with_for_update()
        row = (await self._session.execute(statement)).mappings().first()
        if row is None:
            raise NotFoundError("account")
        return row

    async def get_fetch_policy(self) -> dict:
        statement = select(
            users.c.fetch_policy,
            users.c.fetch_policy_warning_version,
            users.c.fetch_policy_acknowledged_at,
        ).where(users.c.id == self.user_id)
        row = (await self._session.execute(statement)).mappings().first()
        if row is None:
            raise NotFoundError("account")
        return dict(row)

    async def set_fetch_policy(
        self,
        *,
        mode: str,
        warning_version: str | None,
        acknowledged_at,
    ) -> None:
        result = await self._session.execute(
            update(users)
            .where(users.c.id == self.user_id)
            .values(
                fetch_policy=mode,
                fetch_policy_warning_version=warning_version,
                fetch_policy_acknowledged_at=acknowledged_at,
            )
        )
        if getattr(result, "rowcount", 0) == 0:
            raise NotFoundError("account")

    async def update(self, **values: str) -> None:
        try:
            async with self._session.begin_nested():
                await self._session.execute(
                    update(users).where(users.c.id == self.user_id).values(**values)
                )
        except IntegrityError as exc:
            if (
                getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
                == "users_username_key"
            ):
                raise UsernameTakenError("username is already taken") from None
            raise
