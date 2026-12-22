"""Typed paper settings errors."""

from __future__ import annotations

from app.core.errors import AppError


class InvalidSourceLinkError(AppError):
    code = "invalid_source_link"
    http_status = 400


class InvalidDeskChoiceError(AppError):
    code = "invalid_desk_choice"
    http_status = 422


class SettingsCursorError(AppError):
    code = "validation_error"
    http_status = 422
