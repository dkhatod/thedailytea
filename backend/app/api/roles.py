"""Who may act on the instance itself (docs/auth-and-api.md §2).

One dependency, one rule: an enabled admin, or 403. It sits apart from
`app.api.deps` so that file keeps one job — the session behind a request — and a
route that needs a role imports exactly that.
"""

from __future__ import annotations

from fastapi import Depends

from app.api.deps import current_user
from app.core.auth.errors import RoleRequiredError
from app.core.auth.service import AuthenticatedUser


async def require_admin(user: AuthenticatedUser = Depends(current_user)) -> AuthenticatedUser:
    """An enabled admin, or 403. For an act that belongs to the instance, not a user.

    A reader's own resources answer 404 to hide that they exist; an instance-wide
    act hides nothing, so the honest answer is "not you" (§2 roles).
    """
    if user.role != "admin":
        raise RoleRequiredError("an admin does this")
    return user
