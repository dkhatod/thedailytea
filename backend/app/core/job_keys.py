"""Job dedupe keys: the active-job identity, scoped to its reader.

Kept in core because both layers that build keys need it without crossing:
`app.services.jobs` writes them at enqueue, repositories and routes read
them back to find the active job for a paper's slot. A repository must
never import a service for a string format.
"""

from __future__ import annotations

import uuid


def dedupe_key(kind: str, user_id: uuid.UUID, profile_id: uuid.UUID, slot: str) -> str:
    """One reader's job for one paper's slot.

    The user is part of the key (and therefore of the partial unique index
    on it): two readers can never collide on, or be returned, each other's
    job — a profile UUID alone made that merely improbable, not impossible.
    """
    return f"{kind}:{user_id}:{profile_id}:{slot}"
