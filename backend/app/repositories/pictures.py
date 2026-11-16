"""Which pictures a reader may have: the item, and the url it actually holds.

A picture's url is not a capability. The route is item-scoped (ADR-0090 §2) and this read is
what makes that true: the caller's own item, and a url its stored versions actually contain.
Another reader's item and an url nobody stored are the same `False`, so the route's 404 cannot
be used to probe for either.

`position(:url in payload::text)` rather than `LIKE`: a url carries `%` and `_` often enough that
a pattern match would be a rule with a hole in it, and the payload is the JSON the plugin stored —
a substring test answers "is this url in what we hold" without knowing where in the body it sits.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text

from app.repositories.base import BaseRepository


class PictureScopeRepo(BaseRepository):
    """Whether one of this reader's items holds a picture at a given url."""

    async def holds(self, *, item_id: uuid.UUID, url: str) -> bool:
        """True when the caller owns `item_id` and one of its versions stores `url`."""
        found = await self.session.scalar(
            text(
                "SELECT 1 FROM item_versions v JOIN items i ON i.id = v.item_id"
                " WHERE i.id = :item AND i.user_id = :user_id"
                "   AND position(:url in CAST(v.payload AS text)) > 0"
                " LIMIT 1"
            ),
            {"item": item_id, "url": url, "user_id": self.user_id},
        )
        return found is not None
