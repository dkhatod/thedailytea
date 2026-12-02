"""Instance settings that make a test app offer Connect Spotify (ADR-0118).

The fake provider lives in `spotify_fake.py`; these are just the app's own
credentials and public address, kept apart from the general test settings.
"""

from __future__ import annotations

from typing import Any

from pydantic import SecretStr


def connection_settings(enabled: bool) -> dict[str, Any]:
    """Settings kwargs for an instance with (or without) a Spotify app."""
    return {
        "public_base_url": "http://127.0.0.1:5173" if enabled else None,
        "spotify_client_id": "test-client-id" if enabled else None,
        "spotify_client_secret": SecretStr("test-client-secret") if enabled else None,
    }
