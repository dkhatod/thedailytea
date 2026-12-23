"""Typed preference errors."""

from __future__ import annotations

from app.core.errors import AppError


class WeatherSessionMismatchError(AppError):
    code = "weather_session_mismatch"
    http_status = 409


class AppearanceSessionMismatchError(AppError):
    code = "appearance_session_mismatch"
    http_status = 409


class AppearanceAlreadySavedError(AppError):
    code = "appearance_already_saved"
    http_status = 412
