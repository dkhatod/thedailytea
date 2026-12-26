"""Plugin catalog routes (docs/plugins.md §7; docs/auth-and-api.md §4).

The worker writes the loaded plugins to the `plugins` table at start-up,
including each plugin's parsed config schema. This read is the catalogue for
which plugins exist and what their settings forms look like; preview and name
search separately load built-in and `PLUGINS_DIR` plugin modules on demand
through the plugin host with bounded timeouts and no database handle
(docs/plugins.md).

One route, one model: the sources page fetches this once per load and opens a
plugin's setup card from it. There is no separate per-plugin read — the list
carries the schema. A second per-plugin route would be another contract to keep in step.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.schemas.source_preview import SourceCapabilityOut
from app.services.extension_catalog import ExtensionPackage, extension_catalog
from app.services.plugins import plugin_detail

router = APIRouter(prefix="/v1", tags=["plugins"], dependencies=[Depends(require_same_origin)])


class PluginOut(BaseModel):
    """A loaded plugin from the catalog the worker writes."""

    id: str
    name: str
    version: str
    # The plugin's config.schema.json: drives the setup and settings forms.
    config_schema: dict[str, Any]
    # The plugin's own fetch budget; a client can say how long a check may take.
    timeout_s: int | None = None
    auth_provider: str | None = None
    capabilities: SourceCapabilityOut


@router.get("/plugins", response_model=list[PluginOut])
async def get_plugins(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[PluginOut]:
    """Every loaded plugin. An empty list is a startup state, not an error."""
    return [PluginOut(**row) for row in await plugin_detail(session)]


@router.get("/extensions", response_model=list[ExtensionPackage])
async def get_extensions(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[ExtensionPackage]:
    """One catalog of extension packages and their capabilities, scoped to this user."""
    return await extension_catalog(session, user_id=user.id)
