"""Preview request validation: the modes a curated preview answers and their typed 422s."""

from __future__ import annotations

from app.core.errors import AppError

# why: preview answers today and fullest; sketch died with the legacy engine · ADR-0088 am.09
PREVIEW_MODES = frozenset({"today", "fullest"})


class PreviewModeError(AppError):
    """A preview mode the route does not answer."""

    code = "invalid_preview_mode"
    http_status = 422


class PreviewSectionError(AppError):
    """A question about a section, asked without naming one (TASK-DK0180)."""

    code = "preview_section_required"
    http_status = 422
