"""The interim catalog of every server error code."""

from __future__ import annotations

from .spec import Category, ErrorRegistry, ErrorSpec

_C = Category

SPECS = (
    ErrorSpec("not_found", _C.NOT_FOUND, 404, False, "platform", "resource not found"),
    ErrorSpec("internal_error", _C.INTERNAL, 500, False, "platform", "internal error"),
    ErrorSpec("repository_error", _C.INTERNAL, 500, False, "platform", "storage error"),
    ErrorSpec(
        "secrets_unreadable", _C.INTERNAL, 500, False, "platform", "stored secrets cannot be read"
    ),
    ErrorSpec("method_not_allowed", _C.VALIDATION, 405, False, "platform", "method not allowed"),
    ErrorSpec(
        "invalid_json", _C.VALIDATION, 400, False, "platform", "request body is not valid JSON"
    ),
    ErrorSpec(
        "payload_too_large", _C.VALIDATION, 413, False, "platform", "request payload is too large"
    ),
    ErrorSpec(
        "unsupported_media_type",
        _C.VALIDATION,
        415,
        False,
        "platform",
        "media type is not supported",
    ),
    ErrorSpec("rate_limited", _C.RATE_LIMIT, 429, True, "auth", "too many attempts"),
    ErrorSpec(
        "provider_unavailable", _C.DEPENDENCY, 502, True, "connections", "provider is unavailable"
    ),
    ErrorSpec(
        "settings_unavailable", _C.DEPENDENCY, 503, True, "plugins", "settings are not available"
    ),
    ErrorSpec("auth_error", _C.AUTH, 401, False, "auth", "authentication required"),
    ErrorSpec("invalid_credentials", _C.AUTH, 401, False, "auth", "invalid username or password"),
    ErrorSpec("session_expired", _C.AUTH, 401, False, "auth", "session expired"),
    ErrorSpec("session_revoked", _C.AUTH, 401, False, "auth", "session revoked"),
    ErrorSpec("role_required", _C.FORBIDDEN, 403, False, "auth", "role is not allowed"),
    ErrorSpec("origin_mismatch", _C.FORBIDDEN, 403, False, "auth", "request origin is not allowed"),
    ErrorSpec("signup_closed", _C.FORBIDDEN, 403, False, "auth", "signup is closed"),
    ErrorSpec("username_taken", _C.CONFLICT, 409, False, "auth", "username is already taken"),
    ErrorSpec("last_admin", _C.CONFLICT, 409, False, "auth", "cannot remove the last admin"),
    ErrorSpec(
        "password_policy", _C.VALIDATION, 422, False, "auth", "password does not meet policy"
    ),
    ErrorSpec("invalid_username", _C.VALIDATION, 422, False, "auth", "username is not valid"),
    ErrorSpec("invalid_timezone", _C.VALIDATION, 422, False, "auth", "timezone is not valid"),
    ErrorSpec(
        "invalid_state", _C.VALIDATION, 400, False, "connections", "connection state is not valid"
    ),
    ErrorSpec(
        "connection_refused", _C.VALIDATION, 400, False, "connections", "connection was refused"
    ),
    ErrorSpec(
        "needs_reconnect",
        _C.CONFLICT,
        409,
        False,
        "connections",
        "connection must be re-established",
    ),
    ErrorSpec(
        "provider_not_configured",
        _C.NOT_FOUND,
        404,
        False,
        "connections",
        "provider is not configured",
    ),
    ErrorSpec(
        "invalid_instance_app",
        _C.VALIDATION,
        422,
        False,
        "connections",
        "instance app configuration is not valid",
    ),
    ErrorSpec("invalid_source", _C.VALIDATION, 422, False, "sources", "source is not valid"),
    ErrorSpec(
        "invalid_fetch_policy",
        _C.VALIDATION,
        422,
        False,
        "sources",
        "fetch policy is not valid",
    ),
    ErrorSpec(
        "invalid_discovery_url",
        _C.VALIDATION,
        422,
        False,
        "sources",
        "discovery URL is not valid",
    ),
    ErrorSpec("no_plugin", _C.VALIDATION, 422, False, "sources", "no plugin handles this source"),
    ErrorSpec("invalid_settings", _C.VALIDATION, 422, False, "sources", "settings are not valid"),
    ErrorSpec(
        "invalid_config", _C.VALIDATION, 422, False, "sources", "source configuration is not valid"
    ),
    ErrorSpec("invalid_channel", _C.VALIDATION, 422, False, "sources", "channel is not valid"),
    ErrorSpec("reserved_channel", _C.VALIDATION, 422, False, "sources", "channel name is reserved"),
    ErrorSpec("too_many_channels", _C.VALIDATION, 422, False, "sources", "too many channels"),
    ErrorSpec(
        "unsupported_source", _C.VALIDATION, 422, False, "sources", "source is not supported"
    ),
    ErrorSpec("source_not_found", _C.VALIDATION, 422, False, "sources", "source was not found"),
    ErrorSpec(
        "source_unreachable", _C.VALIDATION, 422, False, "sources", "source could not be reached"
    ),
    ErrorSpec("source_empty", _C.VALIDATION, 422, False, "sources", "source has no articles"),
    ErrorSpec(
        "invalid_source_link", _C.VALIDATION, 400, False, "papers", "source link is not valid"
    ),
    ErrorSpec(
        "invalid_desk_choice", _C.VALIDATION, 422, False, "papers", "desk choice is not valid"
    ),
    ErrorSpec(
        "invalid_section_config",
        _C.VALIDATION,
        422,
        False,
        "papers",
        "section configuration is not valid",
    ),
    ErrorSpec(
        "section_unavailable",
        _C.CONFLICT,
        409,
        False,
        "papers",
        "section cannot be published",
    ),
    ErrorSpec(
        "section_material_unavailable",
        _C.CONFLICT,
        409,
        False,
        "papers",
        "section material is unavailable",
    ),
    ErrorSpec("invalid_paper_name", _C.VALIDATION, 422, False, "papers", "paper name is not valid"),
    ErrorSpec("paper_limit", _C.VALIDATION, 422, False, "papers", "paper limit reached"),
    ErrorSpec(
        "pending_job_conflict", _C.CONFLICT, 409, False, "papers", "another job is already pending"
    ),
    ErrorSpec(
        "schedule_unavailable", _C.CONFLICT, 409, False, "papers", "schedule is not available"
    ),
    ErrorSpec(
        "invalid_weather_prefs",
        _C.VALIDATION,
        422,
        False,
        "papers",
        "weather preferences are not valid",
    ),
    ErrorSpec(
        "weather_session_mismatch",
        _C.CONFLICT,
        409,
        False,
        "papers",
        "weather session token is missing or invalid",
    ),
    ErrorSpec(
        "appearance_session_mismatch",
        _C.CONFLICT,
        409,
        False,
        "papers",
        "appearance session token is missing or invalid",
    ),
    ErrorSpec(
        "invalid_music_follows",
        _C.VALIDATION,
        422,
        False,
        "papers",
        "music follows are not valid",
    ),
    ErrorSpec(
        "music_follows_session_mismatch",
        _C.CONFLICT,
        409,
        False,
        "papers",
        "music follows session token is missing or invalid",
    ),
    ErrorSpec(
        "invalid_music_import",
        _C.VALIDATION,
        422,
        False,
        "papers",
        "music import is not valid",
    ),
    ErrorSpec("invalid_cursor", _C.VALIDATION, 400, False, "reading", "cursor is not valid"),
    ErrorSpec(
        "validation_error", _C.VALIDATION, 422, False, "platform", "request data is not valid"
    ),
    ErrorSpec("avatar_too_large", _C.VALIDATION, 413, False, "papers", "avatar is too large"),
    ErrorSpec(
        "invalid_avatar", _C.VALIDATION, 422, False, "papers", "avatar is not a supported PNG"
    ),
    ErrorSpec(
        "idempotency_key_mismatch",
        _C.CONFLICT,
        409,
        False,
        "jobs",
        "idempotency key was used for a different request",
    ),
    ErrorSpec(
        "job_in_flight",
        _C.CONFLICT,
        409,
        False,
        "jobs",
        "a job for this request is still in flight",
    ),
    ErrorSpec("job_not_cancellable", _C.CONFLICT, 409, False, "jobs", "job cannot be cancelled"),
    ErrorSpec("queue_saturated", _C.DEPENDENCY, 503, True, "jobs", "job queue is saturated"),
    ErrorSpec("invalid_note", _C.VALIDATION, 422, False, "notes", "note is not valid"),
    ErrorSpec("title_taken", _C.CONFLICT, 409, False, "notes", "title is already taken"),
    ErrorSpec(
        "highlight_range", _C.VALIDATION, 422, False, "reading", "highlight range is not valid"
    ),
    ErrorSpec(
        "highlight_text", _C.VALIDATION, 422, False, "reading", "highlight text is not valid"
    ),
    ErrorSpec(
        "highlight_origin", _C.VALIDATION, 422, False, "reading", "highlight origin is not valid"
    ),
    ErrorSpec("invalid_recipe", _C.VALIDATION, 422, False, "plugins", "recipe is not valid"),
    ErrorSpec(
        "recipe_name_taken", _C.CONFLICT, 409, False, "plugins", "recipe name is already taken"
    ),
    ErrorSpec("preview_failed", _C.VALIDATION, 422, False, "plugins", "preview failed"),
    ErrorSpec("page_expired", _C.GONE, 410, False, "plugins", "page is no longer available"),
    ErrorSpec("plugin_unknown", _C.NOT_FOUND, 404, False, "plugins", "plugin is not known"),
    ErrorSpec(
        "plugin_identity_missing",
        _C.VALIDATION,
        422,
        False,
        "plugins",
        "plugin config schema declares no readOnly identity field",
    ),
    ErrorSpec(
        "unsupported_capability",
        _C.VALIDATION,
        422,
        False,
        "plugins",
        "capability is not supported",
    ),
    ErrorSpec(
        "invalid_capability", _C.VALIDATION, 422, False, "plugins", "capability is not valid"
    ),
    ErrorSpec(
        "preview_layout_unsupported",
        _C.VALIDATION,
        422,
        False,
        "editions",
        "curated papers do not use layouts",
    ),
    ErrorSpec(
        "invalid_preview_mode", _C.VALIDATION, 422, False, "editions", "preview mode is not valid"
    ),
    ErrorSpec(
        "preview_section_required",
        _C.VALIDATION,
        422,
        False,
        "editions",
        "preview section is required",
    ),
    ErrorSpec(
        "preview_section_unknown",
        _C.VALIDATION,
        422,
        False,
        "editions",
        "preview section is unknown",
    ),
    ErrorSpec(
        "edition_date_unavailable",
        _C.CONFLICT,
        409,
        False,
        "editions",
        "edition date is unavailable",
    ),
    ErrorSpec(
        "edition_manifest_invalid",
        _C.DEPENDENCY,
        503,
        True,
        "editions",
        "edition manifest is not valid",
    ),
    ErrorSpec(
        "edition_artifact_unavailable",
        _C.DEPENDENCY,
        503,
        True,
        "editions",
        "edition artifact is unavailable",
    ),
    ErrorSpec(
        "edition_renderer_unavailable",
        _C.DEPENDENCY,
        503,
        True,
        "editions",
        "edition renderer is unavailable",
    ),
)

REGISTRY = ErrorRegistry(SPECS)
